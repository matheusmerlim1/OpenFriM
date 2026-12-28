"""Ferramentas de clique na folha do detalhamento (como os comandos de anotação do SOLIDWORKS): Balão (clique numa
barra de uma vista: o número é o do item da lista de corte daquela barra) e Nota (clique onde a nota vai). Esc sai."""
from __future__ import annotations

import numpy as np

from interface.detalhe import acoes
from nucleo import idioma as I
from nucleo.detalhe import formatos as F

TOL_BARRA = 4.0            # mm de papel: clique a até isto de uma barra a escolhe


class Ferramentas:
    def __init__(self, ed):
        self.ed = ed
        self.ativa = None
        ed.ferramentas = self

    def ativar(self, nome: str | None):
        self.ativa = nome
        self.ed.vista.ferramenta = nome
        txt = {"balao": I.t("Balão: clique numa barra de uma vista (Esc sai)"),
               "nota": I.t("Nota: clique onde a nota vai (Esc sai)")}.get(nome)
        self.ed.lb_status.setText(txt or self.ed._resumo())

    def papel(self, p) -> tuple[float, float]:
        H = F.tamanho(self.ed.des.folhas[self.ed.k].formato)[1]
        return float(p.x()), float(H - p.y())

    def clique(self, p):
        x, y = self.papel(p)
        if self.ativa == "nota":
            t = self.ed.texto(I.t("Nota"), I.t("Texto da nota"), "")
            if t:
                acoes.nova_nota(self.ed, self.ed.k + 1, (x, y), t)
        elif self.ativa == "balao":
            achou = barra_no_ponto(self.ed.des.folhas[self.ed.k], x, y)
            if achou is None:
                self.ed.lb_status.setText(I.t("Nenhuma barra perto do clique: clique sobre uma barra da vista"))
                return
            v, f, (lx, ly) = achou
            acoes.balao_usuario(self.ed, v.id, f, (lx + 10.0, ly + 10.0))


def barra_no_ponto(fo, x: float, y: float):
    """(vista, barra, ponto local) da barra mais perto de (x, y) no papel, a até TOL_BARRA; senão None."""
    melhor = None
    for v in fo.vistas:
        if not len(v.geo.barras):
            continue
        lx, ly = x - v.centro[0], y - v.centro[1]
        seg = (v.geo.eixos - [v.cx, v.cy]) / v.escala
        a, b = seg[:, 0, :], seg[:, 1, :]
        d = b - a
        L2 = np.maximum((d * d).sum(axis=1), 1e-12)
        t = np.clip(((np.array([lx, ly]) - a) * d).sum(axis=1) / L2, 0, 1)
        q = a + t[:, None] * d
        dist = np.hypot(q[:, 0] - lx, q[:, 1] - ly)
        k = int(np.argmin(dist))
        if dist[k] <= TOL_BARRA and (melhor is None or dist[k] < melhor[0]):
            melhor = (float(dist[k]), v, v.geo.barras[k], (lx, ly))
    return None if melhor is None else melhor[1:]
