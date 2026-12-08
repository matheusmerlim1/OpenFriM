"""Esboço na tela como no SOLIDWORKS (Esboço › Linha / Retângulo / Cota inteligente, plano, Normal a, canto de
confirmação ✓ ✗) e Membro estrutural (linhas do esboço → barras com o perfil escolhido).

Fluxo: Esboço (escolhe o plano; a vista fica normal a ele e mostra a grade) → Linha: clique no início e nos pontos
seguintes (encadeia; botão direito ou Esc termina a cadeia); a linha "puxa" do último ponto até o cursor com o
comprimento e a relação H/V; o clique gruda nas pontas/meios das linhas e nos nós que estão no plano, senão na grade.
Valores exatos: digite Δu/Δv ou comprimento/ângulo no painel e Enter. Cota inteligente: clique numa linha e digite o
comprimento. ✓ sai do esboço mantendo as linhas; ✗ descarta o que foi feito nesta edição.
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
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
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
    return s


class PainelEsboco(QWidget):
    """PropertyManager do esboço (à esquerda, como no SOLIDWORKS)."""
    ok = Signal()
    cancelar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h, self.lb_titulo = _cabecalho("Esboço", self.ok, self.cancelar)
        v.addLayout(h)
        self.lb_ajuda = QLabel()
        self.lb_ajuda.setWordWrap(True)
        self.lb_ajuda.setStyleSheet("color: #555;")
        v.addWidget(self.lb_ajuda)

        g = QGroupBox("Plano do esboço")
        gl = QGridLayout(g)
        self.cb_plano = QComboBox()
        self.bt_novo_plano = QPushButton(icone("plano", 20), "Novo plano…")
        self.bt_normal = QPushButton(icone("normal", 20), "Normal a")
        gl.addWidget(self.cb_plano, 0, 0, 1, 2)
        gl.addWidget(self.bt_novo_plano, 1, 0)
        gl.addWidget(self.bt_normal, 1, 1)
        v.addWidget(g)

        g = QGroupBox("Ferramenta")
        gl = QHBoxLayout(g)
        self.grupo_ferr = QButtonGroup(self)
        self.bt_ferr = {}
        for k, (chave, nome) in enumerate(FERRAMENTAS.items()):
            b = QToolButton()
            b.setIcon(icone(chave, 28))
            b.setToolTip(nome)
            b.setCheckable(True)
            b.setAutoRaise(True)
            self.grupo_ferr.addButton(b, k)
            self.bt_ferr[chave] = b
            gl.addWidget(b)
        gl.addStretch(1)
        v.addWidget(g)

        g = QGroupBox("Parâmetros (valores exatos)")
        f = QFormLayout(g)
        self.sp_u0, self.sp_v0 = _spin(), _spin()
        h0 = QHBoxLayout()
        h0.addWidget(self.sp_u0)
        h0.addWidget(self.sp_v0)
        self.bt_inicio = QPushButton("Começar neste ponto")
        f.addRow("Início (u, v)", h0)
        f.addRow("", self.bt_inicio)
        self.rb_delta = QRadioButton("Δu, Δv")
        self.rb_polar = QRadioButton("Comprimento e ângulo")
        self.rb_delta.setChecked(True)
        hr = QHBoxLayout()
        hr.addWidget(self.rb_delta)
        hr.addWidget(self.rb_polar)
        f.addRow(hr)
        self.sp_du, self.sp_dv = _spin(), _spin()
        hd = QHBoxLayout()
        hd.addWidget(self.sp_du)
        hd.addWidget(self.sp_dv)
        f.addRow("Δu, Δv", hd)
        self.sp_comp = _spin(0, 1e7)
        self.sp_ang = _spin(-360, 360, "°", 2)
        hp = QHBoxLayout()
        hp.addWidget(self.sp_comp)
        hp.addWidget(self.sp_ang)
        f.addRow("L, ângulo", hp)
        self.bt_inserir = QPushButton("Inserir (Enter)")
        f.addRow("", self.bt_inserir)
        v.addWidget(g)

        g = QGroupBox("Opções")
        f = QFormLayout(g)
        self.sp_grade = _spin(1, 1e5, " mm", 0, 100)
        self.ck_grade = QCheckBox("Encaixar na grade")
        self.ck_grade.setChecked(True)
        self.ck_pontos = QCheckBox("Encaixar em pontas, meios e nós")
        self.ck_pontos.setChecked(True)
        self.ck_hv = QCheckBox("Horizontal / vertical automática")
        self.ck_hv.setChecked(True)
        f.addRow("Grade", self.sp_grade)
        f.addRow(self.ck_grade)
        f.addRow(self.ck_pontos)
        f.addRow(self.ck_hv)
        v.addWidget(g)

        g = QGroupBox("Linhas do esboço")
        gv = QVBoxLayout(g)
        self.lista = QListWidget()
        self.lista.setSelectionMode(QAbstractItemView.ExtendedSelection)
        gv.addWidget(self.lista, 1)
        hb = QHBoxLayout()
        self.bt_apagar = QPushButton(icone("apagar", 18), "Apagar (Del)")
        self.bt_membro = QPushButton(icone("membro", 18), "Membro estrutural…")
        hb.addWidget(self.bt_apagar)
        hb.addWidget(self.bt_membro)
        gv.addLayout(hb)
        v.addWidget(g, 1)
        spins = (self.sp_du, self.sp_dv, self.sp_comp, self.sp_ang)
        for s in spins:
            s.lineEdit().returnPressed.connect(self.bt_inserir.click)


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
        g = QGroupBox("Seleção")
        f = QFormLayout(g)
        self.cb_perfil = QComboBox()
        self.cb_perfil.setEditable(True)
        self.cb_perfil.setMaxVisibleItems(25)
        f.addRow("Perfil", self.cb_perfil)
        v.addWidget(g)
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
        self.sel: list[int] = []      # linhas selecionadas (índices em m.esboco["linhas"])
        self._copia = None
        self._docs_direita = []
        self.cursor = None            # (uv, relação, encaixe) do último movimento do mouse
        self.pe = PainelEsboco()
        self.pmb = PainelMembro()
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
        self.pe.lista.itemSelectionChanged.connect(self._lista_mudou)
        self.pe.sp_grade.valueChanged.connect(lambda _: self.j.desenhar() if self.ativo else None)
        self.pmb.bt_todas.clicked.connect(lambda *_: self._membro_sel([k for k, ln in enumerate(self.linhas)
                                                                        if not ln["perfil"]]))
        self.pmb.bt_limpar.clicked.connect(lambda *_: self._membro_sel([]))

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
        k = next((i for i, p in enumerate(ps) if p.nome == nome), 0)
        cb.setCurrentIndex(k)
        cb.blockSignals(False)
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
        self._copia = copy.deepcopy(S.esboco_do_modelo(self.m))
        self.ativo = True
        self._recarregar_planos(plano or (self.plano.nome if self.plano else None))
        self.sel, self.ini = [], None
        j.pilha.setCurrentWidget(self.pe)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        self._docs_direita = j.esconder_direita(True)            # SOLIDWORKS: o esboço ocupa a tela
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
            if mudou:
                self.j.log("Esboço: alterações descartadas.")
        elif self._copia is not None and (len(self._copia["linhas"]) != len(self.linhas)):
            self.j.modificado = True
            self.j._titulo()
        self.ativo, self.ini, self.sel, self.cursor = False, None, [], None
        self._copia = None
        self.j.pilha.setCurrentIndex(0)
        self.j.canto.mostrar(None)
        self.j.esconder_direita(False, self._docs_direita)
        self.j._camera, self.j._sem_camera = "iso", True       # volta para a vista 3D enquadrada
        n = len(self.linhas)
        sem = sum(not ln["perfil"] for ln in self.linhas)
        if manter:
            self.j.log(f"Esboço fechado: {n} linha(s), {sem} sem perfil (use Membro estrutural para virar barra).")
        self.j.desenhar()

    def usar(self, ferramenta: str, redesenhar: bool = True):
        self.ferramenta = ferramenta
        self.ini = self.cursor = None
        self.pe.bt_ferr[ferramenta].setChecked(True)
        ajuda = {
            "linha": "Linha: clique no início e nos pontos seguintes (a linha continua do último ponto). Botão "
                     "direito ou Esc termina a cadeia. Pontos exatos: digite Δu/Δv ou L/ângulo e Enter.",
            "retangulo": "Retângulo: clique em dois cantos opostos (ou digite Δu/Δv a partir do início e Enter).",
            "selecionar": "Selecionar: clique nas linhas (clique de novo tira). Del apaga; Membro estrutural dá "
                          "perfil às selecionadas.",
            "cota": "Cota inteligente: clique numa linha e digite o comprimento (a ponta final se move junto com "
                    "as linhas ligadas a ela).",
        }[ferramenta]
        self.pe.lb_ajuda.setText(f"Plano: {self.plano.nome if self.plano else '–'}. {ajuda}")
        if redesenhar:
            self.j.desenhar()

    def _plano_escolhido(self, k):
        ps = self._planos()
        if 0 <= k < len(ps):
            self.plano = ps[k]
            self.ini = None
            self.usar(self.ferramenta, redesenhar=False)
            self.normal_a()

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

    def ponto(self, x, y, tol_px: float = 12.0):
        """Clique/cursor (pixels) → (uv, relação "H"/"V"/"", encaixe "ponta"/"meio"/"nó"/"grade"/"")."""
        p = self.plano
        q = p.raio(*self._raio(x, y))
        if q is None:
            return None
        uv = p.para_2d(q)
        enc = ""
        if self.pe.ck_pontos.isChecked():
            # encaixes como o OSNAP do CADCraft/AutoCAD: ponta > meio > interseção > nó > sobre a linha
            no_pl = [ln for ln in self.linhas if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
            cand = []
            for ln in no_pl:
                cand += [(ln["a"], "ponta"), (ln["b"], "ponta"), ((ln["a"] + ln["b"]) / 2, "meio")]
            seg = [(p.para_2d(ln["a"]), p.para_2d(ln["b"])) for ln in no_pl[:300]]
            for i in range(len(seg)):
                for k in range(i + 1, len(seg)):
                    q = S.intersecao_2d(*seg[i], *seg[k])
                    if q is not None:
                        cand.append((p.para_3d(q), "interseção"))
            cand += [(c, "nó") for c in self.m.juntas.values() if abs(p.distancia(c)) < 1]
            prio = {"ponta": 0, "meio": 1, "interseção": 2, "nó": 3}
            if cand:
                T = self._tela([c for c, _ in cand])
                d = np.linalg.norm(T - np.array([x, y]), axis=1)
                perto = [k for k in range(len(cand)) if d[k] < tol_px]
                if perto:
                    k = min(perto, key=lambda i: (prio[cand[i][1]], d[i]))
                    uv, enc = p.para_2d(cand[k][0]), cand[k][1]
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
    def clique(self, x, y):
        if self.membro:
            k = self.linha_na_tela(x, y)
            if k is not None:
                self._membro_sel([i for i in self.sel if i != k] if k in self.sel else self.sel + [k])
            return
        if self.ferramenta == "selecionar":
            k = self.linha_na_tela(x, y)
            if k is not None:
                self.selecionar([i for i in self.sel if i != k] if k in self.sel else self.sel + [k])
            return
        if self.ferramenta == "cota":
            k = self.linha_na_tela(x, y)
            if k is None:
                return
            ln = self.linhas[k]
            L0 = float(np.linalg.norm(ln["b"] - ln["a"]))
            L, ok = QInputDialog.getDouble(self.j, "Cota inteligente", f"Comprimento da linha L{k + 1} (mm):", L0,
                                           1.0, 1e7, 1)
            if ok:
                self.cotar(k, L)
            return
        r = self.ponto(x, y)
        if r is None:
            return
        self.colocar(r[0])

    def colocar(self, uv):
        """Ponto do esboço (clicado ou digitado) para a ferramenta ativa."""
        uv = np.asarray(uv, float)
        if self.ini is None:
            self.ini = uv
            self.j.desenhar()
            return None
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
        self.ini = None
        self.j.desenhar()

    def cotar(self, k: int, L: float):
        """Cota inteligente: a linha k passa a medir L (a ponta b anda na direção da linha; pontas de outras linhas
        que estavam nela andam junto, como a relação 'coincidente' do SOLIDWORKS)."""
        ln = self.linhas[k]
        if ln["perfil"]:
            QMessageBox.information(self.j, "Cota inteligente",
                                    f"A linha L{k + 1} já é membro ({ln['perfil']}): as barras não acompanham a cota. "
                                    "Apague o membro (aba Barras) ou desenhe outra linha.")
            return False
        a, b = ln["a"], ln["b"].copy()
        u = (b - a) / np.linalg.norm(b - a)
        nb = a + u * L
        for i, o in enumerate(self.linhas):
            for e in ("a", "b"):
                if (i != k or e == "b") and np.linalg.norm(o[e] - b) < 0.5 and not o["perfil"]:
                    o[e] = nb.copy()
        self.j.log(f"Cota: L{k + 1} = {L:g} mm")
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
        com = [k for k in self.sel if self.linhas[k]["perfil"]]
        n = S.remover_linhas(self.m, self.sel)
        self.j.log(f"Esboço: {n} linha(s) apagada(s)" + (f" ({len(com)} já eram membro: as barras continuam no "
                                                          "modelo — apague-as na aba Barras se quiser)" if com else ""))
        self.sel = []
        self.j.modificado = True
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
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        cb = self.pmb.cb_perfil
        atual = perfil or cb.currentText() or j.editor.cb_secao_nova.currentText()
        cb.blockSignals(True)
        cb.clear()
        cb.addItems(j._perfis_disponiveis())
        cb.setCurrentText(atual)
        cb.blockSignals(False)
        self.membro = True
        j.pilha.setCurrentWidget(self.pmb)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("membro")
        self._docs_direita_membro = j.esconder_direita(True)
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
                txt.append(f"{np.linalg.norm(b2 - a2):.0f}")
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
        c3 = p.para_3d(uv)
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
        self.lb.setStyleSheet("color: #37474f; font-weight: 600;")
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
        self.setStyleSheet("CantoConfirmacao { background: rgba(255,255,255,220); border: 1px solid #b0bec5; }")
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
