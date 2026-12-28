"""Limites de tração/compressão de barra do SAP2000 (FRAME TENSION AND COMPRESSION LIMITS) — caça erros-42.

Antes a tabela era só avisada ("aqui as barras trabalham nos dois sentidos"): o contraventamento só de tração de um
.$2k de terceiros trabalhava também comprimido. No SAP2000 o limite só vale em caso NÃO linear (NonStatic); nos
lineares a barra trabalha nos dois sentidos. Aqui:
- leitura: m.barras[f]["limite"] = (tração, compressão) em N, None = sem limite (compressão em módulo); volta ao
  .$2k (nucleo/so_tracao.linhas_s2k);
- análise: a rodada cuja combinação/caso usa um caso NonStatic itera o estado de cada ELEMENTO da malha das barras
  limitadas, como os cabos (nucleo/cabos): força normal fora do limite → o elemento perde a rigidez AXIAL (flexão,
  cortante e torção ficam, como no SAP2000) e recebe nos nós o par de forças do limite (0 = frouxo); alongamento de
  volta dentro do limite → volta a trabalhar. Nas rodadas só lineares nada muda. Medido no SAP2000 26
  (testes/bateria_sap_erros42): o limite vale por elemento da malha automática (diagonal frouxa fica pendurada
  pelo peso próprio: tração só nos elementos de cima); a compressão é gravada NEGATIVA (Compression=-15000; a
  positiva abre janela modal na importação).
Os cabos e lingas do programa (compressão 0 gravada por ele) continuam em nucleo/cabos (rótula nas pontas)."""
from __future__ import annotations

import copy

import numpy as np

MAX_ITER = 30
FATOR = 1e-6                                     # rigidez axial que sobra na barra no limite (como o cabo frouxo)
TOL = 1e-3                                       # N: folga da força normal além do limite (ruído numérico)


def ler(m, T: dict, rf, fF: float, aviso) -> None:
    """Grava o limite nas barras do .$2k que não são cabo/linga do programa."""
    from nucleo.so_tracao import TABELA, proprias_s2k
    from nucleo.sap.modelo_sap import _sim
    proprias = proprias_s2k(T)
    for r in T.get(TABELA) or []:
        n = str(r.get("Frame"))
        if (n[:-2] if n.endswith(".0") else n) in proprias:
            continue
        try:
            f = rf(r["Frame"])
        except (KeyError, ValueError):
            continue
        t = abs(float(r.get("Tension", 0.0) or 0.0)) * fF if _sim(r.get("TensLimit", "No")) else None
        c = abs(float(r.get("Compression", 0.0) or 0.0)) * fF if _sim(r.get("CompLimit", "No")) else None
        if f in m.barras and (t is not None or c is not None):
            m.barras[f]["limite"] = (t, c)


def barras(m) -> dict[int, tuple]:
    """{barra: (tração, compressão)} das barras com limite (cabos/lingas do programa ficam de fora)."""
    return {f: b["limite"] for f, b in m.barras.items() if b.get("limite") and not b.get("cabo")}


def linhas_s2k(m, nome_barra) -> list[dict]:
    out = []
    for f, (t, c) in barras(m).items():
        out.append({"Frame": nome_barra(f), "TensLimit": t is not None, "CompLimit": c is not None,
                    **({"Tension": t} if t is not None else {}), **({"Compression": -c} if c is not None else {})})
    return out


def nao_linear(m, nome: str, _pilha: tuple = ()) -> bool:
    """A combinação/caso usa (direto, por outra combinação ou por condição inicial) um caso NonStatic."""
    if nome in _pilha:
        return False
    p = _pilha + (nome,)
    if nome in m.combos:
        return any(nao_linear(m, c, p) for c, _ in m.combos[nome]["casos"])
    cs = m.casos.get(nome)
    if not cs:
        return False
    return cs.get("tipo") == "NonStatic" or bool(cs.get("inicial") and nao_linear(m, cs["inicial"], p))


def _casos(m, nome: str, fator: float = 1.0, _pilha: tuple = ()) -> list[tuple[str, float]]:
    """Casos de carga da combinação (combinações dentro de combinações abertas) com os fatores."""
    if nome in _pilha or nome not in m.combos:
        return [(nome, fator)]
    return [x for c, f in m.combos[nome]["casos"] for x in _casos(m, c, fator * f, _pilha + (nome,))]


def aviso_soma(m, combo: str, lim: dict) -> list[str]:
    """O SAP2000 SOMA os resultados de cada caso da combinação (Linear Add); com limite de tração/compressão o caso
    não linear não se soma a outro nem se multiplica (limite ≠ 0) — aqui a combinação roda numa análise só."""
    cs = _casos(m, combo)
    if len(cs) == 1 and (abs(cs[0][1] - 1.0) < 1e-12 or not any(t or c for t, c in lim.values())):
        return []
    return [f"Combinação {combo}: o SAP2000 soma os resultados de cada caso (o não linear analisado sozinho); aqui "
            "a combinação roda numa análise só, com as cargas somadas — com barras de limite de tração/compressão "
            "o resultado difere (defina um caso não linear com todas as cargas)"]


def elementos(m, mapa: dict, combo: str) -> dict[int, tuple]:
    """{elemento da malha (1-based): (tração, compressão)} das barras limitadas — vazio se a rodada é só linear."""
    lim = barras(m)
    if not lim or not nao_linear(m, combo):
        return {}
    bs = mapa.get("barras", {})
    return {e: lim[f] for f in lim if f in bs for e in bs[f].get("elementos") or []}


def _modelo(base, estado: dict):
    """Cópia da malha: elementos no limite com A × FATOR e o par de forças do limite nos nós deles."""
    if not estado:
        return base
    from nucleo.sap.malha_leve import completo
    mod = completo(base).copia()
    nova = {}
    for e, N in estado.items():
        b = mod.barras[e - 1]
        if b.secao not in nova:
            s = copy.deepcopy(mod.secoes[b.secao - 1])
            s.id = len(mod.secoes) + 1
            s.nome += " (limite axial)"
            s.A *= FATOR
            mod.secoes.append(s)
            nova[b.secao] = s.id
        b.secao = nova[b.secao]
        if N:
            a, c = mod.no(b.ni), mod.no(b.nj)
            u = np.array([c.x - a.x, c.y - a.y, c.z - a.z])
            u /= np.linalg.norm(u)
            for no, sinal in ((a, 1.0), (c, -1.0)):             # tração N puxa os nós um para o outro
                no.carga = tuple(no.carga[k] + sinal * N * u[k] if k < 3 else no.carga[k] for k in range(6))
    return mod


def _rigidez(base, e: int) -> float:
    """EA/L do elemento (rigidez cheia, a de antes do limite)."""
    mod = base.geometria() if hasattr(base, "geometria") else base
    b = mod.barras[e - 1]
    mat = next(x for x in mod.materiais if x.id == b.material)
    return mat.E * mod.secoes[b.secao - 1].A / mod.comprimento(b)


def executar(base, lim: dict, rodar, analise: str) -> tuple[list, list[str]]:
    """rodar(modelo, analise) → passos. Estado de cada ELEMENTO da malha (o SAP2000 limita cada elemento da malha
    automática: diagonal frouxa pendurada pelo peso próprio, tração só nos de cima): fora do dicionário = trabalha;
    no dicionário = força normal do limite."""
    from nucleo.cabos import _alongamento
    if not lim:
        return rodar(base, analise), []
    an = "1a" if analise in ("1a", "flamb", "inel") else analise
    k = {e: _rigidez(base, e) for e in lim}
    estado: dict = {}
    for it in range(1, MAX_ITER + 1):
        passos = rodar(_modelo(base, estado), an)
        E, novo = passos[-1].esforcos, {}
        for e, (t, c) in lim.items():
            N = k[e] * _alongamento(base, passos[-1], [e]) if e in estado else (E[e - 1, 6] - E[e - 1, 0]) / 2
            if c is not None and N < -c - TOL:
                novo[e] = -c
            elif t is not None and N > t + TOL:
                novo[e] = t
        if novo == estado:
            break
        estado = novo
    else:
        it = MAX_ITER
    if an != analise:
        passos = rodar(_modelo(base, estado), analise)
    for res in passos:
        if res.esforcos is not None:
            for e, N in estado.items():                       # média = o limite; a variação das cargas axiais fica
                d = (res.esforcos[e - 1, 6] + res.esforcos[e - 1, 0]) / 2
                res.esforcos[e - 1, 0], res.esforcos[e - 1, 6] = -N + d, N + d
    txt = (f"Limites de tração/compressão (caso não linear): {len(lim)} elemento(s), {it} iteração(ões), "
           f"{len(estado)} no limite")
    return passos, [txt]


def envolver(executar_motor, m, mapa: dict, combo: str):
    """executar(modelo, combo, analise, motor) → (passos, log, avisos), agora com os limites iterados."""
    lim = elementos(m, mapa, combo)
    if not lim:
        return executar_motor

    def com_limites(md, cb, analise, motor):
        saida = {}

        def um(md2, an2):
            p, saida["log"], saida["avisos"] = executar_motor(md2, cb, an2, motor)
            return p
        passos, av = executar(md, lim, um, analise)
        av += aviso_soma(m, cb, lim)
        return passos, saida.get("log", ""), saida.get("avisos", []) + av
    return com_limites
