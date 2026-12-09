"""Esboço na tela como no SOLIDWORKS (Esboço › Linha / Retângulo / Cota inteligente, plano, Normal a, canto de
confirmação ✓ ✗) e Membro estrutural (linhas do esboço → barras com o perfil escolhido).

Fluxo: Esboço (escolhe o plano; a vista fica normal a ele e mostra a grade) → Linha: clique no início e nos pontos
seguintes (encadeia; botão direito ou Esc termina a cadeia); a linha "puxa" do último ponto até o cursor com o
comprimento e a relação H/V; o clique gruda nas pontas/meios das linhas e nos nós que estão no plano, senão na grade.
Valores exatos: digite Δu/Δv ou comprimento/ângulo no painel e Enter. Cota inteligente (ou duplo clique / botão
Cota…): desenhe a linha à mão e depois dê o comprimento e o ângulo, como no SOLIDWORKS. ✓ sai do esboço mantendo as linhas; ✗ descarta o que foi feito nesta edição.
Membro estrutural: escolha o perfil, clique nas linhas (ou use as selecionadas no esboço) → ✓ cria/troca as barras.
"""
from __future__ import annotations

import copy

import numpy as np
import pyvista as pv
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QRadioButton,
                               QStyle, QToolButton, QVBoxLayout, QWidget)

from nucleo import esboco as S

COR_LINHA = "#1565c0"          # linha de esboço sem perfil (azul, como esboço sub-definido no SOLIDWORKS)
COR_MEMBRO = "#37474f"         # linha que já é membro estrutural
COR_SEL = "#ff6d00"            # selecionada
COR_PREVIA = "#00897b"
FERRAMENTAS = {"selecionar": "Selecionar", "linha": "Linha", "retangulo": "Retângulo", "cota": "Cota inteligente"}


# ---- ícones desenhados (no estilo dos ícones do SOLIDWORKS: traço simples, ponto nas extremidades) --------------
def icone(nome: str, tam: int = 32) -> QIcon:
    px = QPixmap(tam, tam)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    s = tam / 32.0
    p.scale(s, s)
    azul, cinza, laranja = QColor("#1565c0"), QColor("#455a64"), QColor("#ef6c00")

    def pen(cor, w=2.0, estilo=Qt.SolidLine):
        q = QPen(cor, w, estilo)
        q.setCapStyle(Qt.RoundCap)
        q.setJoinStyle(Qt.RoundJoin)
        p.setPen(q)

    def ponto(x, y, cor=laranja):
        p.setBrush(cor)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(x, y), 2.6, 2.6)
        p.setBrush(Qt.NoBrush)

    def plano(cor=QColor(120, 170, 230, 90)):
        p.setBrush(cor)
        pen(azul, 1.5)
        p.drawPolygon(QPolygonF([QPointF(3, 24), QPointF(11, 14), QPointF(29, 14), QPointF(21, 24)]))
        p.setBrush(Qt.NoBrush)

    if nome == "esboco":
        plano()
        pen(cinza, 2.2)
        p.drawLine(QPointF(12, 21), QPointF(26, 5))
        p.setBrush(QColor("#ffca28"))
        p.drawPolygon(QPolygonF([QPointF(24, 3), QPointF(28, 7), QPointF(26, 9), QPointF(22, 5)]))
        ponto(12, 21)
    elif nome == "linha":
        pen(azul, 2.4)
        p.drawLine(QPointF(6, 26), QPointF(26, 6))
        ponto(6, 26)
        ponto(26, 6)
    elif nome == "retangulo":
        pen(azul, 2.2)
        p.drawRect(QRectF(5, 8, 22, 16))
        for x, y in ((5, 8), (27, 8), (27, 24), (5, 24)):
            ponto(x, y)
    elif nome == "selecionar":
        p.setBrush(QColor("white"))
        pen(QColor("black"), 1.6)
        p.drawPolygon(QPolygonF([QPointF(8, 4), QPointF(8, 25), QPointF(13, 20), QPointF(17, 28), QPointF(20, 27),
                                 QPointF(16, 19), QPointF(23, 19)]))
    elif nome == "cota":
        pen(cinza, 1.4)
        p.drawLine(QPointF(5, 8), QPointF(5, 26))
        p.drawLine(QPointF(27, 8), QPointF(27, 26))
        pen(azul, 1.6)
        p.drawLine(QPointF(6, 18), QPointF(26, 18))
        p.setBrush(azul)
        p.drawPolygon(QPolygonF([QPointF(6, 18), QPointF(11, 15.5), QPointF(11, 20.5)]))
        p.drawPolygon(QPolygonF([QPointF(26, 18), QPointF(21, 15.5), QPointF(21, 20.5)]))
        p.setBrush(Qt.NoBrush)
        f = p.font()
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        pen(azul)
        p.drawText(QRectF(6, 3, 20, 12), Qt.AlignCenter, "25")
    elif nome == "apagar":
        pen(QColor("#c62828"), 3.0)
        p.drawLine(QPointF(8, 8), QPointF(24, 24))
        p.drawLine(QPointF(24, 8), QPointF(8, 24))
    elif nome == "plano":
        plano(QColor(120, 170, 230, 140))
        pen(azul, 1.2, Qt.DashLine)
        p.drawLine(QPointF(16, 2), QPointF(16, 13))
        f = p.font()
        f.setPixelSize(9)
        f.setBold(True)
        p.setFont(f)
        pen(cinza)
        p.drawText(QRectF(18, 1, 14, 11), Qt.AlignLeft, "+")
    elif nome == "normal":
        plano()
        pen(laranja, 2.2)
        p.drawLine(QPointF(16, 19), QPointF(16, 3))
        p.setBrush(laranja)
        p.drawPolygon(QPolygonF([QPointF(16, 2), QPointF(12.5, 8), QPointF(19.5, 8)]))
        p.setBrush(Qt.NoBrush)
    elif nome == "membro":
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        path = QPainterPath()
        path.addPolygon(QPolygonF([QPointF(5, 5), QPointF(27, 5), QPointF(27, 10), QPointF(18.5, 10),
                                   QPointF(18.5, 22), QPointF(27, 22), QPointF(27, 27), QPointF(5, 27),
                                   QPointF(5, 22), QPointF(13.5, 22), QPointF(13.5, 10), QPointF(5, 10)]))
        p.drawPath(path)
    elif nome == "ok":
        pen(QColor("#2e7d32"), 4.0)
        p.drawPolyline(QPolygonF([QPointF(6, 17), QPointF(13, 24), QPointF(26, 8)]))
    elif nome == "cancelar":
        pen(QColor("#c62828"), 4.0)
        p.drawLine(QPointF(8, 8), QPointF(24, 24))
        p.drawLine(QPointF(24, 8), QPointF(8, 24))
    elif nome == "painel_direito":
        pen(cinza, 1.6)
        p.drawRect(QRectF(4, 6, 24, 20))
        p.setBrush(QColor("#90caf9"))
        p.drawRect(QRectF(19, 6, 9, 20))
    p.end()
    return QIcon(px)


# ---- diálogos e painéis -------------------------------------------------------------------------------------------
class DialogoPlano(QDialog):
    """Plano novo: paralelo a XY/XZ/YZ numa cota, deslocado do plano atual, ou por 3 nós."""

    def __init__(self, pai, atual: S.Plano):
        super().__init__(pai)
        self.setWindowTitle("Plano")
        self.atual = atual
        v = QVBoxLayout(self)
        self.rb = [QRadioButton(t) for t in ("Paralelo a um plano base", f"Deslocado do plano atual ({atual.nome})",
                                            "Por 3 nós do modelo")]
        self.cb_base = QComboBox()
        self.cb_base.addItems(["XY (planta)", "XZ (elevação)", "YZ (elevação lateral)"])
        self.sp_cota = self._spin()
        self.sp_desl = self._spin()
        self.e_nos = QLineEdit()
        self.e_nos.setPlaceholderText("ex.: 1, 5, 9")
        self.e_nome = QLineEdit()
        self.e_nome.setPlaceholderText("opcional")
        f = QFormLayout()
        f.addRow(self.rb[0])
        f.addRow("   Base", self.cb_base)
        f.addRow("   Cota (Z, Y ou X)", self.sp_cota)
        f.addRow(self.rb[1])
        f.addRow("   Distância", self.sp_desl)
        f.addRow(self.rb[2])
        f.addRow("   Nós", self.e_nos)
        f.addRow("Nome", self.e_nome)
        v.addLayout(f)
        self.rb[0].setChecked(True)
        from interface.pt import botoes
        bb = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    @staticmethod
    def _spin():
        s = QDoubleSpinBox()
        s.setRange(-1e7, 1e7)
        s.setDecimals(1)
        s.setSuffix(" mm")
        return s

    def plano(self, m) -> S.Plano:
        nome = self.e_nome.text().strip() or None
        if self.rb[0].isChecked():
            p = S.plano_base(["XY", "XZ", "YZ"][self.cb_base.currentIndex()], self.sp_cota.value())
            if nome:
                p.nome = nome
            return p
        if self.rb[1].isChecked():
            return S.plano_deslocado(self.atual, self.sp_desl.value(), nome)
        try:
            ids = [int(x) for x in self.e_nos.text().replace(";", ",").split(",") if x.strip()]
        except ValueError:
            raise ValueError("Nós: escreva 3 números separados por vírgula.") from None
        if len(ids) != 3 or any(i not in m.juntas for i in ids):
            raise ValueError("Escolha 3 nós que existem no modelo.")
        return S.plano_3_pontos(*(m.juntas[i] for i in ids), nome=nome or f"Plano pelos nós {ids[0]}-{ids[1]}-{ids[2]}")


class DialogoCota(QDialog):
    """Cota inteligente de uma linha: comprimento e ângulo (a partir do eixo u do plano ou em relação a outra linha).
    Desenha-se a linha à mão e depois se dá a medida, como no SOLIDWORKS."""

    def __init__(self, pai, m, plano: S.Plano, k: int, outras: list[int]):
        super().__init__(pai)
        self.m, self.plano, self.k = m, plano, k
        self.setWindowTitle(f"Cota inteligente — L{k + 1}")
        ln = S.esboco_do_modelo(m)["linhas"][k]
        fixa = S.ponta_fixa(m, k)
        livre = "b" if fixa == "a" else "a"
        self._abs = S.angulo_linha(plano, ln[fixa], ln[livre])
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.sp_L = _spin(1.0, 1e7, " mm", 1, float(np.linalg.norm(ln["b"] - ln["a"])))
        self.ck_ang = QCheckBox("Ângulo")
        self.sp_ang = _spin(-360, 360, "°", 2, self._abs)
        self.cb_ref = QComboBox()
        self.cb_ref.addItem("eixo u do plano (horizontal do esboço)", None)
        for i in outras:
            self.cb_ref.addItem(f"linha L{i + 1}", i)
        f.addRow("Comprimento", self.sp_L)
        f.addRow(self.ck_ang, self.sp_ang)
        f.addRow("   medido a partir de", self.cb_ref)
        v.addLayout(f)
        dica = QLabel(f"A ponta ligada a outras linhas fica parada ({'início' if fixa == 'a' else 'fim'} da linha); "
                      "a outra anda e leva junto as linhas presas nela.")
        dica.setWordWrap(True)
        dica.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        v.addWidget(dica)
        self.sp_ang.valueChanged.connect(lambda _: self.ck_ang.setChecked(True))
        self.cb_ref.currentIndexChanged.connect(self._ref_mudou)
        from interface.pt import botoes
        bb = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.sp_L.setFocus()
        self.sp_L.selectAll()

    def _ref_mudou(self, _):
        r = self.cb_ref.currentData()
        self.sp_ang.blockSignals(True)
        self.sp_ang.setValue(self._abs if r is None else S.angulo_entre(self.m, self.plano, self.k, r))
        self.sp_ang.blockSignals(False)

    def valores(self) -> dict:
        return {"comprimento": self.sp_L.value(), "angulo": self.sp_ang.value() if self.ck_ang.isChecked() else None,
                "ref": self.cb_ref.currentData() if self.ck_ang.isChecked() else None}


def _cabecalho(titulo: str, ok, cancelar) -> tuple[QHBoxLayout, QLabel]:
    h = QHBoxLayout()
    lb = QLabel(titulo)
    lb.setStyleSheet("font-size: 12pt; font-weight: 600;")
    h.addWidget(lb, 1)
    for nome, sinal, dica in (("ok", ok, "OK (Enter)"), ("cancelar", cancelar, "Cancelar (Esc)")):
        b = QToolButton()
        b.setIcon(icone(nome, 24))
        b.setToolTip(dica)
        b.clicked.connect(lambda *_, s=sinal: s.emit())
        h.addWidget(b)
    return h, lb


def _spin(minimo=-1e7, maximo=1e7, sufixo=" mm", dec=1, valor=0.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(dec)
    s.setSuffix(sufixo)
    s.setValue(valor)
    s.setKeyboardTracking(False)
    s.setButtonSymbols(QDoubleSpinBox.NoButtons)            # campo enxuto (como o PropertyManager do SOLIDWORKS)
    s.setMinimumWidth(50)
    from PySide6.QtWidgets import QSizePolicy
    s.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # a largura vem do painel, não do maior valor possível
    return s


def _grupo(titulo, layout_cls=QGridLayout):
    g = QGroupBox(titulo)
    lay = layout_cls(g)
    lay.setContentsMargins(6, 4, 6, 4)
    lay.setSpacing(4)
    return g, lay


def rolagem(w: QWidget) -> QWidget:
    """Painel com rolagem: nunca empurra a altura mínima da janela nem invade o painel de baixo."""
    from PySide6.QtWidgets import QFrame, QScrollArea
    sa = QScrollArea()
    sa.setWidget(w)
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return sa


class PainelEsboco(QWidget):
    """PropertyManager do esboço (à esquerda, como no SOLIDWORKS) — compacto."""
    ok = Signal()
    cancelar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(4)
        h, self.lb_titulo = _cabecalho("Esboço", self.ok, self.cancelar)
        v.addLayout(h)
        self.lb_ajuda = QLabel()
        self.lb_ajuda.setWordWrap(True)
        self.lb_ajuda.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        v.addWidget(self.lb_ajuda)

        g, gl = _grupo("Plano e ferramenta")
        self.cb_plano = QComboBox()
        self.cb_plano.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cb_plano.setMinimumContentsLength(8)
        self.bt_novo_plano = QToolButton()
        self.bt_novo_plano.setIcon(icone("plano", 22))
        self.bt_novo_plano.setToolTip("Novo plano… (paralelo a XY/XZ/YZ numa cota, deslocado, por 3 nós)")
        self.bt_normal = QToolButton()
        self.bt_normal.setIcon(icone("normal", 22))
        self.bt_normal.setToolTip("Normal a (vista de frente para o plano)")
        gl.addWidget(self.cb_plano, 0, 0)
        gl.addWidget(self.bt_novo_plano, 0, 1)
        gl.addWidget(self.bt_normal, 0, 2)
        gl.setColumnStretch(0, 1)
        hf = QHBoxLayout()
        hf.setSpacing(2)
        self.grupo_ferr = QButtonGroup(self)
        self.bt_ferr = {}
        for k, (chave, nome) in enumerate(FERRAMENTAS.items()):
            b = QToolButton()
            b.setIcon(icone(chave, 26))
            b.setToolTip(nome)
            b.setCheckable(True)
            b.setAutoRaise(True)
            self.grupo_ferr.addButton(b, k)
            self.bt_ferr[chave] = b
            hf.addWidget(b)
        hf.addStretch(1)
        gl.addLayout(hf, 1, 0, 1, 3)
        v.addWidget(g)

        g, gl = _grupo("Valores exatos")
        self.sp_u0, self.sp_v0 = _spin(), _spin()
        self.bt_inicio = QToolButton()
        self.bt_inicio.setText("▶")
        self.bt_inicio.setToolTip("Começar a linha neste ponto (u, v)")
        gl.addWidget(QLabel("Início u, v"), 0, 0)
        gl.addWidget(self.sp_u0, 0, 1)
        gl.addWidget(self.sp_v0, 0, 2)
        gl.addWidget(self.bt_inicio, 0, 3)
        self.rb_delta = QRadioButton("Δu, Δv")
        self.rb_polar = QRadioButton("L, ângulo")
        self.rb_delta.setChecked(True)
        gl.addWidget(self.rb_delta, 1, 1)
        gl.addWidget(self.rb_polar, 1, 2)
        self.sp_du, self.sp_dv = _spin(), _spin()
        self.sp_comp = _spin(0, 1e7)
        self.sp_ang = _spin(-360, 360, "°", 2)
        self.lb_par = QLabel("Δu, Δv")
        gl.addWidget(self.lb_par, 2, 0)
        for c, w in ((1, self.sp_du), (2, self.sp_dv), (1, self.sp_comp), (2, self.sp_ang)):
            gl.addWidget(w, 2, c)
        self.bt_inserir = QToolButton()
        self.bt_inserir.setText("↵")
        self.bt_inserir.setToolTip("Inserir o ponto (Enter)")
        gl.addWidget(self.bt_inserir, 2, 3)
        gl.setColumnStretch(1, 1)
        gl.setColumnStretch(2, 1)
        self.rb_delta.toggled.connect(lambda _: self._modo_param())
        self._modo_param()
        v.addWidget(g)

        g, gl = _grupo("Encaixes")
        self.sp_grade = _spin(1, 1e5, " mm", 0, 100)
        self.ck_grade = QCheckBox("Grade")
        self.ck_grade.setChecked(True)
        self.ck_pontos = QCheckBox("Pontas, meios, nós")
        self.ck_pontos.setToolTip("Encaixar em pontas, meios, interseções, nós e sobre as linhas")
        self.ck_pontos.setChecked(True)
        self.ck_hv = QCheckBox("H/V automática")
        self.ck_hv.setChecked(True)
        gl.addWidget(self.ck_grade, 0, 0)
        gl.addWidget(self.sp_grade, 0, 1)
        gl.addWidget(self.ck_pontos, 1, 0, 1, 2)
        gl.addWidget(self.ck_hv, 2, 0, 1, 2)
        v.addWidget(g)

        g, gv = _grupo("Linhas do esboço", QVBoxLayout)
        self.lista = QListWidget()
        self.lista.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.lista.setMinimumHeight(70)
        gv.addWidget(self.lista, 1)
        hb = QHBoxLayout()
        self.bt_apagar = QPushButton(icone("apagar", 16), "Apagar")
        self.bt_apagar.setToolTip("Apagar as linhas selecionadas (Del)")
        self.bt_membro = QPushButton(icone("membro", 16), "Membro…")
        self.bt_membro.setToolTip("Membro estrutural: dar perfil às linhas selecionadas")
        self.bt_cota = QPushButton(icone("cota", 16), "Cota…")
        self.bt_cota.setToolTip("Cota inteligente da linha selecionada: comprimento e ângulo (ou duplo clique na linha)")
        hb.addWidget(self.bt_apagar)
        hb.addWidget(self.bt_cota)
        hb.addWidget(self.bt_membro, 1)
        gv.addLayout(hb)
        v.addWidget(g, 1)
        for s in (self.sp_du, self.sp_dv, self.sp_comp, self.sp_ang):
            s.lineEdit().returnPressed.connect(self.bt_inserir.click)

    def _modo_param(self):
        delta = self.rb_delta.isChecked()
        for w in (self.sp_du, self.sp_dv):
            w.setVisible(delta)
        for w in (self.sp_comp, self.sp_ang):
            w.setVisible(not delta)
        self.lb_par.setText("Δu, Δv" if delta else "L, ângulo")


class PainelMembro(QWidget):
    """PropertyManager do Membro estrutural: perfil + linhas do esboço."""
    ok = Signal()
    cancelar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h, self.lb_titulo = _cabecalho("Membro estrutural", self.ok, self.cancelar)
        v.addLayout(h)
        lb = QLabel("Escolha o perfil e clique nas linhas do esboço na vista (clique de novo tira). Linha que já é "
                    "membro troca de perfil. ✓ cria as barras ligadas nas pontas e nos cruzamentos.")
        lb.setWordWrap(True)
        lb.setStyleSheet("color: #555;")
        v.addWidget(lb)
        g = QGroupBox("Seleção (como no SOLIDWORKS: norma › tipo › tamanho)")
        f = QFormLayout(g)
        self.cb_norma, self.cb_tipo, self.cb_perfil = QComboBox(), QComboBox(), QComboBox()
        for cb in (self.cb_norma, self.cb_tipo, self.cb_perfil):
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(8)
            cb.setMaxVisibleItems(25)
        self.cb_perfil.setEditable(True)                       # dá para digitar o nome direto (ex. W250X32.7)
        f.addRow("Norma", self.cb_norma)
        f.addRow("Tipo", self.cb_tipo)
        f.addRow("Tamanho", self.cb_perfil)
        self.lb_perfil = QLabel()
        self.lb_perfil.setWordWrap(True)
        self.lb_perfil.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        f.addRow(self.lb_perfil)
        v.addWidget(g)
        self.grupos: dict = {}
        self.cb_norma.currentTextChanged.connect(self._norma_mudou)
        self.cb_tipo.currentTextChanged.connect(self._tipo_mudou)
        self.cb_perfil.currentTextChanged.connect(self._perfil_mudou)
        g = QGroupBox("Linhas (grupo)")
        gv = QVBoxLayout(g)
        self.lista = QListWidget()
        gv.addWidget(self.lista, 1)
        hb = QHBoxLayout()
        self.bt_todas = QPushButton("Todas sem perfil")
        self.bt_limpar = QPushButton("Limpar")
        hb.addWidget(self.bt_todas)
        hb.addWidget(self.bt_limpar)
        gv.addLayout(hb)
        v.addWidget(g, 1)


    # ---- perfil em grupos --------------------------------------------------------------------------------------
    def carregar_perfis(self, m, atual: str = ""):
        self.grupos = grupos_perfis(m)
        self._sec_modelo = dict(m.secoes)
        self.cb_norma.blockSignals(True)
        self.cb_norma.clear()
        self.cb_norma.addItems(list(self.grupos))
        self.cb_norma.blockSignals(False)
        self.definir_perfil(atual or next(iter(m.secoes), ""))

    def definir_perfil(self, nome: str):
        """Posiciona norma/tipo/tamanho no perfil dado (prefere o grupo do catálogo ao "No modelo")."""
        alvo = None
        for norma, tipos in self.grupos.items():
            for tipo, nomes in tipos.items():
                if nome in nomes and (alvo is None or alvo[0] == NO_MODELO):
                    alvo = (norma, tipo)
        if alvo is None:
            alvo = (self.cb_norma.itemText(0), None)
        self.cb_norma.setCurrentText(alvo[0])
        self._norma_mudou(alvo[0])
        if alvo[1]:
            self.cb_tipo.setCurrentText(alvo[1])
            self._tipo_mudou(alvo[1])
        self.cb_perfil.setCurrentText(nome)

    def _norma_mudou(self, norma):
        self.cb_tipo.blockSignals(True)
        self.cb_tipo.clear()
        self.cb_tipo.addItems(list(self.grupos.get(norma, {})))
        self.cb_tipo.blockSignals(False)
        self._tipo_mudou(self.cb_tipo.currentText())

    def _tipo_mudou(self, tipo):
        nomes = self.grupos.get(self.cb_norma.currentText(), {}).get(tipo, [])
        atual = self.cb_perfil.currentText()
        self.cb_perfil.blockSignals(True)
        self.cb_perfil.clear()
        self.cb_perfil.addItems(nomes)
        if atual in nomes:
            self.cb_perfil.setCurrentText(atual)
        self.cb_perfil.blockSignals(False)
        self._perfil_mudou(self.cb_perfil.currentText())

    def _perfil_mudou(self, nome):
        from nucleo.modelador import catalogo
        c = catalogo().get(nome)
        if c:
            self.lb_perfil.setText(f"{c.get('familia', '')}: d = {c['d']:.0f} mm, bf = {c.get('bf', 0):.0f} mm, "
                                   f"A = {c['A'] / 100:.1f} cm², massa ≈ {c['A'] * 7.85e-3:.1f} kg/m")
        elif nome in getattr(self, "_sec_modelo", {}):
            self.lb_perfil.setText("Seção definida no modelo (aba Seções).")
        else:
            self.lb_perfil.setText("")


NO_MODELO = "No modelo"


def grupos_perfis(m=None) -> dict:
    """{norma: {tipo: [perfis]}} — norma e tipo saem da família do catálogo ("W (AISC)" → AISC › W); os perfis em
    ordem de massa. Primeiro grupo: as seções que já estão no modelo."""
    import re

    from nucleo.modelador import catalogo
    g: dict = {}
    if m is not None and m.secoes:
        tipos: dict = {}
        for nome in m.secoes:
            t = re.match(r"[A-Za-z]+", nome)
            tipos.setdefault(t.group(0) if t else "Outros", []).append(nome)
        g[NO_MODELO] = dict(sorted(tipos.items()))
    por = {}
    for nome, c in catalogo().items():
        fam = c.get("familia", "Outros (catálogo)")
        mm = re.match(r"(.+?)\s*\((.+)\)", fam)
        tipo, norma = (mm.group(1), mm.group(2)) if mm else (fam, "Catálogo")
        por.setdefault(norma, {}).setdefault(tipo, []).append(((c.get("d", 0), c.get("A", 0)), nome))
    ordem = ["AISC", "Gerdau", "ArcelorMittal", "DIN 1025"]
    for norma in sorted(por, key=lambda n: (ordem.index(n) if n in ordem else 99, n)):
        g[norma] = {t: [n for _, n in sorted(v)] for t, v in sorted(por[norma].items())}
    return g


# ---- controle -------------------------------------------------------------------------------------------------------
def _txt_ponto(p):
    return "(" + ", ".join(f"{x:.0f}" for x in p) + ")"


class ControleEsboco(QObject):
    """Estado do esboço/membro estrutural ligado à janela principal (j)."""

    def __init__(self, j):
        super().__init__(j)
        self.j = j
        self.ativo = False            # editando um esboço
        self.membro = False           # PropertyManager do Membro estrutural aberto
        self.ferramenta = "linha"
        self.plano: S.Plano | None = None
        self.ini = None               # último ponto (uv) da cadeia de linhas / 1º canto do retângulo
        self.arrasto = None           # ponto sendo arrastado (ferramenta Selecionar)
        self.historico: list = []     # Ctrl+Z: estados do modelo antes de cada operação do esboço/membro
        self.refazer: list = []       # Ctrl+Y
        self.sel: list[int] = []      # linhas selecionadas (índices em m.esboco["linhas"])
        self._copia = None
        self._docs_direita = []
        self.cursor = None            # (uv, relação, encaixe) do último movimento do mouse
        self.modo3d = False           # Esboço 3D (SOLIDWORKS 3D Sketch): Tab troca o plano que o cursor segue
        self.base3d = "XY"            # XY / XZ / YZ / livre
        self.ini3d = None             # último ponto (3D) da cadeia no esboço 3D
        self._snap3d = None           # ponto 3D existente onde o cursor grudou (pode estar fora do plano ativo)
        self.pe = PainelEsboco()
        self.pmb = PainelMembro()
        self.area_pe, self.area_pmb = rolagem(self.pe), rolagem(self.pmb)
        self.pe.ok.connect(lambda: self.sair(True))
        self.pe.cancelar.connect(lambda: self.sair(False))
        self.pmb.ok.connect(self.aplicar_membro)
        self.pmb.cancelar.connect(self.fechar_membro)
        self.pe.cb_plano.currentIndexChanged.connect(self._plano_escolhido)
        self.pe.bt_novo_plano.clicked.connect(lambda *_: self.novo_plano())
        self.pe.bt_normal.clicked.connect(lambda *_: self.normal_a())
        for chave, b in self.pe.bt_ferr.items():
            b.clicked.connect(lambda *_, c=chave: self.usar(c))
        self.pe.bt_inicio.clicked.connect(lambda *_: self.comecar_em((self.pe.sp_u0.value(), self.pe.sp_v0.value())))
        self.pe.bt_inserir.clicked.connect(lambda *_: self.inserir_digitado())
        self.pe.bt_apagar.clicked.connect(lambda *_: self.apagar_selecionadas())
        self.pe.bt_membro.clicked.connect(lambda *_: self.abrir_membro())
        self.pe.bt_cota.clicked.connect(lambda *_: self.dialogo_cota(self.sel[0]) if self.sel else
                                        QMessageBox.information(self.j, "Cota inteligente",
                                                                "Selecione uma linha (clique nela ou na lista)."))
        self.pe.lista.itemSelectionChanged.connect(self._lista_mudou)
        self.pe.sp_grade.valueChanged.connect(lambda _: self.j.desenhar() if self.ativo else None)
        self.pmb.bt_todas.clicked.connect(lambda *_: self._membro_sel([k for k, ln in enumerate(self.linhas)
                                                                        if not ln["perfil"]]))
        self.pmb.bt_limpar.clicked.connect(lambda *_: self._membro_sel([]))

    # ---- desfazer / refazer -------------------------------------------------------------------------------------
    def marco(self):
        """Guarda o estado do modelo antes de uma operação (Ctrl+Z volta para ele)."""
        self.historico.append(copy.deepcopy(vars(self.m)))
        del self.historico[:-40]
        self.refazer.clear()

    def _trocar_estado(self, de: list, para: list, nome: str):
        if not de or not self.j.proj:
            return False
        para.append(copy.deepcopy(vars(self.m)))
        vars(self.m).update(de.pop())
        self.sel, self.ini, self.arrasto, self.cursor = [], None, None, None
        if self.ativo:
            self._recarregar_planos(self.plano.nome if self.plano else None)
            self._lista()
        if self.membro:
            self._membro_sel([])
        self.j.editor.recarregar()
        self.j._modelo_mudou()
        self.j.desenhar()
        self.j.log(f"{nome} ({len(self.historico)} para desfazer, {len(self.refazer)} para refazer)")
        return True

    def desfazer(self):
        return self._trocar_estado(self.historico, self.refazer, "Desfeito")

    def refazer_(self):
        return self._trocar_estado(self.refazer, self.historico, "Refeito")

    # ---- acesso ao modelo --------------------------------------------------------------------------------------
    @property
    def m(self):
        return self.j.proj.sap

    @property
    def linhas(self) -> list[dict]:
        return S.esboco_do_modelo(self.m)["linhas"]

    def _planos(self) -> list[S.Plano]:
        return S.planos_do_modelo(self.m)

    def _recarregar_planos(self, nome: str | None = None):
        cb = self.pe.cb_plano
        cb.blockSignals(True)
        cb.clear()
        ps = self._planos()
        for p in ps:
            cb.addItem(p.nome)
        cb.addItem(S.ESBOCO_3D)
        cb.setItemData(len(ps), "Esboço 3D: desenha no espaço; Tab troca o plano seguido (XY → XZ → YZ → livre)",
                       Qt.ToolTipRole)
        if nome == S.ESBOCO_3D:
            cb.setCurrentIndex(len(ps))
            cb.blockSignals(False)
            self._ativar_3d(True)
            return
        k = next((i for i, p in enumerate(ps) if p.nome == nome), 0)
        cb.setCurrentIndex(k)
        cb.blockSignals(False)
        self.modo3d = False
        self.plano = ps[k]

    # ---- entrar / sair -------------------------------------------------------------------------------------------
    def entrar(self, plano: str | None = None, ferramenta: str = "linha"):
        """Editar esboço no plano dado (nome; padrão: o último usado ou XY)."""
        j = self.j
        if not j.proj:
            j.novo()
        if self.membro:
            self.fechar_membro()
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        if j.desenhando:
            j.alternar_desenho(False)
        n = S.linhas_das_barras(self.m)                       # barras do modelo viram linhas selecionáveis
        if n:
            j.log(f"Esboço: {n} barra(s) do modelo entraram como linhas (com o perfil de cada uma).")
        if plano is None and self.plano is None:            # 1ª vez: abre no plano com mais linhas do modelo
            sug = S.plano_sugerido(self.m)
            plano = sug.nome if sug is not None else None
        self._copia = copy.deepcopy(S.esboco_do_modelo(self.m))
        self._copia_modelo = copy.deepcopy({k: v for k, v in vars(self.m).items() if k != "esboco"})
        self._barras_mudaram = False
        self.ativo = True
        self._recarregar_planos(plano or (self.plano.nome if self.plano else None))
        self.sel, self.ini = [], None
        j.pilha.setCurrentWidget(self.area_pe)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        self._docs_direita = j.esconder_direita(True)            # SOLIDWORKS: o esboço ocupa a tela
        j.modo_tela_cheia_esboco(True)
        j.canto.mostrar("esboco")
        self.usar(ferramenta, redesenhar=False)
        self._lista()
        self.normal_a()

    def sair(self, manter: bool = True):
        if not self.ativo:
            return
        if not manter and self._copia is not None:
            mudou = len(self._copia["linhas"]) != len(self.linhas) or len(self._copia["planos"]) != \
                len(S.esboco_do_modelo(self.m)["planos"])
            self.m.esboco = self._copia
            if self._barras_mudaram:                          # ✗ também desfaz as barras apagadas no esboço
                vars(self.m).update(self._copia_modelo)
                self.j.editor.recarregar()
                self.j._modelo_mudou()
            if mudou or self._barras_mudaram:
                self.j.log("Esboço: alterações descartadas.")
        elif self._copia is not None and (len(self._copia["linhas"]) != len(self.linhas)):
            self.j.modificado = True
            self.j._titulo()
        self.ativo, self.ini, self.sel, self.cursor = False, None, [], None
        self._copia = None
        self.j.pilha.setCurrentIndex(0)
        self.j.canto.mostrar(None)
        self.j.esconder_direita(False, self._docs_direita)
        self.j.modo_tela_cheia_esboco(False)
        self.j._camera, self.j._sem_camera = "iso", True       # volta para a vista 3D enquadrada
        n = len(self.linhas)
        sem = sum(not ln["perfil"] for ln in self.linhas)
        if manter:
            self.j.log(f"Esboço fechado: {n} linha(s), {sem} sem perfil (use Membro estrutural para virar barra).")
        self.j.desenhar()

    def usar(self, ferramenta: str, redesenhar: bool = True, manter_cadeia: bool = False):
        self.ferramenta = ferramenta
        if not manter_cadeia:
            self.ini = self.ini3d = None
            if self.modo3d:
                self._ancorar(None)
        self.cursor = None
        self.pe.bt_ferr[ferramenta].setChecked(True)
        ajuda = {
            "linha": "Linha: clique no início e nos pontos seguintes (a linha continua do último ponto). Botão "
                     "direito ou Esc termina a cadeia. Desenhe à mão e depois dê a medida com a Cota inteligente "
                     "(ou digite Δu/Δv ou L/ângulo e Enter).",
            "retangulo": "Retângulo: clique em dois cantos opostos (ou digite Δu/Δv a partir do início e Enter).",
            "selecionar": "Selecionar: clique nas linhas (clique de novo tira); duplo clique dá a cota. Del apaga; "
                          "Membro estrutural dá perfil às selecionadas.",
            "cota": "Cota inteligente: clique numa linha e dê o comprimento e o ângulo (a partir do eixo u ou de "
                    "outra linha). A ponta ligada a outras linhas fica parada; a outra anda e leva as linhas presas nela.",
        }[ferramenta]
        nome = (f"Esboço 3D, {self._txt_base()}" if self.modo3d else (self.plano.nome if self.plano else "–"))
        self.pe.lb_ajuda.setText(f"Plano: {nome}. {ajuda}")
        if redesenhar:
            self.j.desenhar()

    def _plano_escolhido(self, k):
        ps = self._planos()
        if k == len(ps):
            self._ativar_3d(True)
            self.usar(self.ferramenta, redesenhar=False)
            self.normal_a()
            return
        if 0 <= k < len(ps):
            self.modo3d = False
            self.plano = ps[k]
            self.ini = None
            self.usar(self.ferramenta, redesenhar=False)
            self.normal_a()

    # ---- esboço 3D ----------------------------------------------------------------------------------------------
    def _ativar_3d(self, sim: bool = True):
        self.modo3d = sim
        self.ini = self.ini3d = self._snap3d = None
        if sim:
            self.plano = S.plano_3d(self.base3d)

    def _ancorar(self, q3=None):
        """Plano base do esboço 3D passando pelo ponto (o último da cadeia); a cadeia continua dele."""
        if q3 is None:
            q3 = self.ini3d
        self.plano = S.plano_3d(self.base3d, q3)
        self.ini = None if self.ini3d is None else self.plano.para_2d(self.ini3d)

    def tab_3d(self):
        """Tab no esboço 3D: XY → XZ → YZ → livre (só pontos existentes) → XY…"""
        if not (self.ativo and self.modo3d):
            return False
        self.base3d = S.proxima_base_3d(self.base3d)
        self._ancorar()
        self.usar(self.ferramenta, redesenhar=False, manter_cadeia=True)
        self.j.log(f"Esboço 3D: {self._txt_base()}")
        self.j.desenhar()
        return True

    def _txt_base(self) -> str:
        if self.base3d == "livre":
            return "plano LIVRE — o ponto só gruda em pontas, meios e nós existentes (Tab: volta a XY)"
        return f"seguindo o plano {self.base3d} pelo último ponto (Tab troca: XY → XZ → YZ → livre)"

    def novo_plano(self, plano: S.Plano | None = None):
        if plano is None:
            d = DialogoPlano(self.j, self.plano)
            if not d.exec():
                return None
            try:
                plano = d.plano(self.m)
            except ValueError as e:
                QMessageBox.warning(self.j, "Plano", str(e))
                return None
        self.marco()
        nomes = {p.nome for p in self._planos()}
        base, k = plano.nome, 2
        while plano.nome in nomes:
            plano.nome = f"{base} ({k})"
            k += 1
        S.esboco_do_modelo(self.m)["planos"].append(plano)
        self._recarregar_planos(plano.nome)
        self.usar(self.ferramenta, redesenhar=False)
        self.j.log(f"Plano criado: {plano.nome} — origem {_txt_ponto(plano.origem)}, normal {_txt_ponto(plano.normal)}")
        self.normal_a()
        return plano

    def normal_a(self):
        """Câmera olhando de frente para o plano (eixo u para a direita, v para cima)."""
        if self.plano is None:
            return
        if self.modo3d:                                  # esboço 3D: vista isométrica, como o SOLIDWORKS
            self.j._camera, self.j._sem_camera = "iso", True
            self.j.desenhar()
            return
        self.j._sem_camera = False
        self.j._camera = "esboco"
        self.j.desenhar()
        self.camera_normal(self.j.vista)
        self.j.vista.render()

    def camera_normal(self, pl):
        p = self.plano
        u0, u1, v0, v1 = self._extensao()
        c = p.para_3d(((u0 + u1) / 2, (v0 + v1) / 2))
        tam = max(u1 - u0, v1 - v0)
        pl.camera.focal_point = tuple(c)
        pl.camera.position = tuple(c + p.normal * 4 * tam)
        pl.camera.up = tuple(p.v)
        pl.enable_parallel_projection()
        pl.camera.parallel_scale = 0.6 * max(u1 - u0, (v1 - v0) * 1.2)
        pl.reset_camera_clipping_range()

    def _extensao(self):
        """Retângulo (u0, u1, v0, v1) do plano que cobre o modelo e o esboço, com folga."""
        p = self.plano
        P = [p.para_2d(q) for q in list(self.m.juntas.values()) + S.pontos_do_esboco(self.m)]
        if not P:
            return -3000.0, 3000.0, -3000.0, 3000.0
        P = np.array(P)
        lo, hi = P.min(axis=0), P.max(axis=0)
        folga = max(0.15 * float((hi - lo).max()), 1000.0)
        return lo[0] - folga, hi[0] + folga, lo[1] - folga, hi[1] + folga

    # ---- da tela para o plano ------------------------------------------------------------------------------------
    def _tela(self, P):
        ren = self.j.vista.renderer
        out = []
        for q in P:
            ren.SetWorldPoint(*q, 1.0)
            ren.WorldToDisplay()
            out.append(ren.GetDisplayPoint()[:2])
        return np.array(out, float).reshape(-1, 2)

    def _raio(self, x, y):
        ren = self.j.vista.renderer
        r = []
        for z in (0.0, 1.0):
            ren.SetDisplayPoint(x, y, z)
            ren.DisplayToWorld()
            w = ren.GetWorldPoint()
            r.append(np.array(w[:3]) / w[3])
        return r

    def ponto(self, x, y, tol_px: float = 12.0, ignorar=None):
        """Clique/cursor (pixels) → (uv, relação "H"/"V"/"", encaixe "ponta"/"meio"/"nó"/"grade"/"")."""
        p = self.plano
        self._snap3d = None
        q_cursor = p.raio(*self._raio(x, y))
        if q_cursor is None and not self.modo3d:
            return None
        uv = p.para_2d(q_cursor) if q_cursor is not None else np.zeros(2)
        enc = ""
        livre = self.modo3d and self.base3d == "livre"
        if self.pe.ck_pontos.isChecked() or livre:
            # encaixes como o OSNAP do CADCraft/AutoCAD: ponta > meio > interseção > nó > sobre a linha
            no_pl = [ln for ln in self.linhas if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
            cand = []
            if self.modo3d:                    # esboço 3D: gruda em pontas, meios e nós de qualquer plano
                for ln in self.linhas:
                    cand += [(ln["a"], "ponta"), (ln["b"], "ponta"), ((ln["a"] + ln["b"]) / 2, "meio")]
                cand += [(c, "nó") for c in self.m.juntas.values()]
            for ln in no_pl:
                cand += [(ln["a"], "ponta"), (ln["b"], "ponta"), ((ln["a"] + ln["b"]) / 2, "meio")]
            seg = [(p.para_2d(ln["a"]), p.para_2d(ln["b"])) for ln in no_pl[:300]]
            for i in range(len(seg)):
                for k in range(i + 1, len(seg)):
                    q = S.intersecao_2d(*seg[i], *seg[k])
                    if q is not None:
                        cand.append((p.para_3d(q), "interseção"))
            if not self.modo3d:
                cand += [(c, "nó") for c in self.m.juntas.values() if abs(p.distancia(c)) < 1]
            if ignorar is not None:                                   # arrastando: não gruda nele mesmo
                cand = [(c, t) for c, t in cand if np.linalg.norm(np.asarray(c) - ignorar) > 0.5]
                no_pl = [ln for ln in no_pl if np.linalg.norm(ln["a"] - ignorar) > 0.5
                         and np.linalg.norm(ln["b"] - ignorar) > 0.5]
            prio = {"ponta": 0, "meio": 1, "interseção": 2, "nó": 3}
            if cand:
                T = self._tela([c for c, _ in cand])
                d = np.linalg.norm(T - np.array([x, y]), axis=1)
                perto = [k for k in range(len(cand)) if d[k] < tol_px]
                if perto:
                    k = min(perto, key=lambda i: (prio[cand[i][1]], d[i]))
                    uv, enc = p.para_2d(cand[k][0]), cand[k][1]
                    if self.modo3d:
                        self._snap3d = np.asarray(cand[k][0], float)
            if not enc and no_pl:                                    # "mais próximo": cai sobre a linha
                A, B = self._tela([ln["a"] for ln in no_pl]), self._tela([ln["b"] for ln in no_pl])
                c = np.array([x, y], float)
                V = B - A
                s = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
                d = np.linalg.norm(A + V * s[:, None] - c, axis=1)
                k = int(np.argmin(d))
                if d[k] < tol_px * 0.6:
                    a2, b2 = p.para_2d(no_pl[k]["a"]), p.para_2d(no_pl[k]["b"])
                    uv = a2 + (b2 - a2) * float(np.clip((uv - a2) @ (b2 - a2) / ((b2 - a2) @ (b2 - a2)), 0, 1))
                    enc = "sobre a linha"
        if livre and not enc:
            return None                        # plano livre: só pontos existentes
        if q_cursor is None and not enc:
            return None
        if not enc and self.pe.ck_grade.isChecked():
            g = self.pe.sp_grade.value()
            uv = np.round(uv / g) * g
            enc = "grade"
        rel = ""
        if self.ini is not None and self.pe.ck_hv.isChecked() and enc in ("grade", "") and \
                self.ferramenta == "linha":
            uv, rel = S.travar_hv(self.ini, uv)
        return np.asarray(uv, float), rel, enc

    def linha_na_tela(self, x, y, tol_px: float = 10.0):
        if not self.linhas:
            return None
        A = self._tela([ln["a"] for ln in self.linhas])
        B = self._tela([ln["b"] for ln in self.linhas])
        c = np.array([x, y], float)
        V = B - A
        s = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
        d = np.linalg.norm(A + V * s[:, None] - c, axis=1)
        k = int(np.argmin(d))
        return k if d[k] < tol_px else None

    # ---- ações ---------------------------------------------------------------------------------------------------
    def duplo_clique(self, x, y) -> bool:
        """Duplo clique numa linha (fora da ferramenta Linha/Retângulo): cota inteligente, como no SOLIDWORKS."""
        if not self.ativo or self.membro or self.ferramenta in ("linha", "retangulo"):
            return False
        k = self.linha_na_tela(x, y)
        if k is None:
            return False
        self.arrasto = None
        self.dialogo_cota(k)
        return True

    def dialogo_cota(self, k: int):
        p = self.plano
        outras = [i for i, ln in enumerate(self.linhas) if i != k and abs(p.distancia(ln["a"])) < 1
                  and abs(p.distancia(ln["b"])) < 1]
        d = DialogoCota(self.j, self.m, p, k, outras)
        if d.exec() == QDialog.Accepted:
            return self.cotar(k, **d.valores())
        return False

    def clique(self, x, y):
        if self.membro:
            k = self.linha_na_tela(x, y)
            if k is not None:
                self._membro_sel([i for i in self.sel if i != k] if k in self.sel else self.sel + [k])
            return
        if self.ferramenta == "selecionar":
            q = self.ponta_na_tela(x, y)
            if q is not None:                                         # botão apertado numa ponta: arrastar
                self.marco()
                self.arrasto = {"atual": q.copy(), "inicio": q.copy(), "xy": (x, y)}
                return
            k = self.linha_na_tela(x, y)
            if k is not None:
                self.selecionar([i for i in self.sel if i != k] if k in self.sel else self.sel + [k])
            return
        if self.ferramenta == "cota":
            k = self.linha_na_tela(x, y)
            if k is not None:
                self.dialogo_cota(k)
            return
        r = self.ponto(x, y)
        if r is None:
            return
        self.colocar(r[0])

    def ponta_na_tela(self, x, y, tol_px: float = 9.0):
        """Ponta de linha do plano do esboço sob o cursor (3D) ou None."""
        p = self.plano
        pts = [ln[e] for ln in self.linhas for e in ("a", "b")
               if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
        if not pts:
            return None
        d = np.linalg.norm(self._tela(pts) - np.array([x, y], float), axis=1)
        k = int(np.argmin(d))
        return np.asarray(pts[k], float) if d[k] < tol_px else None

    def arrastar(self, x, y):
        """Mouse com o botão apertado numa ponta: o ponto (e as linhas e o nó ligados nele) acompanha o cursor."""
        r = self.ponto(x, y, ignorar=self.arrasto["atual"])
        if r is None:
            return
        novo = self.plano.para_3d(r[0])
        if np.linalg.norm(novo - self.arrasto["atual"]) < 1e-6:
            return
        res = S.mover_ponto(self.m, self.arrasto["atual"], novo)
        self.arrasto["atual"] = novo
        if res["no"] is not None:
            self.arrasto["no"] = res["no"]
        self.cursor = r
        self.j.desenhar()

    def soltar(self, x, y):
        """Fim do arrasto. Sem movimento = clique: seleciona a linha."""
        a, self.arrasto = self.arrasto, None
        if a is None:
            return None
        if np.linalg.norm(a["atual"] - a["inicio"]) < 1e-6:
            if self.historico:
                self.historico.pop()                                  # não mexeu: não conta para o Ctrl+Z
            k = self.linha_na_tela(*a["xy"])
            if k is not None:
                self.selecionar([i for i in self.sel if i != k] if k in self.sel else self.sel + [k])
            return None
        self.j.modificado = True
        self.j.log(f"Ponto movido: {_txt_ponto(a['inicio'])} → {_txt_ponto(a['atual'])}"
                   + (f" (nó {a['no']} e as barras ligadas a ele)" if a.get("no") is not None else ""))
        if a.get("no") is not None:
            self._barras_mudaram = True
            self.j.editor.recarregar()
            self.j._modelo_mudou()
        self._lista()
        self.cursor = None
        self.j.desenhar()
        return a["atual"]

    def limpar_selecao(self):
        self.selecionar([])

    def colocar(self, uv):
        """Ponto do esboço (clicado ou digitado) para a ferramenta ativa."""
        uv = np.asarray(uv, float)
        if self.modo3d:
            return self._colocar_3d(uv)
        if self.ini is None:
            self.ini = uv
            self.j.desenhar()
            return None
        self.marco()
        novas = []
        if self.ferramenta == "retangulo":
            try:
                for a, b in S.retangulo(self.plano, self.ini, uv):
                    k = S.adicionar_linha(self.m, a, b, self.plano.nome)
                    if k is not None:
                        novas.append(k)
            except ValueError:
                return None
            self.ini = None
        else:
            k = S.adicionar_linha(self.m, self.plano.para_3d(self.ini), self.plano.para_3d(uv), self.plano.nome)
            if k is not None:
                novas.append(k)
            self.ini = uv
        if novas:
            pontas = {tuple(self.linhas[k][e]) for k in novas for e in ("a", "b")}
            lig = sum(S.ligar_ponto(self.m, q) for q in pontas)
            if lig:
                self.j.log(f"Esboço: linha ligada no meio de {lig} outra(s) (a outra foi dividida no ponto).")
            self.j.modificado = True
            self._lista()
        self.j.desenhar()
        return novas

    def _colocar_3d(self, uv):
        q3 = self._snap3d if self._snap3d is not None else self.plano.para_3d(uv)
        self._snap3d = None
        if self.ini3d is None:
            self.ini3d = np.asarray(q3, float)
            self._ancorar()
            self.j.desenhar()
            return None
        self.marco()
        novas = []
        if self.ferramenta == "retangulo":
            try:
                pares = S.retangulo(self.plano, self.ini, self.plano.para_2d(q3))
            except ValueError:
                return None
            self.ini3d = None
        else:
            pares = [(self.ini3d, q3)]
            self.ini3d = np.asarray(q3, float)
        for a, b in pares:
            k = S.adicionar_linha(self.m, a, b, S.ESBOCO_3D)
            if k is not None:
                novas.append(k)
        self._ancorar()
        if novas:
            for q in {tuple(self.linhas[k][e]) for k in novas for e in ("a", "b")}:
                S.ligar_ponto(self.m, q)
            self.j.modificado = True
            self._lista()
        self.j.desenhar()
        return novas

    def comecar_em(self, uv):
        self.ini = np.asarray(uv, float)
        self.j.desenhar()

    def inserir_digitado(self):
        if not self.ativo or self.ferramenta not in ("linha", "retangulo"):
            self.usar("linha")
        if self.ini is None:
            self.ini = np.array([self.pe.sp_u0.value(), self.pe.sp_v0.value()])
        if self.pe.rb_polar.isChecked() and self.ferramenta == "linha":
            uv = S.ponto_digitado(self.ini, comprimento=self.pe.sp_comp.value(), angulo=self.pe.sp_ang.value())
        else:
            uv = S.ponto_digitado(self.ini, du=self.pe.sp_du.value(), dv=self.pe.sp_dv.value())
        return self.colocar(uv)

    def fim_cadeia(self):
        self.ini = self.ini3d = None
        self.j.desenhar()

    def cotar(self, k: int, comprimento: float | None = None, angulo: float | None = None, ref: int | None = None):
        """Cota inteligente: a linha k passa a ter o comprimento e/ou o ângulo dados (nucleo.esboco.cotar_linha)."""
        ln = self.linhas[k]
        if ln["perfil"]:
            QMessageBox.information(self.j, "Cota inteligente",
                                    f"A linha L{k + 1} já é membro ({ln['perfil']}): as barras não acompanham a cota. "
                                    "Apague o membro (aba Barras) ou desenhe outra linha.")
            return False
        self.marco()
        try:
            S.cotar_linha(self.m, self.plano, k, comprimento, angulo, ref)
        except ValueError as e:
            self.historico.pop()
            QMessageBox.information(self.j, "Cota inteligente", str(e))
            return False
        partes = ([f"{comprimento:g} mm"] if comprimento is not None else []) + \
                 ([f"{angulo:g}°" + (f" com L{ref + 1}" if ref is not None else "")] if angulo is not None else [])
        self.j.log(f"Cota: L{k + 1} = {', '.join(partes)}")
        self.j.modificado = True
        self._lista()
        self.j.desenhar()
        return True

    def selecionar(self, idx):
        self.sel = sorted(set(idx))
        lst = self.pe.lista
        lst.blockSignals(True)
        for r in range(lst.count()):
            lst.item(r).setSelected(lst.item(r).data(Qt.UserRole) in self.sel)
        lst.blockSignals(False)
        self.j.desenhar()

    def _lista_mudou(self):
        self.sel = sorted(it.data(Qt.UserRole) for it in self.pe.lista.selectedItems())
        self.j.desenhar()

    def _lista(self):
        lst = self.pe.lista
        lst.blockSignals(True)
        lst.clear()
        for k, ln in enumerate(self.linhas):
            L = np.linalg.norm(ln["b"] - ln["a"])
            it = QListWidgetItem(f"L{k + 1}  {L:.0f} mm  {ln['perfil'] or '(sem perfil)'}  — "
                                 f"{_txt_ponto(ln['a'])} → {_txt_ponto(ln['b'])}")
            it.setData(Qt.UserRole, k)
            it.setToolTip(ln["plano"] or "")
            lst.addItem(it)
            it.setSelected(k in self.sel)
        lst.blockSignals(False)

    def apagar_selecionadas(self):
        if not self.sel:
            return 0
        self.marco()
        r = S.remover_linhas(self.m, self.sel, apagar_barras=True)
        n = r["linhas"]
        self.j.log(f"Esboço: {n} linha(s) apagada(s)" + (f" e {len(r['barras'])} barra(s) do modelo"
                                                          if r["barras"] else ""))
        self.sel = []
        self.j.modificado = True
        if r["barras"]:
            self._barras_mudaram = True
            self.j.editor.recarregar()
            self.j._modelo_mudou()
        self._lista()
        self.j.desenhar()
        return n

    # ---- membro estrutural ---------------------------------------------------------------------------------------
    def abrir_membro(self, perfil: str | None = None):
        j = self.j
        if not j.proj:
            j.novo()
        pre = list(self.sel)
        if self.ativo:
            self.sair(True)
        S.linhas_das_barras(self.m)
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        atual = perfil or self.pmb.cb_perfil.currentText() or j.editor.cb_secao_nova.currentText()
        self.pmb.carregar_perfis(self.m, atual)
        self.membro = True
        j.pilha.setCurrentWidget(self.area_pmb)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("membro")
        self._docs_direita_membro = j.esconder_direita(True)
        j.modo_tela_cheia_esboco(True)
        self._membro_sel(pre)
        if not self.linhas:
            j.log("Membro estrutural: não há linhas de esboço — desenhe primeiro (Esboço › Linha) ou importe um IGES.")

    def _membro_sel(self, idx):
        self.sel = sorted(set(idx))
        lst = self.pmb.lista
        lst.clear()
        for k in self.sel:
            ln = self.linhas[k]
            lst.addItem(f"L{k + 1}  {np.linalg.norm(ln['b'] - ln['a']):.0f} mm  {ln['perfil'] or '(sem perfil)'}")
        self.j.desenhar()

    def aplicar_membro(self):
        if not self.sel:
            QMessageBox.information(self.j, "Membro estrutural", "Clique nas linhas do esboço que viram barra.")
            return None
        perfil = self.pmb.cb_perfil.currentText().strip()
        self.marco()
        try:
            r = S.membro_estrutural(self.m, self.sel, perfil)
        except ValueError as e:
            QMessageBox.warning(self.j, "Membro estrutural", str(e))
            return None
        self.j.log(f"Membro estrutural {perfil}: {len(self.sel)} linha(s) → {len(r['novas'])} barra(s) nova(s), "
                   f"{len(r['trocadas'])} trocada(s) de perfil.")
        self.fechar_membro(redesenhar=False)
        self.j.editor.recarregar()
        self.j._modelo_mudou()
        self.j.desenhar()
        return r

    def fechar_membro(self, redesenhar: bool = True):
        if self.membro:
            self.j.esconder_direita(False, getattr(self, "_docs_direita_membro", None))
            self.j.modo_tela_cheia_esboco(False)
        self.membro, self.sel = False, []
        self.j.pilha.setCurrentIndex(0)
        self.j.canto.mostrar(None)
        if redesenhar:
            self.j.desenhar()

    # ---- desenho -------------------------------------------------------------------------------------------------
    def desenhar(self, pl):
        """Linhas do esboço (sempre: sem perfil em azul) e, editando, grade do plano, pontas e cotas."""
        if not self.j.proj:
            return
        ls = self.linhas
        fs = max(8, self.j._fonte() - 4)
        p = self.plano if self.ativo else None
        if p is not None:                                  # grade primeiro (e um pouco atrás): as linhas ficam por cima
            u0, u1, v0, v1 = self._extensao()
            tam_pl = max(u1 - u0, v1 - v0)
            atras = -p.normal * 0.002 * tam_pl
            g = self.pe.sp_grade.value()
            passo = g * max(1, int(np.ceil(tam_pl / (40 * g))))
            us = np.arange(np.floor(u0 / passo) * passo, u1 + passo / 2, passo)
            vs = np.arange(np.floor(v0 / passo) * passo, v1 + passo / 2, passo)
            G = [(p.para_3d((u, vs[0])), p.para_3d((u, vs[-1]))) for u in us] +                 [(p.para_3d((us[0], v)), p.para_3d((us[-1], v))) for v in vs]
            pl.add_mesh(pv.line_segments_from_points(np.array(G).reshape(-1, 3) + atras), color="#d5dde5",
                        line_width=1, pickable=False)
            tam = 0.06 * tam_pl
            pl.add_mesh(pv.line_segments_from_points(np.array([p.origem, p.para_3d((tam, 0))]) + atras),
                        color="#d32f2f", line_width=3, pickable=False)
            pl.add_mesh(pv.line_segments_from_points(np.array([p.origem, p.para_3d((0, tam))]) + atras),
                        color="#388e3c", line_width=3, pickable=False)
        if ls:
            sem = [k for k, ln in enumerate(ls) if not ln["perfil"]]
            com = [k for k, ln in enumerate(ls) if ln["perfil"]]
            for idx, cor, w in ((sem, COR_LINHA, 3), (com if (self.ativo or self.membro) else [], COR_MEMBRO, 2),
                                (self.sel, COR_SEL, 7)):
                idx = [k for k in idx if k < len(ls)]
                if idx:
                    P = np.array([[ls[k]["a"], ls[k]["b"]] for k in idx]).reshape(-1, 3)
                    pl.add_mesh(pv.line_segments_from_points(P), color=cor, line_width=w, pickable=False)
        if p is None:
            if self.membro:
                pl.add_text(f"Membro estrutural ({self.pmb.cb_perfil.currentText()}): {len(self.sel)} linha(s) — "
                            "clique nas linhas; ✓ ou Enter aplica, Esc cancela", position="lower_left", font_size=fs,
                            color="#e65100")
            return
        no_plano = [k for k, ln in enumerate(ls) if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
        if no_plano:
            pts = np.array([q for k in no_plano for q in (ls[k]["a"], ls[k]["b"])])
            pl.add_mesh(pv.PolyData(pts), color="black", point_size=7, render_points_as_spheres=True, pickable=False)
            rot_pts, txt = [], []
            for k in no_plano:                             # cota ao lado da linha (como a cota do SOLIDWORKS)
                a2, b2 = p.para_2d(ls[k]["a"]), p.para_2d(ls[k]["b"])
                d = (b2 - a2) / max(np.linalg.norm(b2 - a2), 1e-9)
                n2 = np.array([-d[1], d[0]])
                if n2[1] < -1e-9 or (abs(n2[1]) < 1e-9 and n2[0] > 0):
                    n2 = -n2                               # acima da horizontal, à esquerda da vertical
                rot_pts.append(p.para_3d((a2 + b2) / 2 + n2 * 0.025 * tam_pl))
                ang = float(np.degrees(np.arctan2(d[1], d[0]))) % 180.0
                txt.append(f"{np.linalg.norm(b2 - a2):.0f}" + ("" if min(ang % 90.0, 90.0 - ang % 90.0) < 0.05
                                                                   else f"  {ang:.1f}°"))
            pl.add_point_labels(np.array(rot_pts), txt, font_size=fs, text_color=COR_LINHA, shape_opacity=0.0,
                                show_points=False, always_visible=True, pickable=False, justification_horizontal="center")
        if self.ini is not None:
            pl.add_mesh(pv.PolyData(np.array([p.para_3d(self.ini)])), color=COR_PREVIA, point_size=12,
                        render_points_as_spheres=True, pickable=False)
        pl.add_text(f"Esboço — {p.nome} · {FERRAMENTAS[self.ferramenta]}  (eixo u: vermelho; eixo v: verde)",
                    position="lower_left", font_size=fs, color="#0d47a1")
        self._previa(pl)

    def mover(self, x, y):
        """Movimento do mouse: linha/retângulo "elástico" até o cursor, com comprimento e H/V."""
        if self.ativo and self.arrasto:
            self.arrastar(x, y)
            return
        if not self.ativo or self.ferramenta not in ("linha", "retangulo"):
            return
        r = self.ponto(x, y)
        if r is None:
            return
        self.cursor = r
        self._previa(self.j.vista)
        self.j.vista.render()

    def _previa(self, pl):
        nomes = ("esb_prev", "esb_cursor", "esb_rot")
        if self.cursor is None or not self.ativo:
            for n in nomes:
                pl.remove_actor(n)
            return
        p = self.plano
        uv, rel, enc = self.cursor
        c3 = self._snap3d if (self.modo3d and self._snap3d is not None) else p.para_3d(uv)
        pl.add_mesh(pv.PolyData(np.array([c3])), color=COR_SEL if enc in ("ponta", "meio", "nó", "interseção", "sobre a linha") else COR_PREVIA,
                    point_size=11, render_points_as_spheres=True, pickable=False, name="esb_cursor")
        rot = f"({uv[0]:.0f}, {uv[1]:.0f})"
        if self.ini is not None:
            if self.ferramenta == "retangulo":
                try:
                    segs = S.retangulo(p, self.ini, uv)
                except ValueError:
                    segs = [(p.para_3d(self.ini), c3)]
                d = np.abs(uv - self.ini)
                rot = f"{d[0]:.0f} × {d[1]:.0f}"
            elif self.modo3d and self.ini3d is not None:
                segs = [(self.ini3d, c3)]
                dd = c3 - self.ini3d
                L = float(np.linalg.norm(dd))
                rot = f"L = {L:.0f}  Δ = ({dd[0]:.0f}, {dd[1]:.0f}, {dd[2]:.0f})" + (f"  [{rel}]" if rel else "")
            else:
                segs = [(p.para_3d(self.ini), c3)]
                L = float(np.linalg.norm(uv - self.ini))
                ang = float(np.degrees(np.arctan2(*(uv - self.ini)[::-1])))
                rot = f"L = {L:.0f}  {ang:.1f}°" + (f"  [{rel}]" if rel else "")
            pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=COR_PREVIA, line_width=3,
                        pickable=False, name="esb_prev")
        else:
            pl.remove_actor("esb_prev")
        if enc in ("ponta", "meio", "nó", "interseção", "sobre a linha"):
            rot += f"  ⟵ {enc}"
        pl.add_point_labels(np.array([c3]), [rot], font_size=max(8, self.j._fonte() - 3), text_color="#004d40",
                            shape_color="#e0f2f1", shape_opacity=0.85, show_points=False, always_visible=True,
                            pickable=False, name="esb_rot")


class CantoConfirmacao(QWidget):
    """Canto de confirmação do SOLIDWORKS (canto superior direito da vista): ✓ sai mantendo, ✗ cancela."""

    def __init__(self, pai, esb: ControleEsboco):
        super().__init__(pai)
        self.esb = esb
        self.setAttribute(Qt.WA_NativeWindow)                      # fica por cima da janela nativa do VTK
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        self.lb = QLabel()
        self.lb.setStyleSheet("color: #ffffff; font-weight: 600;")
        h.addWidget(self.lb)
        self.bt_ok = QToolButton()
        self.bt_x = QToolButton()
        for b, nome in ((self.bt_ok, "ok"), (self.bt_x, "cancelar")):
            b.setIcon(icone(nome, 30))
            b.setIconSize(b.iconSize() * 1.6)
            b.setAutoRaise(True)
            h.addWidget(b)
        self.bt_ok.clicked.connect(lambda *_: self._ok())
        self.bt_x.clicked.connect(lambda *_: self._x())
        self.setStyleSheet("CantoConfirmacao { background: #2b2b2b; border: 1px solid #5f6b73; }")
        self.setAutoFillBackground(True)
        self.modo = None
        self.hide()

    def mostrar(self, modo):
        self.modo = modo
        if modo is None:
            self.hide()
            return
        self.lb.setText({"esboco": "Sair do esboço", "membro": "Membro estrutural"}[modo])
        self.bt_ok.setToolTip("Sair do esboço (manter)" if modo == "esboco" else "OK — criar as barras")
        self.bt_x.setToolTip("Descartar as alterações do esboço" if modo == "esboco" else "Cancelar")
        self.show()
        self.raise_()

    def _ok(self):
        if self.modo == "esboco":
            self.esb.sair(True)
        elif self.modo == "membro":
            self.esb.aplicar_membro()

    def _x(self):
        if self.modo == "esboco":
            self.esb.sair(False)
        elif self.modo == "membro":
            self.esb.fechar_membro()
