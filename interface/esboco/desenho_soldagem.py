"""Desenho dos acessórios de soldagem na vista: tampas e reforços como sólidos (cor de aço), cordões de solda como
tubo laranja em volta da ponta da barra, e as marcas do que já foi clicado com uma ferramenta aberta."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo import acessorios as ACC
from nucleo import chapas as CH

COR_ACESSORIO = "#8d99a6"
COR_SOLDA = "#ff8f00"


class DesenhoSoldagemMixin:
    """Acessórios de soldagem na vista. (parte de ControleEsboco)."""

    def _prisma(self, pl, anel, vet, nome):
        vet = np.asarray(vet, float)
        t = float(np.linalg.norm(vet))
        if t <= 0:
            return
        P, F = CH.malha_solido(None, prismas=[{"anel": np.asarray(anel, float), "furos": [], "n": vet / t, "de": 0.0,
                                               "ate": t}])
        if len(P):
            pl.add_mesh(pv.PolyData(P, faces=np.array(F)), color=COR_ACESSORIO, show_edges=False, pickable=False,
                        name=nome, smooth_shading=False)

    def desenhar_acessorios(self, pl):
        m = self.m
        lim = self.limite_tempo()
        for a in (getattr(m, "esboco", None) or {}).get("acessorios", []):
            if lim is not None and (a.get("t", 0) > lim or any(m.barras.get(f, {}).get("t", 0) > lim
                                                               for f in a.get("barras", []))):
                continue                                      # editando esboço anterior ao acessório
            try:
                if a["tipo"] == "tampa":
                    base, vet = ACC.prisma_tampa(m, a)
                    self._prisma(pl, base, vet, f"acc_{a['nome']}")
                elif a["tipo"] == "reforco":
                    _, tri = ACC.triangulo_reforco(m, a)
                    n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
                    n = n / np.linalg.norm(n) * a["espessura"]
                    self._prisma(pl, tri - n / 2, n, f"acc_{a['nome']}")
                else:
                    C = ACC.contorno_solda(m, a)
                    linha = pv.PolyData(np.vstack([C, C[:1]]))
                    linha.lines = np.r_[len(C) + 1, np.arange(len(C) + 1)]
                    pl.add_mesh(linha.tube(radius=max(0.6 * a["perna"], 1.0)), color=COR_SOLDA, pickable=False,
                                name=f"acc_{a['nome']}")
            except (KeyError, ValueError, IndexError, ZeroDivisionError):
                continue
        pts = getattr(self, "_fs_pts", None)
        if self.ferr_solda and pts:
            pl.add_mesh(pv.PolyData(np.array(pts, float)), color="#ff6f00", point_size=14,
                        render_points_as_spheres=True, pickable=False, name="solda_sel")
        self.desenhar_trelica(pl)                       # prévia da treliça/torre com os valores do PropertyManager
