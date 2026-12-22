"""Referências enquanto se desenha, como no SOLIDWORKS: a linha tocada pelo cursor mostra pontas e ponto médio; no
esboço 3D, o símbolo do plano seguido (as duas setas vermelhas dos eixos do plano que o Tab escolheu, no último
ponto), a projeção tracejada da linha nesse plano e a cota do comprimento saindo da própria linha."""
from __future__ import annotations

from nucleo.idioma import texto  # dicas da vista no idioma escolhido (português: o próprio texto)
import math

import numpy as np
import pyvista as pv

from nucleo import cota_geo as CG
from nucleo.esboco_modelo.planos import Plano
from interface.esboco.util import _tracejar

COR_EIXOS = "#e53935"      # setas do plano seguido (vermelho, como o SOLIDWORKS)
COR_PROJ = "#c0ca33"       # projeção tracejada no plano (amarelo-esverdeado)
COR_COTA3D = "#616161"     # cota do comprimento (cinza)
COR_DICA = "#ff9800"       # linha tocada pelo cursor: pontas e ponto médio
NOMES_DICA = ("esb_dica_linha", "esb_dica_pontas", "esb_dica_meio")
NOMES_3D = ("esb3_eixos", "esb3_setas", "esb3_proj", "esb3_cota", "esb3_cota_setas", "esb3_txt")


def eixos_do_plano(p: Plano, o, t: float, px: float):
    """Segmentos das duas setas (eixos u e v do plano, comprimento t a partir de o) e os triângulos das pontas."""
    o = np.asarray(o, float)
    segs, tris = [], []
    for a, b in ((p.u, p.v), (p.v, p.u)):
        ponta = o + a * t
        segs.append((o, ponta))
        tris.append([ponta, ponta - a * CG.SETA * px + b * CG.SETA_L * px, ponta - a * CG.SETA * px - b * CG.SETA_L * px])
    return segs, tris


def projecao(p: Plano, ini, fim) -> list:
    """Segmentos (sem tracejar) da projeção de ini→fim no plano p que passa por ini: ini→fim' e fim'→fim."""
    ini, fim = np.asarray(ini, float), np.asarray(fim, float)
    n = p.normal
    h = float((fim - ini) @ n)
    if abs(h) < 1e-6:
        return []
    fp = fim - n * h
    return ([(ini, fp)] if np.linalg.norm(fp - ini) > 1e-6 else []) + [(fp, fim)]


def plano_da_linha(p: Plano, ini, fim) -> Plano | None:
    """Plano que contém a linha ini→fim, com a outra direção no plano seguido (ou o eixo u dele se a linha for normal
    ao plano) — é nele que a cota do comprimento é desenhada."""
    ini, fim = np.asarray(ini, float), np.asarray(fim, float)
    d = fim - ini
    L = float(np.linalg.norm(d))
    if L < 1e-6:
        return None
    u = d / L
    v = np.cross(p.normal, u)
    if np.linalg.norm(v) < 1e-6:
        v = p.u - float(p.u @ u) * u
    v = v / np.linalg.norm(v)
    if float(v @ (p.u + p.v)) < 0:
        v = -v
    return Plano("cota 3D", ini, u, v)


class Previa3DMixin:
    """Prévia de referência do esboço 3D (parte de ControleEsboco)."""

    def _previa_3d(self, pl, c3):
        for n in NOMES_3D:
            pl.remove_actor(n)
        p = self.plano
        if not (self.ativo and self.modo3d and c3 is not None and p is not None and self.base3d != "livre"):
            return
        px = self._px(pl)
        o = self.ini3d if self.ini3d is not None else np.asarray(c3, float)
        segs, tris = eixos_do_plano(p, o, 45 * px, px)
        pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=COR_EIXOS, line_width=2,
                    pickable=False, name=NOMES_3D[0])
        self._tris(pl, tris, COR_EIXOS, NOMES_3D[1])
        if self.ini3d is None or self.ferramenta not in ("linha",):
            return
        proj = [s for a, b in projecao(p, self.ini3d, c3) for s in _tracejar(a, b)]
        if proj:
            pl.add_mesh(pv.line_segments_from_points(np.array(proj).reshape(-1, 3)), color=COR_PROJ, line_width=1.5,
                        pickable=False, name=NOMES_3D[2])
        pc = plano_da_linha(p, self.ini3d, c3)
        if pc is None:
            return
        L = float(np.linalg.norm(np.asarray(c3, float) - self.ini3d))
        g = CG._alinhada(np.zeros(2), np.array([L, 0.0]), np.array([1.0, 0.0]), CG.AFASTA * px, px, f"{L:.2f}")
        pl.add_mesh(pv.line_segments_from_points(np.array([(pc.para_3d(a), pc.para_3d(b)) for a, b in g["segs"]])
                                                 .reshape(-1, 3)), color=COR_COTA3D, line_width=1.3, pickable=False,
                    name=NOMES_3D[3])
        self._tris(pl, [[pc.para_3d(q) for q in CG.triangulo_seta(a, d, px)] for a, d in g["setas"]], COR_COTA3D,
                   NOMES_3D[4])
        self._texto_3d(pl, pc, g, NOMES_3D[5])

    @staticmethod
    def _tris(pl, tris, cor, nome):
        if not tris:
            return
        V = np.array(tris, float).reshape(-1, 3)
        F = np.hstack([[3, 3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(tris))])
        pl.add_mesh(pv.PolyData(V, faces=F), color=cor, pickable=False, lighting=False, name=nome)

    def _texto_3d(self, pl, pc: Plano, g: dict, nome: str):
        """Valor da cota no meio da linha de cota, girado com ela NA TELA (a linha está num plano qualquer)."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        q3 = pc.para_3d(g["pos"])
        T = self._tela([pc.para_3d((0.0, 0.0)), pc.para_3d((1.0, 0.0))])
        dx, dy = T[1] - T[0]
        ang = math.degrees(math.atan2(dy, dx)) if abs(dx) + abs(dy) > 1e-9 else 0.0
        while ang > 90.0 + 1e-6:
            ang -= 180.0
        while ang <= -90.0 + 1e-6:
            ang += 180.0
        tx = vtkTextActor()
        tx.SetInput(texto(g["texto"]))
        tp = tx.GetTextProperty()
        tp.SetFontFamilyToArial()
        tp.SetFontSize(max(8, self.j._fonte() - 4) + 3)
        tp.SetColor(*[int(COR_COTA3D[i:i + 2], 16) / 255 for i in (1, 3, 5)])
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToCentered()
        tp.SetOrientation(ang)
        tx.GetPositionCoordinate().SetCoordinateSystemToWorld()
        tx.GetPositionCoordinate().SetValue(*q3)
        pl.add_actor(tx, reset_camera=False, pickable=False, name=nome)

    def _previa_dica(self, pl):
        """Linha que o cursor tocou (em Linha, Retângulo e demais ferramentas de desenho): destacada em laranja, com
        as pontas e o ponto médio marcados — clicar neles encaixa (ponta / meio), como no SOLIDWORKS."""
        for n in NOMES_DICA:
            pl.remove_actor(n)
        ln = self.dica_linha
        if ln is None or not self.ativo or self.ferramenta in ("selecionar", "cota") or \
                not any(ln is x for x in self.linhas):
            return
        a, b = np.asarray(ln["a"], float), np.asarray(ln["b"], float)
        pl.add_mesh(pv.line_segments_from_points(np.array([a, b])), color=COR_DICA, line_width=2, pickable=False,
                    name=NOMES_DICA[0])
        pl.add_mesh(pv.PolyData(np.array([a, b])), color=COR_DICA, point_size=8, render_points_as_spheres=True,
                    pickable=False, name=NOMES_DICA[1])
        pl.add_mesh(pv.PolyData(np.array([(a + b) / 2])), color=COR_DICA, point_size=11, render_points_as_spheres=False,
                    pickable=False, name=NOMES_DICA[2])
