"""Sapatas na vista 3D (22/dez): sólido de concreto translúcido sob cada nó com sapata — base A × B, borda h0, chanfro
até o topo (pilar + 50 mm de cada lado) e o pedestal, se houver. Não pega clique (pickable=False: o clique continua
no nó). Botão "Mostrar sapatas" (j.mostrar_sapatas) liga/desliga. Com o painel no tipo "sapata", os nós escolhidos
mostram a prévia em laranja com os dados do painel. Só desenho: a análise não vê o sólido (nucleo/sapatas)."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo import sapatas_dados as D

COR = "#9e9e9e"
COR_PREVIA = "#ff6d00"
OPACIDADE = 0.55


def solido(p, s: dict, a0: float, b0: float) -> pv.PolyData:
    """Sapata (e pedestal) com o topo no nó p (mm, Z para cima)."""
    p = np.asarray(p, float)
    hp = s["hp"] if s["ped"] else 0.0
    topo = p[2] - hp
    base = topo - s["h"]
    A, B = s["A"] / 2, s["B"] / 2
    at, bt = min(A, a0 / 2 + D.FOLGA_TOPO), min(B, b0 / 2 + D.FOLGA_TOPO)
    h0 = min(s["h0"], s["h"]) if s["h0"] > 0 else s["h"]
    cam = [(A, B, base), (A, B, base + h0), (at, bt, topo)]
    pts = np.array([[p[0] + sx * a, p[1] + sy * b, z] for a, b, z in cam for sx in (-1, 1) for sy in (-1, 1)])
    anel = [0, 2, 3, 1]                                      # (−,−) (+,−) (+,+) (−,+) em cada nível
    faces = [4, *anel[::-1], 4, *(8 + i for i in anel)]      # base e topo
    for n in (0, 4):                                         # lados: base → borda h0 e borda → topo (chanfro)
        for k in range(4):
            i, i2 = anel[k], anel[(k + 1) % 4]
            faces += [4, n + i, n + i2, n + 4 + i2, n + 4 + i]
    malha = pv.PolyData(pts, faces=np.array(faces))
    if s["ped"] and hp > 0:
        ap, bp = s["ap"] / 2, s["bp"] / 2
        malha = malha.merge(pv.Box((p[0] - ap, p[0] + ap, p[1] - bp, p[1] + bp, topo, p[2])))
    return malha


def solidos(m, dados_por_no: dict) -> pv.PolyData | None:
    from nucleo import sapatas as SP
    blocos = []
    for j, s in dados_por_no.items():
        if j not in m.juntas:
            continue
        try:
            s = D.normalizar(s)
            a0, b0, _ = SP.pilar(m, j, s)
        except ValueError:
            continue
        blocos.append(solido(m.juntas[j], s, a0, b0))
    if not blocos:
        return None
    out = blocos[0]
    for b in blocos[1:]:
        out = out.merge(b)
    return out


def desenhar(j, pl) -> int:
    """Desenha as sapatas do modelo e a prévia do painel. Devolve o nº de sólidos desenhados."""
    m = j.proj.sap
    n = 0
    previa = getattr(j, "cc_tipo", None) == "sapata"
    if getattr(j, "mostrar_sapatas", True):
        existentes = {k: v for k, v in getattr(m, "sapatas", {}).items()
                      if not (previa and k in getattr(j, "cc_sel", []))}
        sol = solidos(m, existentes)
        if sol is not None:
            pl.add_mesh(sol, color=COR, opacity=OPACIDADE, pickable=False, name="sapatas", smooth_shading=False)
            n += len(existentes)
    if previa:
        par = (getattr(j, "_cc_par", {}) or {}).get("sapata") or D.PADRAO
        sel = [k for k in getattr(j, "cc_sel", []) if k in m.juntas]
        sol = solidos(m, {k: par for k in sel})
        if sol is not None:
            pl.add_mesh(sol, color=COR_PREVIA, opacity=0.4, pickable=False, name="sapatas_previa")
            n += len(sel)
    return n
