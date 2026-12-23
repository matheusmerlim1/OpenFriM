"""Caixa "Escolher perfil" (pedido de 22/dez: "coloque um ícone de caixa para mostrar o perfil igual à caixa de edição
de perfil onde tem o perfil de frente. Assim eu consigo escolher o perfil com base nas cotas").

Aberta pelo botão com ícone ao lado de cada seletor de perfil (interface.seletor_perfil.SeletorPerfil,
interface.campo_perfil.CampoPerfil). À esquerda: nível 1 › nível 2 (os mesmos do seletor) e a tabela de TODOS os
tamanhos com as cotas (d, b, tf, tw, r — ou D, t no tubo), A, massa e inércias, ordenável (clique no cabeçalho) e com
filtro por faixa de uma coluna; à direita, o desenho de frente cotado da linha escolhida (o mesmo do Editar perfil) e
as propriedades. OK devolve o nome (o seletor de origem o recebe como se fosse escolhido no combo)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QToolButton,
                               QVBoxLayout)

from nucleo import perfil_editavel as E

FILETES = {"I": 4, "C": 2, "T": 2, "L": 1}


def icone_escolher(tam: int = 20) -> QIcon:
    """Caixa com um perfil I de frente e uma cota em cima."""
    pm = QPixmap(tam, tam)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    k = tam / 20
    p.setPen(QPen(QColor("#607d8b"), 1.2 * k))
    p.setBrush(QColor(255, 255, 255, 40))
    p.drawRoundedRect(QRectF(1 * k, 1 * k, 18 * k, 18 * k), 2.5 * k, 2.5 * k)
    p.setPen(QPen(QColor("#1565c0"), 1.0 * k))
    p.setBrush(QColor("#64b5f6"))
    pts = [(5, 7), (15, 7), (15, 9), (11, 9), (11, 15), (15, 15), (15, 17), (5, 17), (5, 15), (9, 15), (9, 9),
           (5, 9)]
    p.drawPolygon(QPolygonF([QPointF(x * k, y * k) for x, y in pts]))
    p.setPen(QPen(QColor("#e65100"), 1.1 * k))
    p.drawLine(QPointF(5 * k, 4 * k), QPointF(15 * k, 4 * k))
    for x in (5, 15):
        p.drawLine(QPointF(x * k, 2.8 * k), QPointF(x * k, 5.2 * k))
    p.end()
    return QIcon(pm)


def botao_escolher(abrir) -> QToolButton:
    """Botão pequeno com o ícone da caixa; abrir() é chamado no clique."""
    b = QToolButton()
    b.setIcon(icone_escolher())
    b.setAutoRaise(True)
    b.setToolTip("Escolher perfil vendo as cotas: tabela de todos os tamanhos da família com o desenho de frente "
                 "cotado")
    b.setAccessibleName("Escolher perfil pelas cotas")
    b.clicked.connect(lambda *_: abrir())
    return b


def modelo_de(w):
    """Modelo aberto (seções "No modelo") pelos pais do widget: janela com proj.sap ou painel com _m."""
    while w is not None:
        for m in (getattr(getattr(w, "proj", None), "sap", None), getattr(w, "_m", None)):
            if m is not None and hasattr(m, "secoes"):
                return m
        w = w.parent() if hasattr(w, "parent") else None
    return None


def raio_estimado(forma: str, v: dict, A: float) -> float:
    """Raio de concordância pela diferença entre a área tabelada e a das placas (conta fechada, sem contorno)."""
    d, b, tf, tw = (float(v.get(k, 0) or 0) for k in ("d", "bf", "tf", "tw"))
    if forma not in FILETES or not (A and d and b and tf and tw):
        return 0.0
    placas = {"I": 2 * b * tf + (d - 2 * tf) * tw, "C": 2 * b * tf + (d - 2 * tf) * tw,
              "T": b * tf + (d - tf) * tw, "L": b * tf + (d - tf) * tw}[forma]
    return math.sqrt(max(A - placas, 0.0) / (FILETES[forma] * (1 - math.pi / 4)))


def dados(s: dict) -> tuple[str, dict]:
    """Forma editável (ou "" se não for) e as cotas {d, bf, tf, tw, r} da seção."""
    forma = E.FORMA_DO_SHAPE.get(str(s.get("Shape", "")), "")
    v = {"d": float(s.get("t3", 0) or 0), "bf": float(s.get("t2", 0) or 0), "tf": float(s.get("tf", 0) or 0),
         "tw": float(s.get("tw", 0) or 0)}
    if forma in ("Pipe", "O", "R"):
        return forma, {k: v[k] for k in E.FORMAS[forma][2]}
    if forma:
        v["r"] = round(raio_estimado(forma, v, float(s.get("Area", 0) or 0)), 1)
    return forma, v


def num(x: float) -> str:
    """4 algarismos sem notação científica (26 000 e não 2.6e+04)."""
    return f"{x:,.0f}" if abs(x) >= 1e4 else f"{x:,.4g}"


class _Num(QTableWidgetItem):
    """Célula numérica: ordena pelo valor."""

    def __init__(self, x, fmt=None):
        super().__init__("—" if x is None else (fmt.format(x) if fmt else num(x)))
        self.x = -math.inf if x is None else float(x)
        self.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, o):
        return self.x < getattr(o, "x", -math.inf)


class DialogoEscolherPerfil(QDialog):
    """grupos {nível 1: {nível 2: [nomes]}} (os do seletor); atual = nome escolhido agora; m = modelo (opcional)."""

    def __init__(self, pai, grupos: dict, atual: str = "", m=None, rotulos=("Tipo", "Norma / família"),
                 gama: float = 7.69729e-5):
        super().__init__(pai)
        self.setWindowTitle("Escolher perfil pelas cotas")
        self.grupos, self.m, self.gama, self.escolhido = grupos, m, gama, None
        self._sec: dict = {}
        lay = QVBoxLayout(self)
        topo = QFormLayout()
        self.cb_grupo, self.cb_sub = QComboBox(), QComboBox()
        self.cb_grupo.addItems(list(grupos))
        topo.addRow(rotulos[0], self.cb_grupo)
        topo.addRow(rotulos[1], self.cb_sub)
        hf = QHBoxLayout()
        self.cb_col = QComboBox()
        self.cb_col.setToolTip("Coluna do filtro")
        self.sp_min, self.sp_max = QDoubleSpinBox(), QDoubleSpinBox()
        for sp, pre in ((self.sp_min, "de "), (self.sp_max, "até ")):
            sp.setRange(0.0, 1e9)
            sp.setDecimals(2)
            sp.setPrefix(pre)
            sp.setSpecialValueText(pre + "—")
            sp.setKeyboardTracking(False)
            sp.valueChanged.connect(self.filtrar)
            hf.addWidget(sp, 1)
        hf.insertWidget(0, self.cb_col, 1)
        self.lb_n = QLabel()
        hf.addWidget(self.lb_n)
        topo.addRow("Filtrar", hf)
        lay.addLayout(topo)
        meio = QHBoxLayout()
        self.tab = QTableWidget(0, 0)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tab.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tab.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tab.verticalHeader().setVisible(False)
        self.tab.setWordWrap(False)
        self.tab.currentCellChanged.connect(lambda *_: self.mostrar())
        self.tab.cellDoubleClicked.connect(lambda *_: self._ok())
        meio.addWidget(self.tab, 3)
        dir_ = QVBoxLayout()
        from interface.perfil_editar_ui import DesenhoCotado
        self.desenho = DesenhoCotado()
        dir_.addWidget(self.desenho, 3)
        self.props = QTableWidget(len(E.PROPS), 1)
        self.props.setHorizontalHeaderLabels(["Valor"])
        self.props.setVerticalHeaderLabels([f"{rot} [{u}]" for _, rot, u, _ in E.PROPS])
        self.props.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.props.setEditTriggers(QAbstractItemView.NoEditTriggers)
        dir_.addWidget(self.props, 2)
        meio.addLayout(dir_, 2)
        lay.addLayout(meio, 1)
        self.bts = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bts.accepted.connect(self._ok)
        self.bts.rejected.connect(self.reject)
        lay.addWidget(self.bts)
        from interface import seletor_grupos as G
        pos = G.localizar(G.indice(grupos), atual) if atual else None
        self.cb_grupo.currentTextChanged.connect(self._grupo_mudou)
        self.cb_sub.currentTextChanged.connect(lambda *_: self.preencher())
        self.cb_col.currentIndexChanged.connect(self.filtrar)
        if pos:
            self.cb_grupo.blockSignals(True)
            self.cb_grupo.setCurrentText(pos[0])
            self.cb_grupo.blockSignals(False)
        self._grupo_mudou(self.cb_grupo.currentText(), sub=pos[1] if pos else None)
        if pos:
            self.selecionar(pos[2])
        self.resize(1180, 640)

    # ---------------------------------------------------------------- dados
    def secao(self, nome: str) -> dict | None:
        if nome not in self._sec:
            from nucleo import trelica_perfis as TP
            try:
                self._sec[nome] = TP.secao_dict(self.m, nome)
            except (ValueError, KeyError, TypeError):
                self._sec[nome] = None
        return self._sec[nome]

    def nomes(self) -> list[str]:
        return list(self.grupos.get(self.cb_grupo.currentText(), {}).get(self.cb_sub.currentText(), []))

    def _grupo_mudou(self, g: str, sub: str | None = None):
        self.cb_sub.blockSignals(True)
        self.cb_sub.clear()
        self.cb_sub.addItems(list(self.grupos.get(g, {})))
        if sub:
            self.cb_sub.setCurrentText(sub)
        self.cb_sub.blockSignals(False)
        self.preencher()

    def colunas(self, formas: set) -> list[tuple[str, str]]:
        """(chave, título) das colunas de cota conforme a forma da família."""
        if formas <= {"Pipe"}:
            return [("d", "D (mm)"), ("tw", "t (mm)")]
        if formas <= {"O"}:
            return [("d", "D (mm)")]
        if formas <= {"R"}:
            return [("d", "d (mm)"), ("bf", "b (mm)")]
        return [("d", "d (mm)"), ("bf", "b (mm)"), ("tf", "tf (mm)"), ("tw", "tw (mm)"), ("r", "r (mm)")]

    def preencher(self):
        """Tabela com todos os tamanhos do nível 2 escolhido (mantém o perfil escolhido se ainda estiver nela)."""
        atual = self.atual()
        linhas = []
        for n in self.nomes():
            s = self.secao(n)
            if s is not None:
                linhas.append((n, s, *dados(s)))
        cols = self.colunas({f for *_, f, _ in linhas})
        extra = [("Area", "A (cm²)"), ("massa", "Massa (kg/m)"), ("I33", "I₃₃ (cm⁴)"), ("I22", "I₂₂ (cm⁴)")]
        fat = {k: f for k, _, _, f in E.PROPS}
        self.tab.setSortingEnabled(False)
        self.tab.clear()
        self.tab.setColumnCount(1 + len(cols) + len(extra))
        self.tab.setHorizontalHeaderLabels(["Perfil"] + [t for _, t in cols] + [t for _, t in extra])
        self.tab.setRowCount(len(linhas))
        for i, (n, s, forma, v) in enumerate(linhas):
            it = QTableWidgetItem(n)
            it.setData(Qt.UserRole, n)
            self.tab.setItem(i, 0, it)
            for j, (k, _) in enumerate(cols):
                x = v.get(k)
                self.tab.setItem(i, 1 + j, _Num(x if x else None, "{:g}"))
            res = E.resumo(s, self.gama)
            for j, (k, _) in enumerate(extra):
                self.tab.setItem(i, 1 + len(cols) + j, _Num(res.get(k, 0) * fat[k] or None))
        self.tab.setSortingEnabled(True)
        self.tab.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        sel_col = self.cb_col.currentText()
        self.cb_col.blockSignals(True)
        self.cb_col.clear()
        self.cb_col.addItems([t for _, t in cols] + [t for _, t in extra])
        if sel_col:
            self.cb_col.setCurrentText(sel_col)
        self.cb_col.blockSignals(False)
        self.filtrar()
        if not self.selecionar(atual) and self.tab.rowCount():
            self.selecionar(self._primeira_visivel())

    def _primeira_visivel(self) -> str:
        for i in range(self.tab.rowCount()):
            if not self.tab.isRowHidden(i):
                return self.tab.item(i, 0).text()
        return ""

    def filtrar(self, *_):
        """Esconde as linhas fora da faixa [de, até] da coluna escolhida (0 = sem limite)."""
        c = self.cb_col.currentIndex() + 1
        lo, hi = self.sp_min.value(), self.sp_max.value()
        vis = 0
        for i in range(self.tab.rowCount()):
            it = self.tab.item(i, c) if c > 0 else None
            x = getattr(it, "x", None)
            fora = it is not None and ((lo and (x is None or x < lo)) or (hi and (x is None or x > hi)))
            self.tab.setRowHidden(i, bool(fora))
            vis += not fora
        self.lb_n.setText(f"{vis} de {self.tab.rowCount()}")

    # ---------------------------------------------------------------- escolha
    def atual(self) -> str:
        r = self.tab.currentRow()
        it = self.tab.item(r, 0) if r >= 0 else None
        return it.text() if it else ""

    def selecionar(self, nome: str) -> bool:
        for i in range(self.tab.rowCount()):
            if self.tab.item(i, 0).text() == nome:
                self.tab.setCurrentCell(i, 0)
                self.tab.scrollToItem(self.tab.item(i, 0))
                return True
        return False

    def mostrar(self):
        """Desenho de frente cotado e propriedades do perfil da linha atual."""
        s = self.secao(self.atual()) if self.atual() else None
        if s is None:
            self.desenho.definir("I", {}, None)
            return
        forma, v = dados(s)
        rs = None
        if forma:
            try:
                rs = E.aneis(forma, v)
            except ValueError:
                v["r"] = 0.0
                try:
                    rs = E.aneis(forma, v)
                except ValueError:
                    rs = None
        if rs is None:
            from nucleo import perfil_3d as P3
            rs, forma, v = P3.aneis(s), "R", {"d": float(s.get("t3", 0) or 0), "bf": float(s.get("t2", 0) or 0)}
        self.desenho.definir(forma, v, rs)
        res = E.resumo(s, self.gama)
        for i, (k, _, _, fat) in enumerate(E.PROPS):
            x = res.get(k, 0.0)
            self.props.setItem(i, 0, QTableWidgetItem(num(x * fat) if x else "—"))

    def _ok(self):
        if not self.atual():
            return
        self.escolhido = self.atual()
        self.accept()


def escolher(pai, grupos: dict, atual: str = "", m=None, rotulos=("Tipo", "Norma / família"), exec_: bool = True):
    """Abre a caixa; devolve o nome escolhido (ou None). exec_=False devolve o diálogo (testes)."""
    dlg = DialogoEscolherPerfil(pai, grupos, atual, m if m is not None else modelo_de(pai), rotulos)
    if not exec_:
        return dlg
    return dlg.escolhido if dlg.exec() == QDialog.Accepted else None
