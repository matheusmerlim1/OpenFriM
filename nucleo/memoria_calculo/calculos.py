"""Cálculos auxiliares da memória: nome do apoio, resultantes por padrão e flechas (o comprimento da barra é o
de nucleo/carga_clique)."""
from __future__ import annotations
import numpy as np
from nucleo.projeto import Projeto
from nucleo.sap.nos_meio_lote import comprimentos_barras
from nucleo.memoria_calculo.constantes import APOIOS, GDL


# ---- dados que o relatório usa ----------------------------------------------------------------------------------
def nome_apoio(r, mu: float | None = None) -> str:
    """mu: apoio deslizante com atrito (Coulomb, só compressão — nucleo/atrito.py)."""
    if mu is not None:
        return f"Deslizante com atrito (μ = {mu:g}; só compressão)".replace(".", ",")
    r = tuple(bool(x) for x in r)
    gdl = " ".join(g for g, x in zip(GDL, r) if x)
    return APOIOS.get(r) or f"Restrito em {gdl}"           # modelo inteiro: "Restrito em " + … não traduzia (en/es)


def _soma_em_ordem(F: np.ndarray, nos: list) -> np.ndarray:
    """F + v1[:3] + v2[:3] + … somados um a um, na ordem (o `F += v[:3]` do laço de antes): np.cumsum ao longo das
    cargas soma em sequência, então o número é o mesmo, bit a bit — sem uma conta numpy por carga (100 mil no
    modelo grande, rodada 9 de tempo)."""
    from operator import itemgetter
    try:                       # a carga inteira e depois as 3 primeiras colunas: ~2× mais rápido (rodada 8)
        V = np.array(list(map(itemgetter(1), nos)), float)
        V = V[:, :3] if V.ndim == 2 else V
        if V.ndim != 2 or V.shape[1] != 3:
            raise ValueError
    except (ValueError, TypeError):              # carga de formato irregular: o laço de antes
        for _, v in nos:
            F += np.asarray(v[:3], float)
        return F
    return np.cumsum(np.vstack([F[None, :], V]), axis=0)[-1].copy()


def _soma_produtos(F: np.ndarray, dirs: list, e1: list, e2: list | None = None, div=None) -> np.ndarray:
    """F + t1 + t2 + … somados um a um, na ordem, com t = np.asarray(d, float) * e1 [* e2 / div] (o `F += …` do laço
    de antes, da esquerda para a direita): os produtos em lote (as mesmas multiplicações, termo a termo) e a sequência
    por np.cumsum — o mesmo número, bit a bit (rodada 9 de tempo: a árvore pedia ~3 µs por carga distribuída em cada
    padrão). Direção irregular: o laço de antes."""
    if not dirs:
        return F
    try:
        D = np.array(dirs, float)
        if D.ndim != 2 or D.shape[1] != 3:
            raise ValueError
    except (ValueError, TypeError):
        for k, d in enumerate(dirs):
            F = F + (np.asarray(d, float) * e1[k] if e2 is None else np.asarray(d, float) * e1[k] * e2[k] / div)
        return F
    T = D * np.array(e1, float)[:, None]
    if e2 is not None:
        T = T * np.array(e2, float)[:, None] / div
    return np.cumsum(np.vstack([F[None, :], T]), axis=0)[-1].copy()


def _peso_proprio(m, pp, Fz: float) -> float:
    """Fz − pp·A·L·γ de cada barra, subtraídos um a um na ordem das barras (o laço de antes): os termos
    ((pp·A)·L)·γ em colunas (as mesmas multiplicações IEEE) e a sequência por np.cumsum de −termo (x − y = x + (−y),
    também no sinal do zero); área e γ uma vez por seção (rodada 8 de tempo: a árvore a cada edição). Comprimentos
    em lote = comprimento(m, f), bit a bit (rodada 7)."""
    por_secao: dict = {}
    for b in m.barras.values():
        nm = b["secao"]
        if nm not in por_secao:
            s = m.secoes[nm]
            por_secao[nm] = (float(s.get("Area", 0.0)), m.materiais.get(s.get("Material"), {}).get("gama", 0.0))
    AG = np.array([por_secao[b["secao"]] for b in m.barras.values()], float)
    termos = ((pp * AG[:, 0]) * np.array(comprimentos_barras(m), float)) * AG[:, 1]
    return float(np.cumsum(np.concatenate(([Fz], -termos)))[-1])


def resultantes_padrao(m, p) -> np.ndarray:
    """(Fx, Fy, Fz) total do padrão em kN (peso próprio, forças nos nós, distribuídas, pontuais e de área)."""
    pad = m.padroes[p]
    F = np.zeros(3)
    if pad.peso_proprio and m.barras:
        F[2] = _peso_proprio(m, pad.peso_proprio, F[2])
    if pad.nos:
        F = _soma_em_ordem(F, pad.nos)
    if pad.barras:
        dirs, ls, qs = [], [], []
        for c in pad.barras:
            for a, b, qa, qb in c.trechos:
                dirs.append(c.direcao)
                ls.append(b - a)
                qs.append(qa + qb)
        F = _soma_produtos(F, dirs, ls, qs, 2)        # = d·(b − a)·(qa + qb)/2, da esquerda para a direita
    if pad.pontos:
        F = _soma_produtos(F, [c.direcao for c in pad.pontos], [float(c.P) for c in pad.pontos])
    for c in getattr(pad, "areas", []):                      # cargas de área: q (N/mm²) × área (mm²)
        if c.area in m.areas:
            from nucleo.areas import area_poligono
            A = area_poligono(np.array([m.juntas[j] for j in m.areas[c.area]["nos"]]))
            F += np.asarray(c.direcao, float) * float(c.q) * A
    return F / 1e3


def fmt(v, c=2) -> str:
    """Número com vírgula, sem zeros à direita, c casas; "0" abaixo de meia unidade da última casa."""
    return f"{v:.{c}f}".rstrip("0").rstrip(".").replace(".", ",") if abs(v) >= 10 ** -c / 2 else "0"


def texto_resultante(F) -> str:
    """ΣFx, ΣFy, ΣFz (kN) — só os componentes não nulos (árvore do estudo e página web)."""
    t = [f"Σ{e} = {fmt(v)}" for e, v in zip(("Fx", "Fy", "Fz"), F) if abs(v) > 1e-6]
    return ("; ".join(t) + " kN") if t else "resultante nula"


def _geo_flechas(proj: Projeto, combo: str):
    """A parte de flechas() que só depende da malha (18/dez: era refeita em cada combinação — 0,15 s × 23 no modelo
    grande): guardada no projeto enquanto a malha, o mapa das barras, a origem e o modelo forem os mesmos objetos.
    None = nenhuma barra do modelo na malha."""
    mod, mapa, m = proj.malha_geo(combo), proj.mapa(combo), proj.sap
    chave = (mod, mapa["barras"], m.barras, m.juntas)
    extra = (tuple(np.asarray(mapa["origem"], float).tolist()), len(m.barras), len(m.juntas), len(mod.nos))
    g = proj.__dict__.get("_flechas_geo")
    if g is not None and all(x is y for x, y in zip(g[0], chave)) and g[1] == extra:
        return g[2]
    P = proj.para_sap(combo, np.array([[n.x, n.y, n.z] for n in mod.nos]))      # = geometria(): pontos, elementos
    E = np.array([[b.ni - 1, b.nj - 1] for b in mod.barras], int).reshape(-1, 2).astype(np.int64)
    bar = np.zeros(len(mod.barras), int)
    for f, info in mapa["barras"].items():
        for e in info["elementos"]:
            bar[e - 1] = f
    bar = bar.astype(np.int64)
    # Vetorizado (16/dez, andaime de 7 mil barras: ~1 s por combinação no laço barra a barra, 60 s antes disso com a
    # busca barras × elementos). Por barra: os nós dos seus elementos em ordem crescente (o 1º é a referência de t),
    # t = posição relativa ao longo do eixo (0 a 1), ni/nj = o de menor/maior t (o 1º em caso de empate).
    ok = np.isin(bar, np.fromiter(m.barras, np.int64, len(m.barras)))
    prep = None
    if ok.any():
        nn = max(len(P), 1)
        chave_no = np.unique(np.concatenate([bar[ok] * nn + E[ok, 0], bar[ok] * nn + E[ok, 1]]))
        fb, no = chave_no // nn, chave_no % nn                    # (barra, nó) ordenados por barra e nó
        barras, ini, seg = np.unique(fb, return_index=True, return_inverse=True)
        pi = np.array([m.juntas[m.barras[int(f)]["i"]] for f in barras], float)
        pj = np.array([m.juntas[m.barras[int(f)]["j"]] for f in barras], float)
        L = np.linalg.norm(pj - pi, axis=1)
        U = (pj - pi) / np.where(L < 1e-6, 1.0, L)[:, None]
        t = np.clip(np.einsum("kx,kx->k", P[no] - P[no[ini]][seg], U[seg]) / np.where(L < 1e-6, 1.0, L)[seg], 0, 1)
        ni, nj = no[_primeiro(t, seg)][seg], no[_primeiro(-t, seg)][seg]
        prep = (no, seg, barras, L, U, t, ni, nj)
    proj.__dict__["_flechas_geo"] = (chave, extra, prep)
    return prep


def _primeiro(v, seg):
    """Índice (em no) do 1º menor v de cada barra."""
    o = np.lexsort((v, seg))
    return o[np.r_[0, np.flatnonzero(np.diff(seg[o])) + 1]]


def flechas(proj: Projeto, rod, passo: int = -1) -> dict:
    """Flecha relativa de cada barra: maior deslocamento perpendicular ao eixo, descontada a reta entre as pontas
    (Δ = δ − interpolação de δi e δj, como a 'deformação diferencial' das memórias). {barra: (Δ mm, L mm, x mm)}.
    A flecha = maior |δ − interpolação| perpendicular ao eixo (o 1º em caso de empate); a parte da malha é
    _geo_flechas (guardada)."""
    prep = _geo_flechas(proj, rod.combo)
    if prep is None:
        return {}
    no, seg, barras, L, U, t, ni, nj = prep
    D = proj.deslocamentos_sap(rod, passo)[:, :3]
    m = proj.sap
    rel = D[no] - ((1 - t)[:, None] * D[ni] + t[:, None] * D[nj])
    rel = rel - np.einsum("kx,kx->k", rel, U[seg])[:, None] * U[seg]      # só a parte perpendicular ao eixo
    d = np.linalg.norm(rel, axis=1)
    k = _primeiro(-d, seg)
    res = {int(f): ((float(d[q]), float(L[s]), float(t[q] * L[s])) if d[q] > 0 else (0.0, float(L[s]), 0.0))
           for s, (f, q) in enumerate(zip(barras, k)) if L[s] >= 1e-6}
    return {f: res[f] for f in m.barras if f in res}
