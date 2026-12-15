"""Aparar/Estender membro (como o Aparar/Estender dos Weldments do SOLIDWORKS): a ponta da barra mais perto do limite
vai até o eixo da barra-limite — encurta se passa dele, alonga se não chega — e as duas ficam ligadas num nó comum
(a barra-limite é partida ali). A linha do esboço com o perfil acompanha a ponta."""
from __future__ import annotations

import numpy as np


def _eixo(m, f):
    b = m.barras[f]
    return np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)


def encontro(m, f: int, limite: int, tol: float = 1.0) -> tuple[np.ndarray, float, float]:
    """(ponto, s ao longo de f desde o nó I, t ao longo do limite desde o nó I) onde o eixo de f (prolongado) encontra
    o eixo do limite. ValueError se são paralelos, se não se cruzam (distância > tol) ou se o encontro cai fora do
    limite."""
    A, B = _eixo(m, f)
    C, D = _eixo(m, limite)
    L, Lc = float(np.linalg.norm(B - A)), float(np.linalg.norm(D - C))
    u, v = (B - A) / L, (D - C) / Lc
    w0 = A - C
    b = float(u @ v)
    den = 1.0 - b * b
    if den < 1e-9:
        raise ValueError("as barras são paralelas: não há encontro")
    d, e = float(u @ w0), float(v @ w0)
    s, t = (b * e - d) / den, (e - b * d) / den
    P, Q = A + s * u, C + t * v
    if np.linalg.norm(P - Q) > tol:
        raise ValueError(f"os eixos não se cruzam (passam a {np.linalg.norm(P - Q):.1f} mm um do outro)")
    if t < -tol or t > Lc + tol:
        raise ValueError("o encontro cai fora da barra-limite")
    return Q, s, t


def _trecho_do_limite(m, f, limite, tol):
    """O membro-limite pode estar partido em várias barras: a que contém o encontro (colinear com a clicada)."""
    try:
        encontro(m, f, limite, tol)
        return limite
    except ValueError as ex:
        if "fora da barra" not in str(ex):
            raise
    C, D = _eixo(m, limite)
    v = (D - C) / np.linalg.norm(D - C)
    for g in m.barras:
        if g in (f, limite):
            continue
        E, F = _eixo(m, g)
        if np.linalg.norm(np.cross(F - E, v)) > 1e-6 * np.linalg.norm(F - E) or \
                np.linalg.norm(np.cross(E - C, v)) > tol:
            continue
        try:
            encontro(m, f, g, tol)
            return g
        except ValueError:
            continue
    raise ValueError("o encontro cai fora da barra-limite")


def aparar_estender(m, f: int, limite: int, tol: float = 1.0) -> dict:
    """Leva a ponta de f mais perto do encontro até o eixo do limite. Devolve {"ponta", "no", "antes", "depois",
    "delta" (mm; + alongou, − encurtou), "partida" (barra nova do limite ou None)}."""
    from .edicao.nos_barras import partir_barra
    from .esboco import esboco_do_modelo
    from .modelador import adicionar_no, remover_no
    if f == limite:
        raise ValueError("escolha uma barra-limite diferente")
    limite = _trecho_do_limite(m, f, limite, tol)
    P, s, t = encontro(m, f, limite, tol)
    A, B = _eixo(m, f)
    L = float(np.linalg.norm(B - A))
    ponta = "i" if abs(s) < abs(L - s) else "j"
    antes = A if ponta == "i" else B
    delta = (-s if ponta == "i" else s - L)
    if abs(delta) <= tol and m.barras[f][ponta] in (m.barras[limite]["i"], m.barras[limite]["j"]):
        return {"ponta": ponta, "no": m.barras[f][ponta], "antes": antes, "depois": P, "delta": 0.0, "partida": None}
    no = next((j for j, q in m.juntas.items() if np.linalg.norm(np.asarray(q, float) - P) <= tol), None)
    if no is None:
        no = adicionar_no(m, *[float(x) for x in P])
    partida = None
    C, D = _eixo(m, limite)
    if tol < t < float(np.linalg.norm(D - C)) - tol and no not in (m.barras[limite]["i"], m.barras[limite]["j"]):
        partida = partir_barra(m, limite, no)
    velho = m.barras[f][ponta]
    m.barras[f][ponta] = no
    usados = {b[e] for b in m.barras.values() for e in ("i", "j")}
    carregados = {j for p in m.padroes.values() for j, _ in p.nos}
    if velho not in usados and velho not in m.restricoes and velho not in carregados:
        remover_no(m, velho)
    for ln in esboco_do_modelo(m)["linhas"]:                     # a linha do membro acompanha a ponta
        if not ln.get("perfil"):
            continue
        for e in ("a", "b"):
            if np.linalg.norm(ln[e] - antes) <= tol:
                outra = ln["b" if e == "a" else "a"]
                if np.linalg.norm(np.cross(outra - antes, P - antes)) <= tol * max(np.linalg.norm(P - antes), 1.0):
                    ln[e] = np.asarray(P, float).copy()
    return {"ponta": ponta, "no": no, "antes": antes, "depois": P, "delta": float(delta), "partida": partida}
