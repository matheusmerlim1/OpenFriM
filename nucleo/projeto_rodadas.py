"""Rodadas do Projeto que não cabem em projeto.py: várias combinações de uma vez (em paralelo quando cabe na RAM) e a
flambagem do solver interno no formato da do OpenSees."""
from __future__ import annotations

from contextlib import contextmanager

import numpy as np

from . import paralelo as PA
from .modelo import Modelo, Resultados


def flambagem_interna(mod: Modelo) -> Resultados:
    """Flambagem do solver interno no mesmo formato da do OpenSees: fator_carga = λ1, .modos = [(λ, φ(n_nos, 6))];
    .partes = λ de cada parte independente do modelo (nucleo.flambagem_partes; None com uma parte só)."""
    from .flambagem_partes import flambagem_e_1a
    lam, vec, partes, res = flambagem_e_1a(mod)
    if not len(lam):
        if getattr(mod, "cascas", None):                 # casca-3: a KG das cascas vem das tensões de membrana
            raise RuntimeError("nenhum modo de flambagem: nenhuma casca ou barra comprimida nesta combinação")
        raise RuntimeError("nenhum modo de flambagem: nenhuma barra comprimida nesta combinação")
    modos = []
    for k, v in enumerate(lam):
        d = vec[:, k].reshape(len(mod.nos), 6)
        modos.append((float(v), d / (np.abs(d[:, :3]).max() or 1.0)))
    res.tipo, res.fator_carga, res.modos = "flambagem-elastica", modos[0][0], modos
    res.partes = partes
    return res


ORDEM_ANALISES = ("1a", "2a", "flamb", "inel2")


def ordem(proj):
    """(combo, analise) → chave de ordenação: a ordem das combinações do modelo (sap.combos, depois os padrões, como
    no .$2k), depois a análise (ORDEM_ANALISES); combinação fora do modelo vai ao fim, pelo nome. Rodada 13 de tempo
    (23/dez): desde a 1ª ordem em threads (rodada 10) proj.rodadas recebia as combinações na ordem em que terminavam
    e a memória, as tabelas, o relatório e as exportações mudavam de uma rodada para outra igual."""
    m = getattr(proj, "sap", None)
    pos = {c: k for k, c in enumerate(dict.fromkeys([*(getattr(m, "combos", None) or {}),
                                                      *(getattr(m, "padroes", None) or {})]))}
    n, an = len(pos), {a: k for k, a in enumerate(ORDEM_ANALISES)}
    return lambda k: (pos.get(k[0], n), "" if k[0] in pos else str(k[0]), an.get(k[1], len(an)), str(k[1]))


def em_ordem(proj) -> list:
    """[((combo, analise), Rodada)] de proj.rodadas na ordem do modelo (ordem)."""
    return sorted(proj.rodadas.items(), key=lambda kv, o=ordem(proj): o(kv[0]))


def ordenar(proj) -> None:
    """proj.rodadas (o mesmo dicionário) na ordem do modelo; fora de um lote de rodar_varias (threads gravando)."""
    if proj.__dict__.get("_em_lote") or len(proj.rodadas) < 2:
        return
    itens = em_ordem(proj)
    if [k for k, _ in itens] != list(proj.rodadas):
        proj.rodadas.clear()
        proj.rodadas.update(itens)


def em_paralelo(motor: str, analise: str) -> bool:
    """Vale rodar combinações em threads? Motores externos (processo próprio) e o interno (2ª ordem/flambagem: a
    fatoração fora do GIL; 1ª ordem — rodada 10 de tempo, 23/dez: a fatoração é a mesma, guardada, e a solução fica
    em fila na trava da estrutura, mas cargas, esforços, reações e as iterações dos cabos de uma combinação andam
    junto com a solução da outra; andaime grande, 132 combinações em 3 threads: ~20 % menos, mesmos números). O PyNite
    é Python puro."""
    return motor in ("opensees", "code_aster", "interno")


def rodar_varias(proj, combos: list[str], analise: str, motor: str = "opensees", progresso=None) -> list:
    """proj.rodar de cada combinação → [Rodada ou exceção] na ordem de `combos` (a que falha não para as outras).
    As malhas são montadas antes, em sequência (Python puro, lê o modelo); as rodadas vão em até
    paralelo.trabalhadores threads (1/6 da RAM livre). progresso(k, total, combo) a cada uma terminada. 1ª ordem
    (interno e OpenSees): superposição dos padrões onde é exata (nucleo/superposicao); OpenSees 1ª ordem: as demais
    combinações com a mesma malha vão juntas num processo por trabalhador (nucleo/opensees_lote)."""
    from . import cache_disco as CD, flambagem_memoria as FM
    from .sem_gc import sem_gc
    combos = list(combos)
    if not combos:
        return []
    # coletor de lixo cíclico parado (rodada 6 de tempo): malhas, cargas e resultados são centenas de milhares de
    # objetos novos que vivem até o fim — o coletor varria tudo dezenas de vezes sem achar nada para soltar
    # memória de novo: as guardadas em disco não vão ao motor; o modelo não muda aqui (editor travado): cabos e
    # barras só de tração lembrados (nucleo/varredura_congelada)
    from .varredura_congelada import congelado
    lote = proj.__dict__.get("_em_lote", 0)
    proj.__dict__["_em_lote"] = lote + 1                 # proj.rodar não reordena enquanto as threads gravam
    try:
        with CD.congelado(proj), FM.congelada(proj), sem_gc(), congelado(proj.sap):
            guardadas, resto = CD.separar_guardadas(proj, combos, analise, motor)
            out = _rodar_varias(proj, resto, analise, motor, progresso) if resto else []
    finally:
        proj.__dict__["_em_lote"] = lote
        ordenar(proj)                                   # na ordem do modelo, não na em que as threads terminaram
    feitas = {**guardadas, **dict(zip(resto, out))}
    return [feitas[c] for c in combos]


def _rodar_varias(proj, combos: list[str], analise: str, motor: str, progresso) -> list:
    feitos: dict = {}
    if analise == "1a" and len(combos) > 1:
        from .superposicao import rodar as superpor
        feitos = superpor(proj, combos, motor, progresso)
    if motor == "opensees" and analise == "1a" and len(combos) - len(feitos) > 1:
        from .opensees_lote import rodar_projeto as rodar_lote
        n0 = len(feitos)
        prog_l = (lambda k, tot, c: progresso(n0 + k, len(combos), c)) if progresso else None
        feitos.update(rodar_lote(proj, [c for c in combos if c not in feitos], prog_l))
    resto = [c for c in combos if c not in feitos]
    n, gdl, gdl_c = 1, 0, 0
    seguros = {proj._seguro(c) for c in resto}          # arquivos de trabalho por nome: sem colisão entre threads
    if em_paralelo(motor, analise) and len(resto) > 1 and len(seguros) == len(resto):
        for c in resto:
            try:
                geo = proj.malha_geo(c)                 # só a geometria (sem montar o Modelo da combinação)
                gdl = max(gdl, 6 * len(geo.nos))
                gdl_c = max(gdl_c, 6 * len({n for cs in getattr(geo, "cascas", None) or () for n in cs["nos"]}))
            except Exception:  # noqa: BLE001 — o erro volta pela rodada dessa combinação
                pass
        n = PA.trabalhadores(len(resto), PA.mb_por_rodada(gdl, motor, analise, gdl_c))   # r65: nós de casca
    base = len(feitos)
    if n > 1 and _primeira_sozinha(proj, motor, analise):
        c0 = resto.pop(0)                                # casca-4: monta e fatora UMA vez; as outras só resolvem
        feitos[c0] = PA.mapear(lambda c: proj.rodar(c, analise, motor), [c0], 1)[0]
        base += 1
        if progresso:
            progresso(base, len(combos), c0)
    prog = (lambda k, tot, c: progresso(base + k, len(combos), c)) if progresso else None
    with _lote_flambagem(motor, analise, len(resto), gdl, n) as n:
        out = dict(zip(resto, PA.mapear(lambda c: proj.rodar(c, analise, motor), resto, n, prog)))
    out.update(feitos)
    return [out[c] for c in combos]


def _primeira_sozinha(proj, motor: str, analise: str) -> bool:
    """1ª ordem do interno em CASCAS: a 1ª combinação roda sozinha antes das threads. Casca-4: as threads começavam
    juntas e cada uma montava a K das cascas (e a fila da fatoração) ao mesmo tempo — no modelo de 28 tubos de 2 mm
    (35 mil cascas) o Verificar sem Analisar antes parava em MemoryError num teto de 3,3 GB que a 1ª ordem sozinha
    (1,2 GB) e as seguintes (só a solução, a K e a LU guardadas no molde) cabiam com folga."""
    from .casca_config import em_cascas
    return (motor, analise) == ("interno", "1a") and em_cascas(proj.sap)


@contextmanager
def _lote_flambagem(motor: str, analise: str, n_combos: int, gdl: int, n: int):
    """Flambagem do interno com várias combinações num modelo grande: os autovalores em processos
    (nucleo.flambagem_processos; o ARPACK prende o GIL); devolve o nº de threads (uma por processo). Sem processos
    (modelo pequeno, pouca RAM, pool que não abre) a flambagem vai em série: em threads era mais lenta no galpão de
    28 mil e no de 11 mil GDL (4,3 × 3,4 s; 2,2 × 1,9 s) e reservava ~1 GB a mais (medido 24/dez). Em série, a K
    livre e a LU dela são feitas uma vez para todas as combinações (nucleo.flambagem_fatores). Outra análise: n."""
    if (motor, analise) != ("interno", "flamb"):
        yield n
        return
    from . import flambagem_fatores as FF, flambagem_processos as FPR
    nproc = FPR.processos(n_combos, gdl) if n > 1 else 1
    with FPR.pool(nproc) as ex:
        if ex is not None:
            yield nproc
            return
        with FF.guardados():                         # em série: a K livre e a LU da 1ª combinação valem (r27)
            yield 1


def rodar_faltantes(proj, combos: list[str], analise: str, motor: str, progresso=None) -> None:
    """Roda de uma vez (rodar_varias: OpenSees em lote, paralelo) as combinações ainda sem rodada — antes as
    verificações (abraçadeiras, tubos EN 12811, fadiga) rodavam uma a uma num laço (rodada 3 de tempo, 17/dez). A 1ª
    que falhar (na ordem de `combos`) sobe, como no laço antigo."""
    faltam = [c for c in dict.fromkeys(combos) if (c, analise) not in proj.rodadas]
    if len(faltam) < 2:
        return
    for r in proj.rodar_varias(faltam, analise, motor, progresso):
        if isinstance(r, Exception):
            raise r


def com_pronto(executar, mod, pronto: tuple):
    """executar(modelo, combo, analise, motor) que devolve pronto = (passos, log) na 1ª chamada de 1ª ordem com a
    própria malha mod (OpenSees em lote); as demais (cabos/cintas frouxos, outra análise) vão ao motor."""
    usado = []

    def ex(md, combo, analise, motor):
        if md is mod and analise == "1a" and not usado:
            usado.append(1)
            return pronto[0], pronto[1], []
        return executar(md, combo, analise, motor)
    return ex


def estacoes_norma(proj, rod, por_barra: dict) -> None:
    """por_barra[barra][combo] = estações {"x", "P", "V2", "V3", "T", "M2", "M3"} (N, N·mm) para a norma: a linha da
    tabela de esforços (kN, kN·m) × 1e3/1e6, como antes, mas em lote direto das colunas (saida_sap.esforcos_colunas),
    sem montar as linhas da tabela; os números são np.float64, como os de antes."""
    from .saida_sap import COLS, esforcos_colunas
    est, cols = esforcos_colunas(proj.sap, proj.mapa(rod.combo), rod.final)
    vals = [list(cols[k] * m) for k, m in zip(COLS, (1e3, 1e3, 1e3, 1e6, 1e6, 1e6))]
    linhas = [{"x": x, "P": P, "V2": V2, "V3": V3, "T": T, "M2": M2, "M3": M3}      # todas de uma vez (18/dez)
              for x, P, V2, V3, T, M2, M3 in zip(est["x"], *vals)]
    fr = est["frame"]
    k, n, c = 0, len(fr), rod.combo
    while k < n:                                     # barras em ordem, estações de cada barra contíguas
        f, j = fr[k], k
        while j < n and fr[j] == f:
            j += 1
        por_barra[f].setdefault(c, []).extend(linhas[k:j])
        k = j


def esforcos_guardados(proj, rod, passo: int, tabela, copiar: bool = True) -> list[dict]:
    """tabela(sap, mapa, passo, combo) guardada na rodada: a verificação do aço, as abraçadeiras e as tabelas pedem a
    mesma tabela de cada combinação (16/dez); vale enquanto a malha e o passo forem os mesmos objetos. Devolve uma
    cópia das linhas (quem chama pode mexer nelas); copiar=False = as guardadas (só leitura: verificar_aisc)."""
    mapa = proj.mapa(rod.combo)
    res = rod.passos[passo]
    guard = rod.__dict__.setdefault("_esforcos", {})
    g = guard.get(passo)
    if g is None or g[0] is not mapa or g[1] is not res:
        g = guard[passo] = (mapa, res, tabela(proj.sap, mapa, res, rod.combo))
    return [dict(r) for r in g[2]] if copiar else g[2]


def esforcos_so_leitura(proj, rod, passo: int, tabela) -> list[dict]:
    """A tabela de esforços para só ler (resumo de cada combinação na memória, r26): a guardada na rodada, sem
    cópia, se houver; senão feita e NÃO guardada — guardar a de todas as combinações (70 no galpão de 2 000 barras)
    prendia ~600 MB até o fim; as de verificação continuam guardadas por esforcos_guardados."""
    g = rod.__dict__.get("_esforcos", {}).get(passo)
    if g is not None and g[0] is proj.mapa(rod.combo) and g[1] is rod.passos[passo]:
        return g[2]
    return tabela(proj.sap, proj.mapa(rod.combo), rod.passos[passo], rod.combo)


def _props_tensao(s: dict) -> tuple:
    """(A, S33, S22, Av2, Av3, J, t) em mm: S = menor módulo elástico; sem S na seção, I/(altura/2)."""
    def menor(*ks):
        v = [float(s[k]) for k in ks if s.get(k)]
        return min(v) if v else 0.0
    A = float(s.get("Area", 0.0) or 0.0)
    t3, t2 = float(s.get("t3", 0.0) or 0.0), float(s.get("t2", 0.0) or 0.0)
    S33 = menor("S33", "S33Top", "S33Bot") or (float(s.get("I33", 0.0) or 0.0) / (t3 / 2) if t3 else 0.0)
    S22 = menor("S22", "S22Left", "S22Right") or (float(s.get("I22", 0.0) or 0.0) / (t2 / 2) if t2 else 0.0)
    av2 = float(s.get("AS2", 0.0) or 0.0) or A
    av3 = float(s.get("AS3", 0.0) or 0.0) or A
    J = float(s.get("TorsConst", 0.0) or 0.0)
    fechado = str(s.get("Shape", "")) in ("Pipe", "Box/Tube", "Box", "Tube")
    t = (max(t3, t2) / 2) if fechado else max(float(s.get("tf", 0.0) or 0.0), float(s.get("tw", 0.0) or 0.0))
    return A, S33, S22, av2, av3, J, t


TENSOES = {"normal": "Tensão normal máx. (S11 = P/A + M3/S33 + M2/S22)", "axial": "Tensão axial (P/A)",
           "flexao": "Tensão de flexão (M3/S33 + M2/S22)", "von_mises": "Tensão de von Mises (estimada)"}


def barras_dos_elementos(proj, combo: str) -> np.ndarray:
    """Barra SAP de cada elemento da malha (0 = trecho rígido/link) — o geometria()["barra"], sem montar os pontos."""
    mod, mapa = proj.malha_geo(combo), proj.mapa(combo)
    barra_de = np.zeros(len(mod.barras), int)
    for f, info in mapa["barras"].items():
        for e in info["elementos"]:
            barra_de[e - 1] = f
    return barra_de


def _div(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """a/b onde b ≠ 0, senão 0 (o `a / b if b else 0.0` de antes, elemento a elemento)."""
    return np.divide(a, b, out=np.zeros_like(a), where=b != 0)


def _quadrado(a: np.ndarray) -> np.ndarray:
    """a² como o `x ** 2` de um número numpy (pow da biblioteca C): `array ** 2` usa a multiplicação x·x e pode
    diferir no último bit — expoente em array evita esse atalho e dá os mesmos números de antes."""
    return np.power(a, np.full_like(a, 2.0))


def tensao_elementos(proj, rod, tipo: str = "normal", passo: int = -1) -> np.ndarray:
    """Tensão (MPa) em cada elemento da malha, a maior das duas pontas, pelas propriedades da seção da barra
    (como o "Frame stresses" do SAP2000): normal = |P|/A + |M3|/S33 + |M2|/S22 (S = menor módulo elástico da
    seção: fibra mais solicitada); von Mises = √(σ² + 3τ²) com τ = maior corte (V/Av) + torção (T·t/J; tubo:
    T·r/J). Trechos rígidos e links (sem barra) = 0. Em lote (numpy), com as mesmas operações, na mesma ordem, do
    laço por elemento de antes: os mesmos números (18/dez: 7 s → ~0,3 s no modelo de 17 mil barras)."""
    if tipo not in TENSOES:
        raise ValueError(f"tensão '{tipo}' desconhecida")
    F = np.asarray(rod.passos[passo].esforcos, float)
    barra = barras_dos_elementos(proj, rod.combo)
    out = np.zeros(len(F))
    props = {}
    uniq, inv = np.unique(np.asarray(barra[:len(F)], int), return_inverse=True)   # r26: por barra, não por
    ok, tab = np.zeros(len(uniq), bool), np.zeros((len(uniq), 7))              # elemento (140×/memória)
    for k, f in enumerate(uniq.tolist()):
        b = proj.sap.barras.get(f)
        if b is None:
            continue
        nm = b["secao"]
        if nm not in props:
            props[nm] = _props_tensao(proj.sap.secoes[nm])
        ok[k] = True
        tab[k] = props[nm]
    idx = np.flatnonzero(ok[inv])
    if not len(idx):
        return out
    A, S33, S22, Av2, Av3, J, t = tab[inv[idx]].T
    val = np.zeros(len(idx))
    for o in (0, 6):
        P, V2, V3, T, M2, M3 = np.abs(F[idx, o:o + 6]).T
        ax = _div(P, A)
        fl = _div(M3, S33) + _div(M2, S22)
        if tipo == "axial":
            v = ax
        elif tipo == "flexao":
            v = fl
        elif tipo == "normal":
            v = ax + fl
        else:
            c2, c3 = _div(V2, Av2), _div(V3, Av3)
            tau = np.where(c3 > c2, c3, c2) + _div(T * t, J)          # max(a, b) do Python: a, salvo b > a
            v = np.sqrt(_quadrado(ax + fl) + 3 * _quadrado(tau))
        val = np.where(v > val, v, val)
    out[idx] = val
    return out
