"""Caixa "Carga segundo a norma" do painel de cargas (veio do PropertyManager antigo em 18/dez): marcada, a carga
sai de nucleo/cargas_norma (norma, item, parâmetros, explicação e memória de cálculo) em vez do valor digitado. No nó
só as cargas que são uma força fixa (não dependem do vão); na barra, todas. O nome inteiro da carga vai na
explicação, na dica e na lista aberta (o combo estreito cortava, 16/dez)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QGroupBox, QWidget

from interface.esboco.painel_ferramenta import _Rotulo
from nucleo import cargas_norma as CN


class GrupoNorma(QGroupBox):
    """Caixa marcável: norma, carga, parâmetros, explicação e memória (para a barra escolhida)."""
    mudou = Signal()

    def __init__(self, parent=None):
        super().__init__("Carga segundo a norma", parent)
        from interface.esboco.paineis import estreitar
        self.setCheckable(True)
        self.setChecked(False)
        self.setToolTip("Marque para aplicar uma carga prescrita por norma (com a explicação de qual carga é); a "
                        "direção é a do campo Direção acima")
        self.tipo, self.L, self.barra = "dist", None, None
        nf = QFormLayout(self)
        nf.setRowWrapPolicy(QFormLayout.WrapLongRows)            # rótulo longo: campo vai para a linha de baixo
        self.cb_norma, self.cb_carga = QComboBox(), QComboBox()
        for cb in (self.cb_norma, self.cb_carga):
            estreitar(cb)
        nf.addRow("Norma", self.cb_norma)
        nf.addRow("Carga", self.cb_carga)
        self.lb_expl = _Rotulo("")                              # quebra e cresce na altura (sem corte)
        self.lb_expl.setStyleSheet("color: #37474f;")
        nf.addRow(self.lb_expl)
        self.w_par = QWidget()
        self.f_par = QFormLayout(self.w_par)
        self.f_par.setContentsMargins(0, 0, 0, 0)
        self.f_par.setRowWrapPolicy(QFormLayout.WrapLongRows)
        nf.addRow(self.w_par)
        self.lb_memo = _Rotulo("")
        self.lb_memo.setStyleSheet("color: #1b5e20; font-weight: 600;")
        nf.addRow(self.lb_memo)
        self.ws: dict = {}
        self.cb_norma.currentTextChanged.connect(lambda *_: self._norma())
        self.cb_carga.currentIndexChanged.connect(lambda *_: self._carga())
        self.toggled.connect(lambda *_: (self._memo(), self.mudou.emit()))

    # ---- listas ------------------------------------------------------------------------------------------------
    def disponiveis(self) -> list:
        """Barras: todas; nós: só as que são uma força fixa (não dependem do vão)."""
        if self.tipo == "no":
            return [c for c in CN.CARGAS if CN.pontual_fixa(c) is not None]
        return list(CN.CARGAS)

    def preencher(self, tipo: str):
        """Tipo do painel ("no" ou "dist"): refaz as listas; a caixa volta desmarcada."""
        self.tipo = tipo
        self.setChecked(False)
        self.cb_norma.blockSignals(True)
        self.cb_norma.clear()
        self.cb_norma.addItems(list(dict.fromkeys(c.norma for c in self.disponiveis())))
        self.cb_norma.blockSignals(False)
        self._norma()

    def _norma(self):
        n = self.cb_norma.currentText()
        cb = self.cb_carga
        cb.blockSignals(True)
        cb.clear()
        for c in self.disponiveis():
            if c.norma == n:
                cb.addItem(f"{c.item} — {c.titulo}", c.id)
                cb.setItemData(cb.count() - 1, f"{c.item} — {c.titulo}", Qt.ToolTipRole)
        fm = cb.fontMetrics()                                    # lista aberta mostra o texto inteiro (16/dez)
        cb.view().setMinimumWidth(max([fm.horizontalAdvance(cb.itemText(k)) for k in range(cb.count())] or [0]) + 30)
        cb.blockSignals(False)
        self._carga()

    def carga(self):
        cid = self.cb_carga.currentData()
        return CN.POR_ID.get(cid) if cid else None

    def _carga(self):
        from interface.esboco.paineis import estreitar
        from interface.estudo_pm.textos import _spin
        c = self.carga()
        while self.f_par.rowCount():
            self.f_par.removeRow(0)
        self.ws = {}
        if c is None:
            self.lb_expl.setText("")
            self.lb_memo.setText("")
            return
        self.cb_carga.setToolTip(f"{c.item} — {c.titulo}")
        self.lb_expl.setText(f"<b>{c.norma}, {c.item} — {c.titulo}</b><br>{c.explicacao}")
        for par in c.parametros:
            if par.chave == "posicao" and self.tipo == "no":
                continue
            if par.opcoes:
                w = QComboBox()
                estreitar(w)
                for rot, val in par.opcoes.items():
                    w.addItem(rot, val)
                w.currentIndexChanged.connect(lambda *_: (self._memo(), self.mudou.emit()))
            else:
                w = _spin(par.unidade, 0, 1e6, 3)
                w.setValue(par.padrao)
                w.valueChanged.connect(lambda *_: (self._memo(), self.mudou.emit()))
            lb = _Rotulo(par.rotulo)                             # rótulo longo quebra a linha (não alarga o painel)
            self.f_par.addRow(lb, w)
            self.ws[par.chave] = w
        self._memo()
        self.mudou.emit()

    # ---- valores -----------------------------------------------------------------------------------------------
    def id(self) -> str:
        """Id da carga da norma, ou "" se a caixa está desmarcada (vale o valor digitado)."""
        c = self.carga()
        return c.id if self.isChecked() and c is not None else ""

    def parametros(self) -> dict:
        return {k: (w.currentData() if isinstance(w, QComboBox) else w.value()) for k, w in self.ws.items()}

    def definir_vao(self, L: float | None, barra=None):
        """Comprimento (mm) da 1ª barra escolhida, para a memória de cálculo; None = vão de exemplo 1 m."""
        self.L, self.barra = L, barra
        self._memo()

    def _memo(self):
        c = self.carga()
        if c is None:
            return
        L = self.L or 1000.0
        _, _, memo = CN.calcular(c, L, self.parametros())
        ref = (f"barra {self.barra}, L = {L / 1e3:.2f} m".replace(".", ",") if self.L else "vão de exemplo 1 m")
        self.lb_memo.setText(f"{memo}  ({ref})")
