"""Topologia por corpo a partir dos nós Parasolid (nucleo.sldprt.parasolid.nos), em mm.

Convenções verificadas em arquivos reais do SOLIDWORKS 2024 (modelador 34.1): o vértice de uma semiaresta (fin)
é o da PONTA dela; a aresta aponta a semiaresta positiva, logo vai do vértice da semiaresta "outro" ao da
semiaresta da aresta; arco de círculo = sentido anti-horário em torno da normal (sentido da curva '+'; '−'
inverte). Dono: vértice e aresta apontam o corpo; a face aponta a casca, que aponta o corpo."""
from __future__ import annotations

import math

import numpy as np

from .parasolid import NULO

MM = 1000.0                    # Parasolid em metro → mm


def _mm(v):
    return np.asarray(v, float) * MM


def _curva_mm(c: dict) -> dict:
    out = {"tipo": c["tipo"], "sentido": 1 if c.get("sentido", "+") == "+" else -1}
    if c["tipo"] == "reta":
        out.update(pos=_mm(c["pos"]), dir=np.asarray(c["dir"], float))
    else:
        out.update(centro=_mm(c["centro"]), normal=np.asarray(c["normal"], float),
                   eixo_x=np.asarray(c["eixo_x"], float), raio=c["raio"] * MM)
        if c["tipo"] == "elipse":
            out["raio2"] = c["raio2"] * MM
    return out


def _superficie_mm(s: dict) -> dict:
    out = {"tipo": s["tipo"]}
    for k in ("pos", "centro"):
        if k in s:
            out[k] = _mm(s[k])
    for k in ("normal", "eixo", "eixo_x"):
        if k in s:
            out[k] = np.asarray(s[k], float)
    for k in ("raio", "raio2"):
        if k in s:
            out[k] = s[k] * MM
    return out


def corpos(N: dict) -> dict[int, dict]:
    """{corpo: {"vertices": {id: xyz}, "arestas": {id: {"curva", "a", "b"}}, "faces": {id: {"sup", "lacos"}}}}.

    a/b = início e fim da aresta (None numa aresta fechada sem vértice: círculo completo); "lacos" = listas de
    (aresta, sentido da semiaresta) na ordem do laço."""
    F, V, P = N["fins"], N["vertices"], N["pontos"]
    out: dict[int, dict] = {}

    def corpo(i):
        return out.setdefault(i, {"vertices": {}, "arestas": {}, "faces": {}})

    for i, v in V.items():
        corpo(v["dono"])["vertices"][i] = _mm(P[v["ponto"]]["pos"])
    for i, a in N["arestas"].items():
        fe = F[a["fin"]]
        fs = F.get(fe["outro"])
        ve, vs = fe["vertice"], (fs["vertice"] if fs else NULO)
        pa = _mm(P[V[vs]["ponto"]]["pos"]) if vs in V else None
        pb = _mm(P[V[ve]["ponto"]]["pos"]) if ve in V else None
        c = N["curvas"].get(a["curva"])
        corpo(a["dono"])["arestas"][i] = {"curva": _curva_mm(c) if c else None, "a": pa, "b": pb}
    cascas = N["cascas"]
    por_face: dict[int, list] = {}
    for lc in N["lacos"].values():
        por_face.setdefault(lc["face"], []).append(lc)
    for i, f in N["faces"].items():
        if f["casca"] not in cascas:
            continue
        lacos = []
        for lc in por_face.get(i, ()):
            seq, fi = [], lc["fin"]
            while fi in F and len(seq) < 100000:
                seq.append((F[fi]["aresta"], 1 if F[fi]["sentido"] == "+" else -1))
                fi = F[fi]["frente"]
                if fi == lc["fin"]:
                    break
            lacos.append(seq)
        sup = _superficie_mm(N["superficies"][f["superficie"]])
        sup["sentido_face"] = 1 if f["sentido"] == "+" else -1
        corpo(cascas[f["casca"]]["corpo"])["faces"][i] = {"sup": sup, "lacos": lacos}
    return out


def pontos_da_aresta(ar: dict, passo_graus: float = 10.0) -> np.ndarray:
    """Pontos (mm) ao longo da aresta: reta = as pontas; círculo/elipse = amostrado de passo_graus."""
    c, a, b = ar["curva"], ar["a"], ar["b"]
    if c is None or c["tipo"] == "reta":
        return np.array([p for p in (a, b) if p is not None]).reshape(-1, 3)
    n = c["normal"] * c["sentido"]
    x = c["eixo_x"] - n * float(c["eixo_x"] @ n)
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    r1, r2 = c["raio"], c.get("raio2", c["raio"])
    if a is None or b is None:
        t0, t1 = 0.0, 2 * math.pi
    else:
        t0 = math.atan2((a - c["centro"]) @ y / r2, (a - c["centro"]) @ x / r1)
        t1 = math.atan2((b - c["centro"]) @ y / r2, (b - c["centro"]) @ x / r1)
        while t1 <= t0 + 1e-12:
            t1 += 2 * math.pi
    k = max(2, int(math.ceil(math.degrees(t1 - t0) / passo_graus)))
    t = np.linspace(t0, t1, k + 1)
    return c["centro"] + np.outer(r1 * np.cos(t), x) + np.outer(r2 * np.sin(t), y)


def caixa(corpo: dict) -> tuple[np.ndarray, np.ndarray]:
    """(mínimo, máximo) xyz (mm) do corpo pelos vértices e pontos das arestas curvas."""
    pts = [p for ar in corpo["arestas"].values() for p in pontos_da_aresta(ar, 30.0)]
    pts += list(corpo["vertices"].values())
    if not pts:
        z = np.zeros(3)
        return z, z
    P = np.array(pts)
    return P.min(axis=0), P.max(axis=0)
