"""Propriedades do gráfico de um resultado (como o PropertyManager do SOLIDWORKS Simulation ao clicar num resultado):
forma deformada (sem deformação, escala real, 2×, …, automática, definida), escala de cores (automática, de/até ou
% do limite de escoamento / flecha admissível), cores e legenda, e o texto (fonte, tamanho, cor). "Aplicar a todos"
leva a escala (modo e %), o texto e as cores para os outros resultados. Mudanças aparecem na hora; ✗ desfaz."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QColorDialog, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QPushButton, QRadioButton, QSpinBox, QToolButton, QVBoxLayout,
                               QWidget)

from nucleo.grafico import ESCALAS_DEFORMADA, FONTES, LEGENDA, MODOS_FAIXA, OpcoesGrafico

AUTO, DEFINIDA = "Automática (5 % do modelo)", "Definida pelo usuário"


class PainelGrafico(QWidget):
    mudou = Signal(object)          # OpcoesGrafico (prévia)
    ok = Signal(object)
    cancelar = Signal(object)       # OpcoesGrafico original
    resultado_mudou = Signal(str)   # trocou o resultado na caixa do painel
    legenda_padrao = Signal()       # legenda de volta à direita (depois de arrastada na vista)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.opc = OpcoesGrafico()
        self.original = self.opc
        self.vista = ""
        self.vistas: list[str] = []
        self.ref_limite = lambda vista, est: ""        # texto do limite (fy, δ adm…) — o app preenche
        self._carregando = False
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h = QHBoxLayout()
        self.lb_titulo = QLabel("<b>Propriedades do gráfico</b>")
        h.addWidget(self.lb_titulo, 1)
        self.bt_ok, self.bt_x = QToolButton(), QToolButton()
        self.bt_ok.setText("✓")
        self.bt_ok.setToolTip("OK — manter e voltar à árvore (Enter)")
        self.bt_x.setText("✗")
        self.bt_x.setToolTip("Cancelar — desfazer as mudanças (Esc)")
        self.bt_ok.setStyleSheet("color:#2e7d32; font-size:16pt; font-weight:bold")
        self.bt_x.setStyleSheet("color:#c62828; font-size:16pt; font-weight:bold")
        h.addWidget(self.bt_ok)
        h.addWidget(self.bt_x)
        v.addLayout(h)
        self.cb_vista = QComboBox()
        v.addWidget(self.cb_vista)

        # forma deformada
        g = QGroupBox("Forma deformada")
        f = QFormLayout(g)
        self.cb_def = QComboBox()
        for nome, k in ESCALAS_DEFORMADA:
            self.cb_def.addItem(nome, k)
        self.cb_def.addItem(AUTO, "auto")
        self.cb_def.addItem(DEFINIDA, "def")
        self.sp_def = QDoubleSpinBox()
        self.sp_def.setRange(0, 1e6)
        self.sp_def.setDecimals(2)
        self.sp_def.setSuffix(" ×")
        f.addRow("Escala", self.cb_def)
        f.addRow("Fator", self.sp_def)
        v.addWidget(g)

        # escala de cores
        g = QGroupBox("Escala de cores")
        gl = QVBoxLayout(g)
        self.rb = {}
        self.grupo = QButtonGroup(self)
        for k, txt in MODOS_FAIXA.items():
            r = QRadioButton(txt)
            self.rb[k] = r
            self.grupo.addButton(r)
            gl.addWidget(r)
        h = QHBoxLayout()
        self.sp_min, self.sp_max = QDoubleSpinBox(), QDoubleSpinBox()
        for s in (self.sp_min, self.sp_max):
            s.setRange(-1e12, 1e12)
            s.setDecimals(4)
        h.addWidget(QLabel("de"))
        h.addWidget(self.sp_min, 1)
        h.addWidget(QLabel("até"))
        h.addWidget(self.sp_max, 1)
        gl.addLayout(h)
        fl = QFormLayout()
        self.sp_pct = QDoubleSpinBox()
        self.sp_pct.setRange(1, 1000)
        self.sp_pct.setDecimals(1)
        self.sp_pct.setSuffix(" %")
        self.sp_pct.setToolTip("Fim da escala = esta % do limite: tensão → fy; esforço → esforço de escoamento do "
                               "perfil; deformada → flecha admissível L/n; razão → 1,0")
        fl.addRow("% do limite", self.sp_pct)
        self.sp_div, self.sp_L = QDoubleSpinBox(), QDoubleSpinBox()
        self.sp_div.setRange(1, 100000)
        self.sp_div.setDecimals(0)
        self.sp_div.setPrefix("L / ")
        self.sp_L.setRange(0, 1e7)
        self.sp_L.setDecimals(0)
        self.sp_L.setSuffix(" mm")
        self.sp_L.setSpecialValueText("barra mais longa")
        fl.addRow("Flecha admissível", self.sp_div)
        fl.addRow("Vão L", self.sp_L)
        self.lb_limite = QLabel()
        self.lb_limite.setWordWrap(True)
        self.lb_limite.setStyleSheet("color:#607d8b")
        fl.addRow(self.lb_limite)
        self.cb_cores = QComboBox()
        self.cb_cores.addItem("Contínuas", 0)
        for n in (4, 5, 6, 8, 10, 12, 16, 20):
            self.cb_cores.addItem(f"{n} faixas", n)
        self.cb_leg = QComboBox()
        self.cb_leg.addItems(list(LEGENDA))
        fl.addRow("Cores", self.cb_cores)
        fl.addRow("Legenda", self.cb_leg)
        self.bt_leg = QPushButton("Legenda na posição padrão")
        self.bt_leg.setToolTip("A legenda pode ser arrastada na vista (clique nela e arraste; a borda redimensiona). "
                               "Este botão a devolve para a direita.")
        self.bt_leg.clicked.connect(self.legenda_padrao.emit)
        fl.addRow(self.bt_leg)
        gl.addLayout(fl)
        v.addWidget(g)

        # texto
        g = QGroupBox("Texto (legenda e valores)")
        f = QFormLayout(g)
        self.cb_fonte = QComboBox()
        self.cb_fonte.addItems(list(FONTES))
        self.sp_tam = QSpinBox()
        self.sp_tam.setRange(0, 72)
        self.sp_tam.setSpecialValueText("o da Exibição")
        h = QHBoxLayout()
        self.bt_cor = QPushButton()
        self.bt_cor.setToolTip("Cor do texto")
        self.bt_cor.clicked.connect(self._escolher_cor)
        self.bt_tema = QPushButton("Tema")
        self.bt_tema.setToolTip("Cor do tema (claro/escuro)")
        self.bt_tema.clicked.connect(lambda: self._cor(""))
        h.addWidget(self.bt_cor, 1)
        h.addWidget(self.bt_tema)
        f.addRow("Fonte", self.cb_fonte)
        f.addRow("Tamanho", self.sp_tam)
        f.addRow("Cor", h)
        v.addWidget(g)

        self.bt_todos = QPushButton("Aplicar a todos os resultados")
        self.bt_todos.setToolTip("Leva a escala (automática ou % do limite), as cores, a legenda e o texto deste "
                                 "resultado para todos os outros (deslocamento, esforços, tensões, razão). "
                                 "A faixa de/até não: cada resultado tem a sua unidade.")
        self.bt_todos.clicked.connect(self.aplicar_a_todos)
        v.addWidget(self.bt_todos)
        self.lb_erro = QLabel()
        self.lb_erro.setStyleSheet("color:#c62828")
        self.lb_erro.setWordWrap(True)
        v.addWidget(self.lb_erro)
        v.addStretch(1)
        self._cor_texto = ""

        self.bt_ok.clicked.connect(lambda: self.ok.emit(self.opc))
        self.bt_x.clicked.connect(lambda: self.cancelar.emit(self.original))
        self.cb_vista.currentTextChanged.connect(self._trocou_vista)
        for w in (self.sp_min, self.sp_max, self.sp_pct, self.sp_div, self.sp_L, self.sp_def):
            w.valueChanged.connect(self._editou)
        self.sp_tam.valueChanged.connect(self._editou)
        for w in (self.cb_cores, self.cb_leg, self.cb_fonte):
            w.currentIndexChanged.connect(self._editou)
        self.cb_def.currentIndexChanged.connect(self._def_escolhida)
        self.grupo.buttonToggled.connect(lambda *_: self._editou())

    # ---- abrir / carregar ----------------------------------------------------------------------------------
    def abrir(self, opc: OpcoesGrafico, vista: str, vistas: list[str]):
        self.original = opc
        self.opc = opc
        self.vistas = list(vistas)
        self._carregando = True
        self.cb_vista.clear()
        self.cb_vista.addItems(self.vistas if vista in self.vistas else [vista, *self.vistas])
        self.cb_vista.setCurrentText(vista)
        self._carregando = False
        self._carregar(vista)

    def _carregar(self, vista: str):
        self.vista = vista
        self._carregando = True
        o, e = self.opc, self.opc.estilo(vista)
        self.lb_titulo.setText(f"<b>{vista}</b> — propriedades")
        if o.escala_auto:
            self.cb_def.setCurrentIndex(self.cb_def.findData("auto"))
        else:
            k = next((i for i in range(len(ESCALAS_DEFORMADA)) if ESCALAS_DEFORMADA[i][1] == o.escala), None)
            self.cb_def.setCurrentIndex(k if k is not None else self.cb_def.findData("def"))
        self.sp_def.setValue(o.escala)
        self.rb[e.modo].setChecked(True)
        self.sp_min.setValue(e.vmin)
        self.sp_max.setValue(e.vmax)
        self.sp_pct.setValue(e.pct)
        self.sp_div.setValue(o.flecha_div)
        self.sp_L.setValue(o.flecha_L)
        self.cb_cores.setCurrentIndex(max(self.cb_cores.findData(int(e.n_cores)), 0))
        self.cb_leg.setCurrentText(e.legenda)
        self.cb_fonte.setCurrentText(e.fonte)
        self.sp_tam.setValue(int(e.tam_fonte))
        self._cor(e.cor_texto, emitir=False)
        self._carregando = False
        self._habilitar()

    def _trocou_vista(self, vista):
        if self._carregando or not vista:
            return
        self._carregar(vista)
        self.resultado_mudou.emit(vista)

    # ---- edição --------------------------------------------------------------------------------------------
    def _modo(self) -> str:
        return next(k for k, r in self.rb.items() if r.isChecked())

    def _def_escolhida(self, _=None):
        k = self.cb_def.currentData()
        if isinstance(k, float) and not self._carregando:
            self.sp_def.blockSignals(True)
            self.sp_def.setValue(k)
            self.sp_def.blockSignals(False)
        self._editou()

    def _habilitar(self):
        m = self._modo()
        for s in (self.sp_min, self.sp_max):
            s.setEnabled(m == "definida")
        self.sp_pct.setEnabled(m == "limite")
        defo = self.vista == "Deformada"
        self.sp_div.setEnabled(m == "limite" and defo)
        self.sp_L.setEnabled(m == "limite" and defo)
        self.sp_def.setEnabled(self.cb_def.currentData() == "def")
        self.lb_limite.setText(self.ref_limite(self.vista, self.opc.estilo(self.vista)) if m == "limite" else "")

    def _cor(self, cor: str, emitir=True):
        self._cor_texto = cor
        self.bt_cor.setText(cor or "(tema)")
        self.bt_cor.setStyleSheet(f"background:{cor}; color:{'white' if cor and QColor(cor).lightness() < 128 else 'black'}"
                                  if cor else "")
        if emitir:
            self._editou()

    def _escolher_cor(self):
        c = QColorDialog.getColor(QColor(self._cor_texto or "#000000"), self, "Cor do texto")
        if c.isValid():
            self._cor(c.name())

    def estilo_tela(self):
        e = self.opc.estilo(self.vista)
        return replace(e, modo=self._modo(), vmin=self.sp_min.value(), vmax=self.sp_max.value(),
                       pct=self.sp_pct.value(), fonte=self.cb_fonte.currentText(), tam_fonte=self.sp_tam.value(),
                       cor_texto=self._cor_texto, n_cores=int(self.cb_cores.currentData()),
                       legenda=self.cb_leg.currentText())

    def _editou(self, *_):
        if self._carregando:
            return
        d = self.cb_def.currentData()
        try:
            o = replace(self.opc, escala_auto=d == "auto",
                        escala=self.sp_def.value() if d in ("def", "auto") else float(d),
                        flecha_div=self.sp_div.value(), flecha_L=self.sp_L.value())
            o = o.com_estilo(self.vista, self.estilo_tela())
            o.validar()
        except ValueError as ex:
            self.lb_erro.setText(str(ex))
            return
        self.lb_erro.setText("")
        self.opc = o
        self.mudou.emit(o)                      # redesenha antes: o texto do limite vem do desenho
        self._habilitar()

    def aplicar_a_todos(self):
        self._editou()
        self.opc = self.opc.aplicar_a_todos(self.vista, self.vistas)
        self.lb_erro.setText("")
        self.lb_titulo.setText(f"<b>{self.vista}</b> — aplicado a {len(self.vistas)} resultado(s)")
        self.mudou.emit(self.opc)
