"""Desenho dos acessórios de soldagem na vista: tampas e reforços como sólidos (cor de aço), cordões de solda como
tubo laranja em volta da ponta da barra, e as marcas do que já foi clicado com uma ferramenta aberta."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo import acessorios as ACC
from nucleo import chapas as CH

COR_ACESSORIO = "#8d99a6"
COR_SOLDA = "#ff8f00"
COR_MARCADA = "#1e88e5"                                   # barra clicada com a ferramenta aberta (azul de seleção)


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
            if self.ferr_solda and (getattr(self, "_fs", None) or {}).get("editando") == a["nome"]:
                continue                                      # sendo editado: a prévia amarela fica no lugar
            try:
                if a["tipo"] == "tampa":
                    base, vet = ACC.prisma_tampa(m, a)
                    self._prisma(pl, base, vet, f"acc_{a['nome']}")
                elif a["tipo"] == "reforco":
                    from nucleo.reforco import geometria
                    for k, (anel, vet) in enumerate(geometria(m, a)["chapas"]):
                        self._prisma(pl, anel, vet, f"acc_{a['nome']}" + (f"_{k}" if k else ""))
                else:
                    C = ACC.contorno_solda(m, a)
                    linha = pv.PolyData(np.vstack([C, C[:1]]))
                    linha.lines = np.r_[len(C) + 1, np.arange(len(C) + 1)]
                    pl.add_mesh(linha.tube(radius=max(0.6 * a["perna"], 1.0)), color=COR_SOLDA, pickable=False,
                                name=f"acc_{a['nome']}")
            except (KeyError, ValueError, IndexError, ZeroDivisionError):
                continue
        pts = getattr(self, "_fs_pts", None)
        self.desenhar_tubo_novo(pl)                     # Incluir tubo: o tubo que vai entrar, já com Ø
        if self.desenhar_barras_marcadas(pl):
            pts = None                                  # a barra marcada já muda de cor: sem bolinha (16/dez)
        if self.ferr_solda and pts:
            pl.add_mesh(pv.PolyData(np.array(pts, float)), color="#ff6f00", point_size=14,
                        render_points_as_spheres=True, pickable=False, name="solda_sel")
        self.desenhar_previa_solda(pl)                  # corte/furo/chanfro/tampa/reforço como vão ficar
        self.desenhar_trelica(pl)                       # prévia da treliça/torre com os valores do PropertyManager
        self.desenhar_previa_reforco(pl)                # prévia amarela do reforço (acoes_reforco)
        self.desenhar_limites_aparo(pl)                 # Aparar/Estender de perfil: limite em rosa (acoes_aparo)

    def desenhar_barras_marcadas(self, pl) -> bool:
        """Barras já clicadas na ferramenta aberta (Ajustar/Remover tubo, Aparar…) mudam de cor, mais grossas — como
        a seleção do SOLIDWORKS. Devolve se desenhou alguma."""
        fs, m = getattr(self, "_fs", None) or {}, self.m
        bs = [f for f in list(fs.get("barras") or []) + ([fs["barra"]] if fs.get("barra") is not None else [])
              if f in m.barras] if self.ferr_solda else []
        if not bs:
            pl.remove_actor("solda_barras")
            return False
        segs = np.array([(m.juntas[m.barras[f]["i"]], m.juntas[m.barras[f]["j"]]) for f in bs], float).reshape(-1, 3)
        pl.add_mesh(pv.line_segments_from_points(segs), color=COR_MARCADA, line_width=7, pickable=False,
                    name="solda_barras", reset_camera=False)
        return True

    def desenhar_tubo_novo(self, pl) -> bool:
        """Incluir tubo com os dois pontos dados: prévia do tubo (cilindro Ø do PropertyManager com Estrutura: perfis;
        senão, a linha) — pedido de 16/dez: antes só apareciam as bolinhas."""
        pts = getattr(self, "_fs_pts", None) or []
        if self.ferr_solda != "incluir_tubo" or len(pts) != 2:
            pl.remove_actor("tubo_novo")
            return False
        a, b = (np.asarray(q, float) for q in pts)
        L = float(np.linalg.norm(b - a))
        if L <= 1e-6:
            return False
        ck = getattr(self.j, "ck_perfis", None)
        if ck is not None and ck.isChecked():
            D = float(self.pfs.valores().get("diametro", 48.3))
            forma = pv.Cylinder(center=(a + b) / 2, direction=b - a, radius=D / 2, height=L, resolution=24)
            pl.add_mesh(forma, color=COR_MARCADA, opacity=0.85, pickable=False, name="tubo_novo", reset_camera=False)
        else:
            pl.add_mesh(pv.Line(a, b), color=COR_MARCADA, line_width=6, pickable=False, name="tubo_novo",
                        reset_camera=False)
        return True
