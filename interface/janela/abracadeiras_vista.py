"""Abraçadeiras na vista 3D (pedido de 16/dez): só o MARCADOR do pior caso (abraçadeira de maior razão e tubo de maior
razão pela equação (9)) com um rótulo CURTO ("nó 6 · 0,05"), posto fora do contorno do modelo na tela, com linha de
chamada até o marcador e arrastável com o mouse (mesmo mecanismo dos valores do resultado: _rot_desloc). O texto
detalhado vai para o log, para a tabela e para a dica ao passar o mouse sobre o marcador ou o rótulo."""
from __future__ import annotations

import numpy as np

COR_MAIOR, COR_PONTO = "#b71c1c", "#0d47a1"
TOL_DICA = 16.0                                   # px: distância do cursor ao marcador/rótulo para mostrar a dica


def num(x: float) -> str:
    """Razão com 2 casas e vírgula decimal."""
    return f"{x:.2f}".replace(".", ",")


def rotulo_no(nome, razao: float) -> str:
    """Rótulo curto da abraçadeira na vista."""
    return f"nó {nome} · {num(razao)}"


def rotulo_tubo(nome, razao: float) -> str:
    """Rótulo curto do tubo de maior razão (equação (9)) na vista."""
    return f"tubo {nome} · eq. (9) {num(razao)}"


class AbracadeirasVistaMixin:
    """Marcador + rótulo curto arrastável + dica do pior caso (parte de Janela, via AbracadeirasMixin)."""

    def _na_tela(self, p) -> np.ndarray:
        ren = self.vista.renderer
        ren.SetWorldPoint(*p, 1.0)
        ren.WorldToDisplay()
        return np.array(ren.GetDisplayPoint()[:2], float)

    def _fonte_abrac(self) -> int:
        return max(9, int(self._fonte()))

    def _caixa_texto(self, texto: str) -> tuple[float, float]:
        """Largura e altura aproximadas (px) do rótulo na tela."""
        f = self._fonte_abrac()
        return 0.62 * f * len(texto) + 8, 1.6 * f + 6

    def _lugar_fora(self, p0, texto: str, ocupados: list) -> np.ndarray:
        """Ponto 3D (na profundidade de p0) para o rótulo: ao lado do contorno do modelo na tela, no lado mais perto
        do marcador (esquerda, direita, embaixo, em cima), sem sair da vista nem subir no cabeçalho; ocupados =
        posições na tela de rótulos já postos (não empilha um sobre o outro)."""
        ren = self.vista.renderer
        w, h = ren.GetSize()
        P = np.array([self._na_tela(q) for q in self.proj.sap.juntas.values()], float)
        (x0, y0), (x1, y1) = P.min(axis=0), P.max(axis=0)
        px, py = self._na_tela(p0)
        tw, th = self._caixa_texto(texto)
        mg, topo, meia = 24.0, h - 90.0, tw / 2
        cands = []
        if x0 - mg - tw >= 6:
            cands.append((px - x0, (x0 - mg - meia, py)))
        if x1 + mg + tw <= w - 6:
            cands.append((x1 - px, (x1 + mg + meia, py)))
        if y0 - mg - th >= 6:
            cands.append((py - y0, (px, y0 - mg - th / 2)))
        if y1 + mg + th <= topo:
            cands.append((y1 - py, (px, y1 + mg + th / 2)))
        sx, sy = min(cands, key=lambda c: c[0])[1] if cands else (px, py + 3 * th)
        sx = float(np.clip(sx, meia + 6, max(meia + 6, w - meia - 6)))
        sy = float(np.clip(sy, th, max(th, topo - th)))
        for _ in range(8):                                  # não fica em cima de outro rótulo já posto
            if not any(abs(sy - oy) < 1.3 * th and abs(sx - ox) < tw for ox, oy in ocupados):
                break
            sy = sy - 1.4 * th if sy - 1.4 * th >= th else sy + 1.4 * th
        ocupados.append((sx, sy))
        return self._mundo_na_tela(sx, sy, np.asarray(p0, float))

    def _rotulo_arrastavel(self, pl, nome: str, chave: tuple, p0, texto: str, cor: str, detalhe: str,
                           ocupados: list) -> np.ndarray:
        """Rótulo curto com linha de chamada até p0; posição arrastada pelo usuário (por vista e chave) ou automática
        fora do modelo. Na vista principal entra na lista dos arrastáveis e das dicas."""
        import pyvista as pv
        p0 = np.asarray(p0, float)
        d = getattr(self, "_rot_desloc", {}).get((self.cb_vista.currentText(), chave))
        pos = p0 + np.asarray(d, float) if d is not None else self._lugar_fora(p0, texto, ocupados)
        if np.linalg.norm(pos - p0) > 1e-9:
            pl.add_mesh(pv.Line(p0, pos), color=cor, line_width=1, pickable=False, name=nome + "_chamada")
        pl.add_point_labels([pos], [texto], font_size=self._fonte_abrac(), text_color=cor, point_size=1,
                            shape_color="white", shape_opacity=0.85, always_visible=True, name=nome, pickable=False,
                            justification_horizontal="center", justification_vertical="center")
        if pl is self.vista:
            self._rotulos_abrac.append((chave, p0, pos))
            self._marcas_abrac += [(p0, detalhe), (pos, detalhe)]
        return pos

    def _limpar_marcas_abrac(self, pl):
        if pl is self.vista:
            self._rotulos_abrac, self._marcas_abrac = [], []

    def dica_abracadeira(self, x, y) -> str | None:
        """Texto detalhado do marcador/rótulo sob o cursor (pixels do VTK), ou None."""
        melhor, dmin = None, TOL_DICA
        for p, txt in getattr(self, "_marcas_abrac", []):
            d = float(np.linalg.norm(self._na_tela(p) - (x, y)))
            if d < dmin:
                melhor, dmin = txt, d
        return melhor

    def passar_abracadeira(self, x, y) -> bool:
        """Mouse sobre o marcador: mostra a dica com o detalhe (fator e forças de cada abraçadeira do nó)."""
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QToolTip
        txt = self.dica_abracadeira(x, y) if getattr(self, "_marcas_abrac", None) else None
        if txt:
            QToolTip.showText(QCursor.pos(), txt, self.vista)
            self._dica_abrac = txt
        elif getattr(self, "_dica_abrac", None):
            QToolTip.hideText()
            self._dica_abrac = None
        return bool(txt)
