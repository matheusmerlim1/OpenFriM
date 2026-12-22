"""Cota do campo em foco (pedido de 22/dez): clicando numa caixa de configuração (ex.: "Comprimento do painel" da
Treliça), a vista 3D mostra uma cota com setas e o valor onde aquela medida fica no modelo/prévia; trocou de caixa,
a cota some; mudou o valor (Enter, setas ou digitando), a cota acompanha.

Uso genérico: registrar(campo, geometria, plotter) — geometria(digitado=None) → {"p1", "p2", "dir", "off",
"texto"} (pontos 3D em mm, direção do afastamento, afastamento, texto) ou None; plotter() → o pyvista onde desenhar.
Só o ator da cota é trocado (nome fixo, não selecionável, sem mexer na câmera nem no modelo); ele vai para a camada
de cima (SimbolosMixin._camada_sobre), visível mesmo dentro dos perfis 3D. reaplicar(pl) põe de volta depois de um
redesenho completo da vista (pl.clear())."""
from __future__ import annotations

import numpy as np
import pyvista as pv
from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QComboBox, QLineEdit

NOME = "cota_campo"
COR = "#c51162"                 # magenta forte: lê no fundo claro e no escuro, diferente da prévia (verde) e da seleção
COR_TEXTO = "#ffffff"
ESPERA_DIGITAR_MS = 80


def _cota_do_widget(w):
    """O campo registrado que contém w (o foco pode estar na caixa de texto interna de um spin/lista)."""
    for _ in range(4):
        if w is None:
            return None
        if getattr(w, "_ofm_cota", None) is not None:
            return w
        w = w.parent()
    return None


def linhas_da_cota(g: dict) -> np.ndarray:
    """Segmentos (2k × 3) da cota: duas linhas de chamada, a linha de cota e as setas nas pontas."""
    p1, p2, d, off = (np.asarray(g[k], float) for k in ("p1", "p2", "dir", "off"))
    q1, q2 = p1 + d * off, p2 + d * off
    L = float(np.linalg.norm(q2 - q1))
    u = (q2 - q1) / L if L > 1e-9 else np.array([1.0, 0, 0])
    s = min(0.18 * L, 0.35 * float(off) + 1e-9, 120.0)
    passa = d * 0.12 * float(off)
    segs = [(p1, q1 + passa), (p2, q2 + passa), (q1, q2)]
    for q, sinal in ((q1, 1.0), (q2, -1.0)):
        segs += [(q, q + sinal * u * s + d * s * 0.35), (q, q + sinal * u * s - d * s * 0.35)]
    return np.array(segs, float).reshape(-1, 3)


class GerenteCota(QObject):
    """Segue o foco da aplicação: campo registrado ganhou foco → desenha; perdeu → tira."""

    def __init__(self):
        super().__init__()
        self.campo = None
        self.pl = None
        self.geo = None                      # última geometria desenhada (testes)
        self._digitado = None
        self._espera = QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.timeout.connect(lambda: self.mostrar(self._digitado))
        QApplication.instance().focusChanged.connect(self.foco)

    def foco(self, _velho, novo):
        c = _cota_do_widget(novo)
        if c is self.campo:
            return
        self.esconder()
        if c is not None:
            self.campo = c
            self.mostrar()

    def mudou(self, campo):
        if campo is self.campo:
            self._digitado = None
            QTimer.singleShot(0, lambda: self.mostrar() if campo is self.campo else None)   # depois do redesenho

    def digitando(self, campo, texto: str):
        if campo is not self.campo or not isinstance(campo, QAbstractSpinBox):
            return
        try:
            self._digitado = float(campo.valueFromText(texto))
        except (ValueError, TypeError, AttributeError):
            return
        self._espera.start(ESPERA_DIGITAR_MS)

    def mostrar(self, digitado=None):
        c = self.campo
        if c is None:
            return
        geometria, plotter = c._ofm_cota
        try:
            pl, g = plotter(), geometria(digitado)
        except Exception:  # noqa: BLE001 — cota é só visual: sem cota se a geometria não sai
            pl, g = None, None
        self._tirar()
        if pl is None or g is None:
            return
        self.pl, self.geo = pl, g
        desenhar(pl, g)

    def reaplicar(self, pl):
        """A vista foi redesenhada (pl.clear()): a cota do campo em foco volta."""
        if self.campo is not None and self.geo is not None and pl is self.pl:
            desenhar(pl, self.geo)

    def _tirar(self):
        if self.pl is not None:
            tirar(self.pl)
        self.pl, self.geo = None, None

    def esconder(self):
        self._espera.stop()
        self._tirar()
        self.campo = None


def desenhar(pl, g: dict):
    """Linhas e texto da cota no plotter (troca os anteriores pelo nome; não mexe na câmera)."""
    tirar(pl, render=False)
    P = linhas_da_cota(g)
    ator = pl.add_mesh(pv.line_segments_from_points(P), color=COR, line_width=2.5, pickable=False, name=NOME,
                       reset_camera=False, render=False)
    meio = (np.asarray(g["p1"], float) + np.asarray(g["p2"], float)) / 2 + np.asarray(g["dir"], float) * g["off"]
    pl.add_point_labels(np.array([meio]), [g["texto"]], font_size=13, bold=True, text_color=COR_TEXTO,
                        shape_color=COR, shape_opacity=0.92, show_points=False, always_visible=True,
                        pickable=False, name=NOME + "_txt", reset_camera=False, render=False)
    try:
        from interface.janela.simbolos import SimbolosMixin
        SimbolosMixin._camada_sobre(pl).AddActor(ator)          # por cima dos perfis 3D
        pl.renderer.RemoveActor(ator)
        pl._ofm_cota_ator = ator
    except Exception:  # noqa: BLE001 — sem camada de cima: fica na normal
        pl._ofm_cota_ator = None
    pl.render()


def tirar(pl, render: bool = True):
    ator = getattr(pl, "_ofm_cota_ator", None)
    if ator is not None:
        ov = getattr(pl, "_ofm_sobre", None)
        if ov is not None:
            ov.RemoveActor(ator)
        pl._ofm_cota_ator = None
    pl.remove_actor(NOME, render=False)
    pl.remove_actor(NOME + "_txt", render=False)
    if render:
        pl.render()


_GERENTE: GerenteCota | None = None


def gerente() -> GerenteCota:
    global _GERENTE
    if _GERENTE is None:
        _GERENTE = GerenteCota()
    return _GERENTE


def registrar(campo, geometria, plotter):
    """Liga a cota no campo (QLineEdit, spin, lista…). geometria(digitado=None) → dict | None; plotter() → pyvista."""
    g = gerente()
    novo = getattr(campo, "_ofm_cota", None) is None
    campo._ofm_cota = (geometria, plotter)
    if not novo:
        return
    if isinstance(campo, QAbstractSpinBox):
        campo.valueChanged.connect(lambda *_: g.mudou(campo))
        campo.lineEdit().textEdited.connect(lambda txt: g.digitando(campo, txt))
    elif isinstance(campo, QComboBox):
        campo.currentIndexChanged.connect(lambda *_: g.mudou(campo))
    elif isinstance(campo, QLineEdit) or hasattr(campo, "textChanged"):
        campo.textChanged.connect(lambda *_: g.mudou(campo))
    if campo.hasFocus() or (QApplication.focusWidget() is not None and
                            _cota_do_widget(QApplication.focusWidget()) is campo):
        g.foco(None, QApplication.focusWidget())


def reaplicar(pl):
    if _GERENTE is not None:
        _GERENTE.reaplicar(pl)
