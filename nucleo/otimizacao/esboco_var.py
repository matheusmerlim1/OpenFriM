"""Cotas do ESBOÇO como variáveis da Análise otimizada (pedido de 29/dez: "colocar para fazer outros ajustes como
altura, largura do esboço, outras variáveis").

Duas espécies, as duas refazem o modelo pelo esboço:
- cota de comando do esboço (comprimento, distância, distância horizontal/vertical, ponto–linha, entre linhas, raio,
  diâmetro) que toca um membro (linha com perfil, base de treliça ou ponto sobre nó do modelo): o valor novo vai
  para a cota e o resolvedor do esboço (nucleo/relacoes) refaz a geometria com as relações do usuário — aqui as
  pontas de membro ficam LIVRES (no esboço normal elas ficam paradas); os pontos sobre apoios pesam 10⁴ (andam por
  último) e a origem e os pontos com relação "fixa" ficam parados;
- dimensão do esboço (largura X, profundidade Y, altura Z — a extensão das entidades do esboço que tem membros):
  tudo o que está no esboço estica na proporção, a partir da menor coordenada (o pé fica onde está).
Depois (_acompanhar): os nós do modelo que estavam num ponto que andou vão junto; os que estavam no meio de um
membro andam na mesma proporção ao longo dele (como a treliça faz com trelica_acompanhar) — as barras, cargas e
apoios vão junto porque continuam nos mesmos nós; pontos de outros esboços no mesmo lugar andam junto se continuam
no plano deles; treliças apoiadas numa linha que mudou são refeitas (trelica_acompanhar.mover + trelica3d.gerar);
as cotas do esboço ficam com o valor novo da geometria. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from nucleo.esboco import esboco_do_modelo

TIPOS_COTA = ("comprimento", "distancia", "distancia_h", "distancia_v", "distancia_ponto_linha", "distancia_linhas",
              "raio", "diametro")
EIXOS = {"x": (0, "largura (X)"), "y": (1, "profundidade (Y)"), "z": (2, "altura (Z)")}
TOL = 1.0
PESO_APOIO = 1e4


# ---- descobrir ------------------------------------------------------------------------------------------------------
def _linhas_de_trelica(m) -> set:
    from nucleo import trelica3d as T3
    return {i for t in T3.lista(esboco_do_modelo(m)) for i in t.get("linhas", [])}


def _pontos(o: dict) -> list[np.ndarray]:
    return [np.asarray(o[k], float) for k in ("a", "b", "c", "p") if k in o]


def _perto(P: np.ndarray, Q: np.ndarray, tol: float = TOL) -> bool:
    if not len(P) or not len(Q):
        return False
    from nucleo.proximidade import perto_de
    return bool(perto_de(np.asarray(Q, float).reshape(-1, 3), np.asarray(P, float).reshape(-1, 3), tol).any())


def _estruturais(m) -> tuple[np.ndarray, set]:
    """(pontos dos membros, das treliças e dos nós do modelo; ids das linhas que geram barras)."""
    e = esboco_do_modelo(m)
    tre = _linhas_de_trelica(m)
    ids = {ln["id"] for ln in e["linhas"] if ln.get("perfil") or ln["id"] in tre}
    pts = [p for ln in e["linhas"] if ln["id"] in ids for p in _pontos(ln)]
    pts += [np.asarray(q, float) for q in m.juntas.values()]
    return (np.array(pts, float).reshape(-1, 3), ids)


def _nome_esboco(e, o) -> str:
    return o.get("esboco") or "Esboço"


def descobrir(m) -> list[dict]:
    """Variáveis do esboço: dimensões dos esboços com membros e cotas de comando que tocam membros."""
    from nucleo.relacoes.constantes import COTAS
    from nucleo.relacoes.referencias import coord, entidade, garantir
    e = garantir(esboco_do_modelo(m))
    pts, ids = _estruturais(m)
    out = []
    por_esboco: dict = {}
    for grupo in ("linhas", "arcos", "pontos"):
        for o in e[grupo]:
            por_esboco.setdefault(_nome_esboco(e, o), []).append((grupo, o))
    for nome, ents in por_esboco.items():
        if not any(g == "linhas" and o["id"] in ids for g, o in ents):
            continue
        P = np.array([p for _, o in ents for p in _pontos(o)], float)
        for eixo, (k, rot) in EIXOS.items():
            ext = float(P[:, k].max() - P[:, k].min())
            if ext > TOL:
                out.append({"chave": f"esboco:dim:{nome}:{eixo}", "tipo": "cota", "rotulo": f"{nome} — {rot}",
                            "grupo": nome, "atual": round(ext, 3), "unidade": "mm",
                            "alvo": ("esboco_dim", nome, eixo), "barras": []})
    for c in e["cotas"]:
        if c["tipo"] not in TIPOS_COTA:
            continue
        try:
            refs_pts = [coord(e, r) if "." in r or r[0] in "PO" else None for r in c["refs"]]
            bases = [entidade(e, r.split(".")[0]) for r in c["refs"] if r != "O"]
        except (KeyError, ValueError, IndexError):
            continue
        ps = [p for p in refs_pts if p is not None] + [p for o in bases for p in _pontos(o)]
        if not (any(o.get("id") in ids and "a" in o for o in bases) or _perto(np.array(ps), pts)):
            continue
        nome = _nome_esboco(e, bases[0]) if bases else "Esboço"
        out.append({"chave": f"esboco:cota:{c['tipo']}:{'|'.join(c['refs'])}", "tipo": "cota",
                    "rotulo": f"{nome} — {COTAS.get(c['tipo'], c['tipo'])} ({', '.join(c['refs'])})",
                    "grupo": nome, "atual": float(c["valor"]), "unidade": "mm",
                    "alvo": ("esboco_cota", c["tipo"], tuple(c["refs"])), "barras": []})
    return out


def valor_no_modelo(m, var: dict) -> float | None:
    """O valor que a variável tem hoje no modelo (Adotar depois de outra variante compara com ele)."""
    alvo = var["alvo"]
    e = esboco_do_modelo(m)
    if alvo[0] == "esboco_cota":
        c = next((c for c in e.get("cotas", []) if c["tipo"] == alvo[1] and tuple(c["refs"]) == tuple(alvo[2])), None)
        return None if c is None else float(c["valor"])
    k = EIXOS[alvo[2]][0]
    P = [p[k] for g in ("linhas", "arcos", "pontos") for o in e.get(g, []) if _nome_esboco(e, o) == alvo[1]
         for p in _pontos(o)]
    return float(max(P) - min(P)) if P else None


# ---- aplicar --------------------------------------------------------------------------------------------------------
def aplicar(m, var: dict, valor: float) -> list[str]:
    """Põe o valor da variável do esboço no modelo `m` (uma cópia) e refaz o que depende dele. ValueError se a
    geometria não fecha (cota impossível com as relações)."""
    valor = float(valor)
    if valor <= 0:
        raise ValueError("o valor da cota tem de ser positivo")
    e = esboco_do_modelo(m)
    antes = {ln["id"]: (np.asarray(ln["a"], float).copy(), np.asarray(ln["b"], float).copy()) for ln in e["linhas"]}
    trel = _trelicas_antes(m)
    if var["alvo"][0] == "esboco_cota":
        andou = _resolver_cota(m, var["alvo"][1], list(var["alvo"][2]), valor)
    else:
        andou = _esticar(m, var["alvo"][1], var["alvo"][2], valor)
    return _acompanhar(m, antes, andou, trel)


def _resolver_cota(m, tipo: str, refs: list, valor: float) -> list:
    from nucleo.relacoes.referencias import garantir
    from nucleo.relacoes.sistema import Sistema
    e = garantir(m.esboco)
    c = next((c for c in e["cotas"] if c["tipo"] == tipo and c["refs"] == refs), None)
    if c is None:
        raise ValueError("a cota não existe mais no esboço")
    velho = c["valor"]
    c["valor"] = valor
    S = Sistema(m)
    fixo = np.zeros(len(S.X), bool)
    fixo[S.grupo["O"]] = True
    for r in e["relacoes"]:
        if r["tipo"] == "fixa" and r.get("linha") is None:
            for g in S.grupos_de(r["refs"][0]):
                fixo[g] = True
    for o in e["linhas"]:
        if o.get("ref_perfil") or o.get("ref_linha"):
            fixo[S.grupo[f"L{o['id']}.a"]] = fixo[S.grupo[f"L{o['id']}.b"]] = True
    S.fixo = fixo
    apoios = [np.asarray(m.juntas[j], float) for j in m.restricoes if j in m.juntas]
    pesos = {}
    for q in apoios:
        g = S.grupo_em(q)
        if g is not None:
            pesos[g] = PESO_APOIO
    if not S.resolver(pesos):
        c["valor"] = velho
        raise ValueError(f"a cota {tipo} {', '.join(refs)} = {valor:g} mm não fecha com as relações do esboço")
    return S.aplicar()


def _no_plano(m, o: dict, p) -> bool:
    from nucleo.relacoes.referencias import base_de
    b = base_de(m, o.get("plano", "")) if o.get("plano") else None
    if b is None:
        return True
    n = np.cross(b[1], b[2])
    return abs(float((np.asarray(p, float) - b[0]) @ n)) <= 0.5


def _esticar(m, nome: str, eixo: str, valor: float) -> list:
    """Estica o esboço `nome` no eixo até a extensão `valor` (o lado da menor coordenada fica parado)."""
    e = esboco_do_modelo(m)
    k = EIXOS[eixo][0]
    ents = [(g, o) for g in ("linhas", "arcos", "pontos") for o in e[g] if _nome_esboco(e, o) == nome]
    P = np.array([p for _, o in ents for p in _pontos(o)], float)
    lo, ext = float(P[:, k].min()), float(P[:, k].max() - P[:, k].min())
    if ext <= TOL:
        raise ValueError(f"{nome} não tem extensão em {eixo.upper()}")
    s = valor / ext
    andou, vistos = [], []
    for _, o in ents:
        for ch in ("a", "b", "c", "p"):
            if ch not in o:
                continue
            p0 = np.asarray(o[ch], float).copy()
            p1 = p0.copy()
            p1[k] = lo + (p0[k] - lo) * s
            o[ch] = p1
            if np.linalg.norm(p1 - p0) > 1e-9 and not any(np.linalg.norm(p0 - v) <= 1e-6 for v in vistos):
                vistos.append(p0)
                andou.append((p0, p1))
    for g in ("linhas", "arcos", "pontos"):                       # outros esboços presos nos pontos que andaram
        for o in e[g]:
            if _nome_esboco(e, o) == nome:
                continue
            for ch in ("a", "b", "c", "p"):
                if ch not in o:
                    continue
                q = np.asarray(o[ch], float)
                par = next((b for a, b in andou if np.linalg.norm(q - a) <= 0.5), None)
                if par is not None and _no_plano(m, o, par):
                    o[ch] = par.copy()
    return andou


def _trelicas_antes(m) -> dict:
    from nucleo import trelica3d as T3
    out = {}
    for t in T3.lista(esboco_do_modelo(m)):
        if t.get("linhas"):
            try:
                out[t["nome"]] = T3.segmentos(m, t, editados=False)
            except (ValueError, KeyError):
                continue
    return out


def _param(p, a, b) -> float | None:
    """Posição t ∈ (0, 1) de p sobre o segmento a–b (None se fora dele ou numa ponta)."""
    d = b - a
    L2 = float(d @ d)
    if L2 < 1e-12:
        return None
    t = float((p - a) @ d) / L2
    if t <= 1e-6 or t >= 1 - 1e-6 or np.linalg.norm(a + t * d - p) > TOL:
        return None
    return t


def _acompanhar(m, antes: dict, andou: list, trel: dict) -> list[str]:
    from nucleo import trelica3d as T3
    from nucleo import trelica_acompanhar as TA
    e = esboco_do_modelo(m)
    avisos = []
    mudou = {ln["id"]: (antes[ln["id"]], (np.asarray(ln["a"], float), np.asarray(ln["b"], float)))
             for ln in e["linhas"] if ln["id"] in antes and not (np.allclose(antes[ln["id"]][0], ln["a"]) and
                                                                  np.allclose(antes[ln["id"]][1], ln["b"]))}
    membros = [(v, n) for i, (v, n) in mudou.items() if next(x for x in e["linhas"] if x["id"] == i).get("perfil")]
    tre_ids = {i for t in T3.lista(e) if t["nome"] in trel for i in t.get("linhas", []) if i in mudou}
    da_trelica = {j for t in T3.lista(e) if any(i in tre_ids for i in t.get("linhas", []))
                  for f in t.get("barras", []) if f in m.barras for j in (m.barras[f]["i"], m.barras[f]["j"])}
    movidos = set()
    for j, q in list(m.juntas.items()):                         # nós nos pontos que andaram
        q = np.asarray(q, float)
        par = next((b for a, b in andou if np.linalg.norm(q - a) <= TOL), None)
        if par is not None:
            m.juntas[j] = np.asarray(par, float).copy()
            movidos.add(j)
    for j, q in list(m.juntas.items()):                         # nós no meio de um membro: mesma proporção
        if j in movidos or j in da_trelica:
            continue
        q = np.asarray(q, float)
        for (a0, b0), (a1, b1) in membros:
            t = _param(q, a0, b0)
            if t is not None:
                m.juntas[j] = a1 + t * (b1 - a1)
                movidos.add(j)
                break
    for grupo in ("linhas", "pontos"):                         # pontos do esboço no meio de um membro também
        for o in e[grupo]:
            for ch in ("a", "b", "p"):
                if ch not in o or any(np.linalg.norm(np.asarray(o[ch], float) - b) <= 1e-6 for _, b in andou):
                    continue
                q = np.asarray(o[ch], float)
                for (a0, b0), (a1, b1) in membros:
                    t = _param(q, a0, b0)
                    if t is not None and not any(np.linalg.norm(q - x) <= 1e-6 for x in (a1, b1)):
                        o[ch] = a1 + t * (b1 - a1)
                        break
    for t in T3.lista(e):                                       # treliças apoiadas numa linha que mudou
        if t["nome"] in trel and any(i in tre_ids for i in t.get("linhas", [])):
            _painel_proporcional(t, mudou)
            try:
                TA.mover(m, trel[t["nome"]], T3.segmentos(m, t, editados=False))
                T3.gerar(m, t)
            except ValueError as ex:
                avisos.append(f"{t['nome']}: {ex}")
    _atualizar_cotas(m)
    return avisos


def _painel_proporcional(t: dict, mudou: dict) -> None:
    """29/dez (usuário: "tem que estar correta, não pode gerar valores errados"): o vão esticado mantém o NÚMERO de
    painéis — o painel cresce na mesma proporção da linha. Cada nó novo corresponde a um velho (trelica_acompanhar
    leva cargas e apoios); com painel fixo surgia um nó na ponta sem a carga nodal dos outros."""
    i = next((x for x in t.get("linhas", []) if x in mudou), None)
    if i is None or not t.get("painel"):
        return
    (a0, b0), (a1, b1) = mudou[i]
    L0, L1 = float(np.linalg.norm(b0 - a0)), float(np.linalg.norm(b1 - a1))
    if L0 > 1e-9 and L1 > 1e-9:
        t["painel"] = float(t["painel"]) * L1 / L0


def _atualizar_cotas(m):
    """As cotas do esboço passam a ter o valor da geometria nova (o esboço continua resolvido)."""
    from nucleo.relacoes.operacoes import valor_atual
    from nucleo.relacoes.referencias import _base, coord
    from nucleo.relacoes.residuos import _cross2
    e = esboco_do_modelo(m)
    for c in e.get("cotas", []):
        try:
            b = _base(m, c)
            v = valor_atual(m, c["tipo"], c["refs"], b)
            if c["tipo"] == "angulo":
                d1 = coord(e, c["refs"][0] + ".b") - coord(e, c["refs"][0] + ".a")
                d2 = coord(e, c["refs"][1] + ".b") - coord(e, c["refs"][1] + ".a")
                cr = float(_cross2(d1, d2, np.asarray(b[1]), np.asarray(b[2])))
                c["alvo"] = math.degrees(math.atan2(cr, float(d1 @ d2)))
            elif c["tipo"] == "angulo_eixo":
                d = coord(e, c["refs"][0] + ".b") - coord(e, c["refs"][0] + ".a")
                c["alvo"] = math.degrees(math.atan2(float(d @ np.asarray(b[2])), float(d @ np.asarray(b[1]))))
            c["valor"] = float(v)
        except (KeyError, ValueError, IndexError, TypeError):
            continue
