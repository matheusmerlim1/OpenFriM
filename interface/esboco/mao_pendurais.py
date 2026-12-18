"""Tabela "Pendurais" do painel Mão francesa (pedido de 18/dez: "ajustar a posição de cada pendural, não dá pra
colocar coordenadas"): uma linha por pendural — os iguais também — com a distância da torre e o ponto global X, Y, Z
onde ele encontra o eixo da viga (1ª mão francesa). Editar a distância ou qualquer coordenada move aquele pendural
(a coordenada é projetada no eixo do braço; longe do eixo, uma linha de aviso com o desvio). "+" acrescenta, "−"
tira o selecionado, "Iguais" volta a igualmente espaçados (limpa mf_pend_pos). "Escolher na vista": clicar num nó
ou num ponto da viga acrescenta um pendural na projeção do clique.

O que fica gravado continua sendo o texto mf_pend_pos em mm a partir da torre ("600; 1200") — modelos antigos e o
campo de texto continuam valendo (o campo aceita também "(x, y, z)": nucleo.mao_francesa_pos)."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QAbstractItemView, QGridLayout, QGroupBox, QHeaderView, QLabel, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from nucleo import mao_francesa as MF
from nucleo import mao_francesa_pos as MP

COLUNAS = ("Distância da\ntorre (mm)", "X (mm)", "Y (mm)", "Z (mm)")
TOL_PX = 15.0                                   # clique a até 15 px do eixo da viga vale como ponto da viga


class TabelaPendurais(QGroupBox):
    """Grupo do painel: tabela + botões + aviso. `editado(lista de mm da torre)`; `iguais()`."""
    editado = Signal(list)
    iguais = Signal()

    def __init__(self, parent=None):
        super().__init__("Pendurais — posição de cada", parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.tab = QTableWidget(0, len(COLUNAS))
        self.tab.setHorizontalHeaderLabels(list(COLUNAS))
        hh = self.tab.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch)
        hh.setMinimumSectionSize(48)
        self.tab.verticalHeader().setDefaultSectionSize(22)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tab.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tab.setToolTip("Edite a distância da torre ou uma coordenada global (mm): o pendural vai para a "
                            "projeção do ponto no eixo do braço (coordenadas da 1ª mão francesa).")
        self.tab.itemChanged.connect(self._mudou_celula)
        v.addWidget(self.tab)
        h = QGridLayout()                       # 2 × 2: lado a lado os botões alargavam o painel (texto cortado)
        self.bt_mais = QPushButton("+ Pendural")
        self.bt_menos = QPushButton("− Tirar")
        self.bt_iguais = QPushButton("Iguais")
        self.bt_iguais.setToolTip("Volta aos pendurais igualmente espaçados (limpa as posições)")
        self.bt_vista = QPushButton("Escolher na vista")
        self.bt_vista.setCheckable(True)
        self.bt_vista.setToolTip("Ligado: clicar num nó ou num ponto da viga acrescenta um pendural ali")
        for k, b in enumerate((self.bt_mais, self.bt_menos, self.bt_iguais, self.bt_vista)):
            h.addWidget(b, k // 2, k % 2)
        v.addLayout(h)
        self.lb_aviso = QLabel("")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.setStyleSheet("color: #b35c00;")
        self.lb_aviso.hide()
        v.addWidget(self.lb_aviso)
        self.bt_mais.clicked.connect(self.acrescentar)
        self.bt_menos.clicked.connect(self.tirar)
        self.bt_iguais.clicked.connect(self._iguais)
        self.R0, self.d, self.L, self.xs = np.zeros(3), np.array([1.0, 0, 0]), 0.0, []
        self.D = 48.3
        self.aviso_tab = ""                     # aviso da última edição na tabela (ou do clique)
        self._avisos_txt: list[str] = []

    def mostrar(self, R0, d, L: float, xs: list, D: float = 48.3, avisos_txt=()):
        """Preenche a tabela com os pendurais atuais (mm da torre) e os avisos do texto."""
        self.R0, self.d, self.L, self.xs, self.D = (np.asarray(R0, float), np.asarray(d, float), float(L),
                                                   [float(x) for x in xs], float(D))
        self._avisos_txt = list(avisos_txt)
        t = self.tab
        t.blockSignals(True)
        try:
            if t.rowCount() != len(self.xs):
                t.setRowCount(len(self.xs))
            for i, x in enumerate(self.xs):
                vals = [x, *MP.ponto(self.R0, self.d, x)]
                for c, val in enumerate(vals):
                    it = t.item(i, c)
                    if it is None:
                        it = QTableWidgetItem()
                        t.setItem(i, c, it)
                    it.setText(f"{val:.0f}")
        finally:
            t.blockSignals(False)
        t.setFixedHeight(t.horizontalHeader().sizeHint().height() + t.verticalHeader().defaultSectionSize() *
                         min(max(len(self.xs), 2), 8) + 2 * t.frameWidth() + 2)   # até 8 linhas sem rolar
        self._aviso()

    def _aviso(self):
        txt = "\n".join([a for a in [self.aviso_tab, *self._avisos_txt] if a])
        self.lb_aviso.setText(txt)
        self.lb_aviso.setVisible(bool(txt))

    def _mudou_celula(self, it: QTableWidgetItem):
        """Distância (coluna 0) ou coordenada (1–3) digitada → nova distância daquele pendural."""
        i, c = it.row(), it.column()
        try:
            val = float(it.text().strip().replace(",", "."))
        except ValueError:
            self.aviso_tab = f"'{it.text().strip()}' não é número (mm)."
            self.mostrar(self.R0, self.d, self.L, self.xs, self.D, self._avisos_txt)
            return
        xs = list(self.xs)
        if c == 0:
            xs[i], dv = val, 0.0
        else:
            p = MP.ponto(self.R0, self.d, xs[i])
            p[c - 1] = val
            xs[i], dv = MP.projetar(self.R0, self.d, p)
        self.aviso_tab = MP.aviso_desvio(xs[i], dv, self.D)
        self.editado.emit(xs)

    def acrescentar(self):
        """Um pendural novo no meio entre o último e a ponta (ou no meio do braço)."""
        xs = sorted(self.xs)
        ini = xs[-1] if xs else 0.0
        self.aviso_tab = ""
        self.editado.emit(self.xs + [round((ini + self.L) / 2.0)])

    def tirar(self):
        """Tira o pendural selecionado (sem seleção: o último)."""
        if not self.xs:
            return
        i = self.tab.currentRow()
        i = i if 0 <= i < len(self.xs) else len(self.xs) - 1
        self.aviso_tab = ""
        self.editado.emit(self.xs[:i] + self.xs[i + 1:])

    def _iguais(self):
        self.aviso_tab = ""
        self.iguais.emit()


def raio_tela(ren, x: float, y: float) -> tuple[np.ndarray, np.ndarray]:
    """Pixel (VTK, y para cima) → dois pontos do mundo no raio do clique (perto e longe)."""
    out = []
    for z in (0.0, 1.0):
        ren.SetDisplayPoint(float(x), float(y), z)
        ren.DisplayToWorld()
        w = ren.GetWorldPoint()
        out.append(np.array(w[:3]) / (w[3] if w[3] else 1.0))
    return out[0], out[1]


def x_no_clique(ren, x: float, y: float, R0, d, L: float, tol_px: float = TOL_PX) -> float | None:
    """Clique perto do eixo da viga (a até tol_px pixels, entre a torre e a ponta) → mm da torre; senão None."""
    if min(ren.GetSize()) <= 0:                                  # vista sem tamanho: não dá para projetar
        return None
    a, b = raio_tela(ren, x, y)
    s, _ = MP.mais_proximo_no_eixo(a, b, R0, d)
    if not 0.0 < s < L:
        return None
    ren.SetWorldPoint(*MP.ponto(R0, d, s), 1.0)
    ren.WorldToDisplay()
    px, py, _ = ren.GetDisplayPoint()
    return s if float(np.hypot(px - x, py - y)) <= tol_px else None


class MaoPenduraisMixin:
    """Liga a tabela ao painel da Mão francesa (parte de AcoesMaoMixin)."""

    def tabela_pend(self) -> TabelaPendurais:
        """A tabela (criada na 1ª vez)."""
        w = getattr(self, "_tabela_pend", None)
        if w is None:
            w = self._tabela_pend = TabelaPendurais()
            w.editado.connect(lambda xs: self._pend_texto(MP.texto(sorted(xs))))
            w.iguais.connect(lambda: self._pend_texto(""))
        return w

    def _pend_texto(self, txt: str):
        """Grava as posições no campo mf_pend_pos (a prévia acompanha) e refaz a tabela mesmo sem mudança."""
        self.pfs.definir("mf_pend_pos", txt)
        self.atualizar_tabela_pend()

    def mostrar_tabela_pend(self):
        """Painel carregado: a tabela abaixo dos parâmetros, "Escolher na vista" desligado."""
        w = self.tabela_pend()
        w.bt_vista.setChecked(False)
        w.aviso_tab = ""
        self.pfs.usar_extra(w, apos="mf_pend_pos")             # logo abaixo do campo de texto das posições

    def _geo_previa(self):
        ls = {ln["id"]: ln for ln in self.linhas}
        ids = [i for i in self._fs.get("linhas", []) if i in ls]
        t = self._feature_previa()
        return t, MF.geometria(t, ls[ids[0]] if ids else None)

    def atualizar_tabela_pend(self):
        """Linhas = pendurais da prévia (os iguais também); avisos de pontos do texto longe do eixo."""
        w = getattr(self, "_tabela_pend", None)
        if w is None:
            return
        try:
            t, g = self._geo_previa()
        except ValueError:
            return                                              # o erro já aparece no texto do painel
        D = float(t.get("diametro", 48.3))
        w.mostrar(g["R0"], g["d"], g["L"], g["pend_x"], D, MP.avisos(t.get("mf_pend_pos", ""), g["R0"], g["d"], D))

    def escolhendo_pend(self) -> bool:
        w = getattr(self, "_tabela_pend", None)
        return w is not None and not w.isHidden() and w.bt_vista.isChecked()

    def clique_pend(self, x, y) -> bool:
        """"Escolher na vista": nó (projetado no eixo) ou ponto da viga → pendural novo ali."""
        j, w = self.j, self.tabela_pend()
        try:
            t, g = self._geo_previa()
        except ValueError as ex:
            j.log(f"Mão francesa: {ex}.")
            return False
        no = j.entidade_na_tela(x, y, "nos")
        if no is not None:
            xm, dv = MP.projetar(g["R0"], g["d"], self.m.juntas[no])
        else:
            xm, dv = x_no_clique(j.vista.renderer, x, y, g["R0"], g["d"], g["L"]), 0.0
            if xm is None:
                j.log("Mão francesa: clique num nó ou num ponto da viga (entre a torre e a ponta) para pôr o pendural.")
                return False
        if not 0.0 < xm < g["L"] - 1.0:
            j.log(f"Mão francesa: o ponto cai a {xm:.0f} mm da torre — fora do braço (até {g['L']:.0f} mm).")
            return False
        w.aviso_tab = MP.aviso_desvio(xm, dv, float(t.get("diametro", 48.3)))
        self._pend_texto(MP.texto(sorted(g["pend_x"] + [xm])))
        j.log(f"Mão francesa: pendural a {xm:.0f} mm da torre" + (f" (nó {no})." if no is not None else "."))
        j.desenhar()
        return True
