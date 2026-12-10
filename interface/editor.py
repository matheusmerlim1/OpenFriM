"""Painel "Modelo": edição por tabelas (nós, barras, seções, materiais, cargas, combinações, norma).

Unidades na tela: mm, kN, kN/m, kN·m, MPa, kN/m³ (internamente N e mm). Toda edição vai direto para o ModeloSAP e
emite `mudou`; a janela descarta resultados velhos e redesenha.
"""
from __future__ import annotations

import re

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QCompleter, QDialog, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from nucleo import modelador as M
from nucleo.conversor_sap import DIRECOES, CargaBarra, Padrao

ROTULAS = {"—": (), "M2 + M3 (rótula)": ("M2", "M3"), "M3": ("M3",), "M2": ("M2",)}
DIRS = ["Gravity", "X", "Y", "Z"]


def num(txt) -> float:
    return float(str(txt).strip().replace(",", ".")) if str(txt).strip() else 0.0


def fmt(v: float, casas: int = 3) -> str:
    s = f"{v:.{casas}f}".rstrip("0").rstrip(".") if casas else f"{v:.0f}"
    return (s if s not in ("-0", "") else "0").replace(".", ",")


def ler_fatores(txt: str) -> list[tuple[str, float]]:
    """'1,2 DEAD + 1,6 LIVE - 0,5 X' → [("DEAD", 1.2), ("LIVE", 1.6), ("X", -0.5)]."""
    t = txt.replace(",", ".").replace("×", " ").replace("*", " ")
    casos = []
    for m in re.finditer(r"([+-]?)\s*(\d+(?:\.\d*)?)?\s*([A-Za-z_][\w\-.]*)", t):
        f = float(m.group(2)) if m.group(2) else 1.0
        casos.append((m.group(3), -f if m.group(1) == "-" else f))
    if not casos:
        raise ValueError(f"combinação vazia: '{txt}'")
    return casos


def escrever_fatores(casos) -> str:
    partes = []
    for k, (c, f) in enumerate(casos):
        sinal = "-" if f < 0 else ("+" if k else "")
        partes.append(f"{sinal} {fmt(abs(f))} {c}".strip())
    return " ".join(partes)


class Tabela(QTableWidget):
    def __init__(self, colunas, so_leitura=()):
        super().__init__(0, len(colunas))
        self.setHorizontalHeaderLabels(colunas)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.horizontalHeader().setStretchLastSection(True)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.so_leitura = set(so_leitura)

    def preencher(self, linhas):
        self.blockSignals(True)
        self.setRowCount(len(linhas))
        for i, ln in enumerate(linhas):
            for j, v in enumerate(ln):
                if isinstance(v, QWidget):
                    self.setCellWidget(i, j, v)
                    continue
                it = QTableWidgetItem(str(v))
                if j in self.so_leitura:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.setItem(i, j, it)
        self.blockSignals(False)

    def texto(self, i, j) -> str:
        w = self.cellWidget(i, j)
        if isinstance(w, QComboBox):
            return w.currentText()
        it = self.item(i, j)
        return it.text() if it else ""

    def linhas_selecionadas(self) -> list[int]:
        return sorted({i.row() for i in self.selectedIndexes()})


def combo(itens, atual=None, ao_mudar=None) -> QComboBox:
    c = QComboBox()
    c.addItems(list(itens))
    if atual is not None:
        c.setCurrentText(str(atual))
    if ao_mudar:
        c.currentTextChanged.connect(ao_mudar)
    return c


def botao(txt, func) -> QPushButton:
    b = QPushButton(txt)
    b.clicked.connect(func)
    return b


class EditorModelo(QWidget):
    mudou = Signal()
    barra_escolhida = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.m = None
        v = QVBoxLayout(self)
        v.setContentsMargins(2, 2, 2, 2)
        self.abas = QTabWidget()
        self.abas.tabBar().setUsesScrollButtons(True)
        v.addWidget(self.abas)
        self._aba_nos()
        self._aba_barras()
        self._aba_secoes()
        self._aba_materiais()
        self._aba_cargas()
        from interface.areas_ui import AbaAreas
        self.aba_areas = AbaAreas(self)
        self._aba(self.aba_areas, "Áreas")
        self._aba_combos()
        self._aba_norma()
        self.setEnabled(False)

    # ---- comum -------------------------------------------------------------------------------------------------
    def definir_modelo(self, m):
        self.m = m
        self.setEnabled(m is not None)
        self.recarregar()

    def recarregar(self):
        if self.m is None:
            return
        for f in (self._carregar_nos, self._carregar_barras, self._carregar_secoes, self._carregar_materiais,
                  self._carregar_cargas, self.aba_areas.carregar, self._carregar_combos, self._carregar_norma):
            f()

    def _editou(self, recarregar=False):
        if recarregar:
            self.recarregar()
        self.mudou.emit()

    def _erro(self, e):
        QMessageBox.warning(self, "Modelo", str(e))
        self.recarregar()

    # ---- nós ---------------------------------------------------------------------------------------------------
    def _aba(self, w, titulo):
        """Aba com rolagem: o painel pode ficar estreito (antes a aba Combinações travava o painel em ~700 px)."""
        from PySide6.QtWidgets import QFrame, QScrollArea
        sa = QScrollArea()
        sa.setWidget(w)
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        self.abas.addTab(sa, titulo)

    def _aba_nos(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.t_nos = Tabela(["Nó", "X (mm)", "Y (mm)", "Z (mm)", "Apoio"], so_leitura=(0,))
        self.t_nos.horizontalHeader().setStretchLastSection(False)
        self.t_nos.cellChanged.connect(self._nos_editados)
        v.addWidget(self.t_nos)
        g = QHBoxLayout()
        self.e_xyz = [QLineEdit("0") for _ in range(3)]
        for rot, e in zip("XYZ", self.e_xyz):
            g.addWidget(QLabel(rot))
            g.addWidget(e)
        g.addWidget(botao("Adicionar nó", self._novo_no))
        v.addLayout(g)
        v.addWidget(botao("Remover nós selecionados (e as barras ligadas)", self._remover_nos))
        self._aba(w, "Nós")

    def _carregar_nos(self):
        linhas = []
        for j, p in sorted(self.m.juntas.items()):
            r = self.m.restricoes.get(j, (False,) * 6)
            nome = next((k for k, v in M.APOIOS.items() if v == tuple(r)), None)
            if nome is None:                                # restrição própria (ex.: garfo): mostra os graus presos
                nome = "Restrito: " + " ".join(g for g, x in zip(("U1", "U2", "U3", "R1", "R2", "R3"), r) if x)
            c = combo(list(M.APOIOS) + ([nome] if nome not in M.APOIOS else []), nome)
            c.currentTextChanged.connect(lambda t, j=j: self._apoio(j, t))
            linhas.append([j, fmt(p[0], 1), fmt(p[1], 1), fmt(p[2], 1), c])
        self.t_nos.preencher(linhas)

    def _nos_editados(self, i, k):
        try:
            j = int(self.t_nos.texto(i, 0))
            self.m.juntas[j][k - 1] = num(self.t_nos.texto(i, k))
            self._editou()
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _apoio(self, j, nome):
        if nome in M.APOIOS:
            M.definir_apoio(self.m, j, M.APOIOS[nome])
            self._editou()

    def _novo_no(self):
        try:
            M.adicionar_no(self.m, *(num(e.text()) for e in self.e_xyz))
            self._editou(True)
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _remover_nos(self):
        for i in self.t_nos.linhas_selecionadas():
            M.remover_no(self.m, int(self.t_nos.texto(i, 0)))
        self._editou(True)

    # ---- barras ------------------------------------------------------------------------------------------------
    def _aba_barras(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.t_barras = Tabela(["Barra", "Nó I", "Nó J", "Seção", "Rótula início", "Rótula fim", "Inserção",
                                "L (mm)"], so_leitura=(0, 7))
        self.t_barras.cellChanged.connect(self._barras_editadas)
        self.t_barras.itemSelectionChanged.connect(self._barra_sel)
        v.addWidget(self.t_barras)
        caixa = QGroupBox("Nova barra por coordenadas (cria os nós que faltarem)")
        g = QGridLayout(caixa)
        self.e_p1 = [QLineEdit("0") for _ in range(3)]
        self.e_p2 = [QLineEdit("0") for _ in range(3)]
        for c, rot in enumerate("XYZ"):
            g.addWidget(QLabel(f"{rot} (mm)"), 0, c + 1)
        g.addWidget(QLabel("Início"), 1, 0)
        g.addWidget(QLabel("Fim"), 2, 0)
        for c in range(3):
            g.addWidget(self.e_p1[c], 1, c + 1)
            g.addWidget(self.e_p2[c], 2, c + 1)
        self.cb_secao_nova = QComboBox()
        self.cb_secao_nova.setEditable(True)               # digitar parte do nome filtra (ex. "W200")
        self.cb_secao_nova.completer().setFilterMode(Qt.MatchContains)
        self.cb_secao_nova.completer().setCompletionMode(QCompleter.PopupCompletion)
        g.addWidget(QLabel("Seção"), 3, 0)
        g.addWidget(self.cb_secao_nova, 3, 1, 1, 2)
        g.addWidget(botao("Adicionar barra", self._nova_barra), 3, 3)
        v.addWidget(caixa)
        h = QHBoxLayout()
        self.sp_partes = QSpinBox()
        self.sp_partes.setRange(2, 50)
        h.addWidget(botao("Aplicar perfil às selecionadas", lambda: self.aplicar_perfil()))
        h.addWidget(botao("Remover selecionadas", self._remover_barras))
        h.addWidget(botao("Dividir selecionadas em", self._dividir))
        h.addWidget(self.sp_partes)
        h.addWidget(QLabel("partes"))
        v.addLayout(h)
        self._aba(w, "Barras")

    def _carregar_barras(self):
        secoes = list(self.m.secoes)
        linhas = []
        for f, b in sorted(self.m.barras.items()):
            L = float(np.linalg.norm(self.m.juntas[b["j"]] - self.m.juntas[b["i"]]))
            ri = next((k for k, v in ROTULAS.items() if tuple(x + "I" for x in v) == tuple(b["rel_i"])), "—")
            rj = next((k for k, v in ROTULAS.items() if tuple(x + "J" for x in v) == tuple(b["rel_j"])), "—")
            cs = combo(secoes, b["secao"], lambda t, f=f: self._barra_campo(f, "secao", t))
            ci = combo(ROTULAS, ri, lambda t, f=f: self._barra_campo(f, "rel_i", t))
            cj = combo(ROTULAS, rj, lambda t, f=f: self._barra_campo(f, "rel_j", t))
            ins = next((k for k, v in M.INSERCAO.items() if v == b.get("cardinal", 10)), str(b.get("cardinal")))
            cins = combo(list(M.INSERCAO) + ([ins] if ins not in M.INSERCAO else []), ins,
                         lambda t, f=f: self._barra_campo(f, "cardinal", t))
            linhas.append([f, b["i"], b["j"], cs, ci, cj, cins, fmt(L, 0)])
        self.t_barras.preencher(linhas)
        atual = self.cb_secao_nova.currentText()
        self.cb_secao_nova.clear()
        self.cb_secao_nova.addItems(secoes)               # primeiro as do modelo, depois o catálogo AISC inteiro
        if secoes:
            self.cb_secao_nova.insertSeparator(len(secoes))
        self.cb_secao_nova.addItems([p for p in sorted(M.catalogo(), key=self._ordem_perfil) if p not in secoes])
        self.cb_secao_nova.setCurrentText(atual if atual else (secoes[0] if secoes else "W150X29.8"))

    def _barra_campo(self, f, campo, valor):
        b = self.m.barras[f]
        if campo == "secao":
            b["secao"] = valor
        elif campo == "cardinal":
            if valor not in M.INSERCAO:
                return
            b["cardinal"] = M.INSERCAO[valor]
        elif campo == "rel_i":
            M.definir_rotulas(self.m, f, tuple(x + "I" for x in ROTULAS[valor]), b["rel_j"])
        else:
            M.definir_rotulas(self.m, f, b["rel_i"], tuple(x + "J" for x in ROTULAS[valor]))
        self._editou()

    def _barras_editadas(self, i, k):
        try:
            f = int(self.t_barras.texto(i, 0))
            n = int(num(self.t_barras.texto(i, k)))
            if n not in self.m.juntas:
                raise ValueError(f"nó {n} não existe")
            self.m.barras[f]["i" if k == 1 else "j"] = n
            self._editou(True)
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _barra_sel(self):
        sel = self.t_barras.linhas_selecionadas()
        if len(sel) == 1:
            self.barra_escolhida.emit(int(self.t_barras.texto(sel[0], 0)))

    def selecionar_barra(self, f):
        for i in range(self.t_barras.rowCount()):
            if self.t_barras.texto(i, 0) == str(f):
                self.t_barras.blockSignals(True)
                self.t_barras.selectRow(i)
                self.t_barras.blockSignals(False)
                break

    def _nova_barra(self):
        try:
            sec = self.cb_secao_nova.currentText().strip()
            if sec not in self.m.secoes:
                cat = {k.upper(): k for k in M.catalogo()}
                if sec.upper() not in cat:
                    raise ValueError(f"perfil '{sec}' não existe no modelo nem no catálogo AISC")
                sec = cat[sec.upper()]
                mat = "A36" if "A36" in self.m.materiais else next(iter(self.m.materiais))
                self.m.secoes[sec] = M.secao_catalogo(sec, mat)
                self.cb_secao_nova.setCurrentText(sec)
            i = M.adicionar_no(self.m, *(num(e.text()) for e in self.e_p1))
            j = M.adicionar_no(self.m, *(num(e.text()) for e in self.e_p2))
            M.adicionar_barra(self.m, i, j, sec)
            for a, b in zip(self.e_p1, self.e_p2):      # próxima barra começa onde esta acabou
                a.setText(b.text())
            self._editou(True)
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def aplicar_perfil(self, barras=None, secao: str | None = None) -> int:
        """Perfil escolhido em "Seção" (do modelo ou do catálogo) → todas as barras selecionadas na tabela."""
        sec = (secao or self.cb_secao_nova.currentText()).strip()
        if sec not in self.m.secoes:
            cat = {k.upper(): k for k in M.catalogo()}
            if sec.upper() not in cat:
                self._erro(f"perfil '{sec}' não existe no modelo nem no catálogo")
                return 0
            sec = cat[sec.upper()]
            self.m.secoes[sec] = M.secao_catalogo(sec, "A36" if "A36" in self.m.materiais else next(iter(self.m.materiais)))
        fs = barras if barras is not None else [int(self.t_barras.texto(i, 0)) for i in self.t_barras.linhas_selecionadas()]
        for f in fs:
            self.m.barras[f]["secao"] = sec
        self._editou(True)
        return len(fs)

    def _remover_barras(self):
        for i in self.t_barras.linhas_selecionadas():
            M.remover_barra(self.m, int(self.t_barras.texto(i, 0)))
        self._editou(True)

    def _dividir(self):
        for i in self.t_barras.linhas_selecionadas():
            M.dividir_barra(self.m, int(self.t_barras.texto(i, 0)), self.sp_partes.value())
        self._editou(True)

    # ---- seções ------------------------------------------------------------------------------------------------
    def _aba_secoes(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.t_secoes = Tabela(["Seção", "Forma", "Material", "d (mm)", "bf (mm)", "tf (mm)", "tw (mm)", "A (mm²)",
                                "I33 (mm⁴)", "I22 (mm⁴)"], so_leitura=(0, 1, 3, 4, 5, 6, 7, 8, 9))
        v.addWidget(self.t_secoes)
        c1 = QGroupBox("Do catálogo (AISC, Gerdau, DIN 1025, ArcelorMittal — perfis I, U e tubo redondo)")
        f1 = QHBoxLayout(c1)
        self.cb_perfil = QComboBox()
        self.cb_perfil.setEditable(True)
        self.cb_perfil.addItems(sorted(M.catalogo(), key=self._ordem_perfil))
        self.cb_perfil.completer().setFilterMode(Qt.MatchContains)
        self.cb_perfil.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.cb_perfil.setCurrentText("W150X29.8")
        self.cb_mat_cat = QComboBox()
        f1.addWidget(self.cb_perfil, 2)
        f1.addWidget(self.cb_mat_cat, 1)
        f1.addWidget(botao("Adicionar", self._secao_catalogo))
        v.addWidget(c1)
        c2 = QGroupBox("Paramétrica (sem raios de concordância)")
        g = QGridLayout(c2)
        self.e_sec_nome = QLineEdit("Perfil 1")
        self.cb_forma = combo(["I", "C", "Pipe"])
        self.cb_mat_par = QComboBox()
        self.e_dim = {k: QLineEdit(v) for k, v in (("d", "200"), ("bf", "100"), ("tf", "8"), ("tw", "6"))}
        g.addWidget(QLabel("Nome"), 0, 0)
        g.addWidget(self.e_sec_nome, 0, 1)
        g.addWidget(QLabel("Forma"), 0, 2)
        g.addWidget(self.cb_forma, 0, 3)
        g.addWidget(QLabel("Material"), 0, 4)
        g.addWidget(self.cb_mat_par, 0, 5)
        rot = {"d": "d / Ø (mm)", "bf": "bf (mm)", "tf": "tf (mm)", "tw": "tw / parede (mm)"}
        for c, (k, e) in enumerate(self.e_dim.items()):
            lin, col = (1, 2 * c) if c < 3 else (2, 0)
            g.addWidget(QLabel(rot[k]), lin, col)
            g.addWidget(e, lin, col + 1)
        g.addWidget(botao("Adicionar", self._secao_parametrica), 2, 5)
        v.addWidget(c2)
        v.addWidget(botao("Remover seções selecionadas (só as sem barra)", self._remover_secoes))
        self._aba(w, "Seções")

    @staticmethod
    def _ordem_perfil(nome):
        m = re.match(r"([A-Za-z]+)(\d+)", nome)
        return (m.group(1), int(m.group(2)), nome) if m else (nome, 0, nome)

    def _carregar_secoes(self):
        mats = list(self.m.materiais)
        linhas = []
        for nm, s in self.m.secoes.items():
            c = combo(mats, s.get("Material"), lambda t, nm=nm: self._mat_secao(nm, t))
            linhas.append([nm, s["Shape"], c, fmt(s.get("t3", 0), 1), fmt(s.get("t2", 0), 1), fmt(s.get("tf", 0), 2),
                           fmt(s.get("tw", 0), 2), fmt(s["Area"], 0), f"{s['I33']:.4g}", f"{s['I22']:.4g}"])
        self.t_secoes.preencher(linhas)
        for cb in (self.cb_mat_cat, self.cb_mat_par):
            atual = cb.currentText()
            cb.clear()
            cb.addItems(mats)
            if atual in mats:
                cb.setCurrentText(atual)

    def _mat_secao(self, nm, mat):
        self.m.secoes[nm]["Material"] = mat
        self._editou()

    def _secao_catalogo(self):
        p = self.cb_perfil.currentText().strip().upper().replace("PIPE", "Pipe")
        if p not in M.catalogo():
            return self._erro(f"perfil '{p}' não está no catálogo")
        self.m.secoes[p] = M.secao_catalogo(p, self.cb_mat_cat.currentText())
        self._editou(True)

    def _secao_parametrica(self):
        try:
            nm = self.e_sec_nome.text().strip()
            if not nm:
                raise ValueError("dê um nome à seção")
            d = {k: num(e.text()) for k, e in self.e_dim.items()}
            self.m.secoes[nm] = M.secao_parametrica(nm, self.cb_forma.currentText(), self.cb_mat_par.currentText(),
                                                    **d)
            self._editou(True)
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _remover_secoes(self):
        usadas = {b["secao"] for b in self.m.barras.values()}
        for i in self.t_secoes.linhas_selecionadas():
            nm = self.t_secoes.texto(i, 0)
            if nm in usadas:
                QMessageBox.information(self, "Seções", f"'{nm}' está em uso — troque a seção das barras antes.")
                continue
            self.m.secoes.pop(nm, None)
        self._editou(True)

    # ---- materiais ---------------------------------------------------------------------------------------------
    CAMPOS_MAT = [("E", 1.0), ("nu", 1.0), ("gama", 1e-6), ("Fy", 1.0), ("Fu", 1.0)]   # tela = interno / fator

    def _aba_materiais(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.t_mat = Tabela(["Material", "E (MPa)", "ν", "γ (kN/m³)", "Fy (MPa)", "Fu (MPa)"], so_leitura=(0,))
        self.t_mat.cellChanged.connect(self._mat_editado)
        v.addWidget(self.t_mat)
        h = QHBoxLayout()
        self.cb_mat_padrao = combo(M.MATERIAIS_PADRAO)
        h.addWidget(self.cb_mat_padrao)
        h.addWidget(botao("Adicionar da lista", self._mat_padrao))
        self.e_mat_nome = QLineEdit("Aço 1")
        h.addWidget(self.e_mat_nome)
        h.addWidget(botao("Novo (cópia do A36)", self._mat_novo))
        v.addLayout(h)
        self._aba(w, "Materiais")

    def _carregar_materiais(self):
        self.t_mat.preencher([[k] + [fmt(d.get(c, 0.0) / f, 4 if c in ("nu",) else 2) for c, f in self.CAMPOS_MAT]
                              for k, d in self.m.materiais.items()])

    def _mat_editado(self, i, k):
        try:
            c, f = self.CAMPOS_MAT[k - 1]
            self.m.materiais[self.t_mat.texto(i, 0)][c] = num(self.t_mat.texto(i, k)) * f
            self._editou()
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _mat_padrao(self):
        nm = self.cb_mat_padrao.currentText()
        self.m.materiais[nm] = dict(M.MATERIAIS_PADRAO[nm])
        self._editou(True)

    def _mat_novo(self):
        nm = self.e_mat_nome.text().strip()
        if nm:
            self.m.materiais[nm] = dict(M.MATERIAIS_PADRAO["A36"])
            self._editou(True)

    # ---- cargas ------------------------------------------------------------------------------------------------
    def _aba_cargas(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("Padrões de carga (multiplicador do peso próprio: 1 no padrão de carga permanente). "
                           "Tipo = Design Type do SAP2000 (Dead, Live, Wind…): é com ele que a aba Norma gera as "
                           "combinações de cada norma."))
        self.t_pad = Tabela(["Padrão", "Peso próprio ×", "Tipo"], so_leitura=(0,))
        self.t_pad.cellChanged.connect(self._pad_editado)
        self.t_pad.setMaximumHeight(120)
        v.addWidget(self.t_pad)
        h = QHBoxLayout()
        self.e_pad = QLineEdit("LIVE")
        h.addWidget(self.e_pad)
        h.addWidget(botao("Novo padrão", self._novo_padrao))
        h.addWidget(botao("Remover selecionado", self._remover_padrao))
        v.addLayout(h)
        v.addWidget(QLabel("Cargas nodais (eixos globais; gravidade = −Z)"))
        self.t_cn = Tabela(["Padrão", "Nó", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kN·m)", "My (kN·m)", "Mz (kN·m)"])
        self.t_cn.cellChanged.connect(lambda *_: self._cargas_editadas())
        v.addWidget(self.t_cn)
        h = QHBoxLayout()
        h.addWidget(botao("Nova carga nodal", lambda: self._nova_linha_carga(self.t_cn)))
        h.addWidget(botao("Colar do Excel", lambda: self.colar(self.t_cn)))
        h.addWidget(botao("Remover", lambda: self._remover_linhas(self.t_cn)))
        v.addLayout(h)
        v.addWidget(QLabel("Cargas distribuídas nas barras (Gravity = para baixo; a/b a partir do nó I; b vazio = L)"))
        self.t_cd = Tabela(["Padrão", "Barra", "Direção", "q início (kN/m)", "q fim (kN/m)", "a (mm)", "b (mm)"])
        self.t_cd.cellChanged.connect(lambda *_: self._cargas_editadas())
        v.addWidget(self.t_cd)
        h = QHBoxLayout()
        h.addWidget(botao("Nova carga distribuída", lambda: self._nova_linha_carga(self.t_cd)))
        h.addWidget(botao("Colar do Excel", lambda: self.colar(self.t_cd)))
        h.addWidget(botao("Remover", lambda: self._remover_linhas(self.t_cd)))
        v.addLayout(h)
        self._aba(w, "Cargas")

    def _combo_pad(self, atual):
        return combo(self.m.padroes, atual, lambda _: self._cargas_editadas())

    def _carregar_cargas(self):
        from nucleo.normas.combinacoes import TIPOS_SAP
        self.t_pad.preencher([[p.nome, fmt(p.peso_proprio),
                               combo(TIPOS_SAP, M.tipo_padrao(p), lambda t, nm=p.nome: self._tipo_padrao(nm, t))]
                              for p in self.m.padroes.values()])
        cn, cd = [], []
        for p in self.m.padroes.values():
            for j, F in p.nos:
                cn.append([self._combo_pad(p.nome), j] + [fmt(x / 1e3) for x in F[:3]] + [fmt(x / 1e6) for x in F[3:]])
            for c in p.barras:
                for a, b, qa, qb in c.trechos:
                    cd.append([self._combo_pad(p.nome), c.barra,
                               combo(DIRS, M.direcao_nome(c.direcao), lambda _: self._cargas_editadas()),
                               fmt(qa), fmt(qb), fmt(a, 1), fmt(b, 1)])
        self.t_cn.preencher(cn)
        self.t_cd.preencher(cd)

    def _cargas_editadas(self):
        """As tabelas são a fonte: refaz as cargas de todos os padrões a partir delas."""
        try:
            nos = {p: [] for p in self.m.padroes}
            barras = {p: [] for p in self.m.padroes}
            for i in range(self.t_cn.rowCount()):
                j = int(num(self.t_cn.texto(i, 1)))
                if j not in self.m.juntas:
                    raise ValueError(f"carga nodal: nó {j} não existe")
                F = [num(self.t_cn.texto(i, k)) * 1e3 for k in (2, 3, 4)] + \
                    [num(self.t_cn.texto(i, k)) * 1e6 for k in (5, 6, 7)]
                nos[self.t_cn.texto(i, 0)].append((j, np.array(F)))
            for i in range(self.t_cd.rowCount()):
                f = int(num(self.t_cd.texto(i, 1)))
                if f not in self.m.barras:
                    raise ValueError(f"carga distribuída: barra {f} não existe")
                b = self.m.barras[f]
                L = float(np.linalg.norm(self.m.juntas[b["j"]] - self.m.juntas[b["i"]]))
                a = num(self.t_cd.texto(i, 5))
                bb = num(self.t_cd.texto(i, 6)) if self.t_cd.texto(i, 6).strip() else L
                qa = num(self.t_cd.texto(i, 3))
                qb = num(self.t_cd.texto(i, 4)) if self.t_cd.texto(i, 4).strip() else qa
                if not 0 <= a < bb <= L + 1e-6:
                    raise ValueError(f"carga distribuída na barra {f}: trecho {a}–{bb} fora de 0–{L:.0f} mm")
                barras[self.t_cd.texto(i, 0)].append(CargaBarra(f, DIRECOES[self.t_cd.texto(i, 2)],
                                                                [(a, bb, qa, qb)]))
        except Exception as e:  # noqa: BLE001
            return self._erro(e)
        for p in self.m.padroes.values():
            p.nos, p.barras = nos[p.nome], barras[p.nome]
        self._editou()

    def _nova_linha_carga(self, t):
        if not self.m.padroes:
            return
        pad = next(iter(self.m.padroes))
        if t is self.t_cn:
            j = next(iter(sorted(self.m.juntas)), None)
            if j is None:
                return self._erro("crie um nó antes")
            self.m.padroes[pad].nos.append((j, np.zeros(6)))
        else:
            f = next(iter(sorted(self.m.barras)), None)
            if f is None:
                return self._erro("crie uma barra antes")
            M.carga_distribuida(self.m, pad, f, "Gravity", 0.0)
        self._editou(True)

    def colar(self, t, texto: str | None = None) -> int:
        """Linhas copiadas do Excel (colunas na ordem da tabela, separadas por tabulação ou ';') → cargas novas."""
        from PySide6.QtWidgets import QApplication
        texto = QApplication.clipboard().text() if texto is None else texto
        novas = []
        try:
            for n, ln in enumerate(l for l in texto.splitlines() if l.strip()):
                c = [x.strip() for x in re.split(r"	|;", ln)]
                if c[0] not in self.m.padroes:
                    if n == 0:                                 # cabeçalho copiado junto
                        continue
                    raise ValueError(f"linha {n + 1}: padrão '{c[0]}' não existe (crie na tabela de padrões)")
                if t is self.t_cn:
                    j = int(num(c[1]))
                    if j not in self.m.juntas:
                        raise ValueError(f"linha {n + 1}: nó {j} não existe")
                    F = [num(x) for x in (c[2:8] + [""] * 6)[:6]]
                    novas.append(lambda c0=c[0], j=j, F=F: self.m.padroes[c0].nos.append(
                        (j, np.array([v * 1e3 for v in F[:3]] + [v * 1e6 for v in F[3:]]))))
                else:
                    f = int(num(c[1]))
                    if f not in self.m.barras:
                        raise ValueError(f"linha {n + 1}: barra {f} não existe")
                    d = c[2] if c[2] in DIRS else "Gravity"
                    qa = num(c[3])
                    qb = num(c[4]) if len(c) > 4 and c[4] else qa
                    a = num(c[5]) if len(c) > 5 and c[5] else 0.0
                    b = num(c[6]) if len(c) > 6 and c[6] else None
                    novas.append(lambda c0=c[0], f=f, d=d, qa=qa, qb=qb, a=a, b=b:
                                 M.carga_distribuida(self.m, c0, f, d, qa, qb, a, b))
        except Exception as e:  # noqa: BLE001
            self._erro(e)
            return 0
        try:
            for fn in novas:
                fn()
        except Exception as e:  # noqa: BLE001
            self._erro(e)
        self._editou(True)
        return len(novas)

    def _remover_linhas(self, t):
        for i in reversed(t.linhas_selecionadas()):
            t.removeRow(i)
        self._cargas_editadas()
        self.recarregar()

    def _pad_editado(self, i, k):
        try:
            self.m.padroes[self.t_pad.texto(i, 0)].peso_proprio = num(self.t_pad.texto(i, 1))
            self._editou()
        except Exception as e:  # noqa: BLE001
            self._erro(e)

    def _tipo_padrao(self, nm, tipo):
        self.m.padroes[nm].tipo = tipo
        self._editou()

    def _novo_padrao(self):
        nm = self.e_pad.text().strip().replace(" ", "_")
        if nm and nm not in self.m.padroes:
            self.m.padroes[nm] = Padrao(nm)
            self._editou(True)

    def _remover_padrao(self):
        for i in self.t_pad.linhas_selecionadas():
            nm = self.t_pad.texto(i, 0)
            usado = [c for c, d in self.m.combos.items() if any(k == nm for k, _ in d["casos"])]
            if usado:
                QMessageBox.information(self, "Padrões", f"'{nm}' está nas combinações {', '.join(usado)}.")
                continue
            self.m.padroes.pop(nm)
        self._editou(True)

    # ---- combinações -------------------------------------------------------------------------------------------
    def _aba_combos(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel("Combinações: escreva os fatores, ex. '1,2 DEAD + 1,6 LIVE'. 'Verificar aço' = entra na "
                           "verificação AISC (combinação de resistência)."))
        self.t_comb = Tabela(["Combinação", "Verificar aço", "Fatores"])
        self.t_comb.cellChanged.connect(lambda *_: self._combos_editados())
        v.addWidget(self.t_comb)
        h = QHBoxLayout()
        self.e_comb = QLineEdit("C1")
        h.addWidget(self.e_comb)
        bt = botao("Nova combinação… (escolher cargas e fatores)",
                   lambda: getattr(self.window(), "nova_combinacao", lambda *a: None)())
        h.addWidget(bt)
        h.addWidget(botao("Nova (todos os padrões × 1)", self._nova_combo))
        h.addWidget(botao("Remover selecionadas", self._remover_combos))
        v.addLayout(h)
        self._aba(w, "Combinações")

    def _carregar_combos(self):
        self.t_comb.preencher([[c, combo(["Sim", "Não"], "Sim" if d.get("aco") == "Strength" else "Não",
                                         lambda _: self._combos_editados()), escrever_fatores(d["casos"])]
                               for c, d in self.m.combos.items()])

    def _combos_editados(self):
        try:
            novo = {}
            for i in range(self.t_comb.rowCount()):
                nm = self.t_comb.texto(i, 0).strip()
                casos = ler_fatores(self.t_comb.texto(i, 2))
                for c, _ in casos:
                    if c not in self.m.padroes and c not in self.m.combos:
                        raise ValueError(f"combinação {nm}: '{c}' não é padrão de carga")
                velho = self.m.combos.get(nm, {})
                novo[nm] = {"tipo": velho.get("tipo") or "Linear Add",
                            "aco": "Strength" if self.t_comb.texto(i, 1) == "Sim" else None, "casos": casos}
        except Exception as e:  # noqa: BLE001
            return self._erro(e)
        self.m.combos = novo
        self._editou()

    def _nova_combo(self):
        nm = self.e_comb.text().strip()
        if nm and nm not in self.m.combos:
            self.m.combos[nm] = {"tipo": "Linear Add", "aco": "Strength",
                                 "casos": [(p, 1.0) for p in self.m.padroes]}
            self._editou(True)

    def _remover_combos(self):
        for i in self.t_comb.linhas_selecionadas():
            self.m.combos.pop(self.t_comb.texto(i, 0), None)
        self._editou(True)

    # ---- norma -------------------------------------------------------------------------------------------------
    def _aba_norma(self):
        from nucleo.normas import NORMAS
        w = QWidget()
        f = QFormLayout(w)
        self.cb_norma = combo(list(NORMAS), ao_mudar=self._norma_mudou)
        self.cb_norma.setToolTip("Norma usada em 'Verificar' (F6) para todas as barras")
        f.addRow("Norma de aço", self.cb_norma)
        self.cb_metodo = combo(["ASD", "LRFD"], ao_mudar=self._metodo)
        f.addRow("Método / coeficientes", self.cb_metodo)
        self.cb_anal = combo(["Direct Analysis", "Effective Length", "Limited 1st Order"], ao_mudar=self._metodo)
        f.addRow("Método de análise (registro)", self.cb_anal)
        self.e_combos13 = QLineEdit()
        self.e_combos13.setPlaceholderText("ex.: C5; C6  (combinações com vento/onda de projeto)")
        self.e_combos13.setToolTip("Tensões admissíveis × 4/3 nessas combinações — AISC ASD 89 A5.2 / API RP 2A 6.1.2")
        self.e_combos13.editingFinished.connect(self._metodo)
        f.addRow("Acréscimo de 1/3 em", self.e_combos13)
        self.e_cm = QLineEdit("0,85")
        self.e_cm.setToolTip("Cm das equações H1-1 (ASD 89) e 6.20 (API): 0,85 = caso a)")
        self.e_cm.editingFinished.connect(self._metodo)
        f.addRow("Cm (ASD / API)", self.e_cm)
        self.lb_nota_norma = QLabel()
        self.lb_nota_norma.setWordWrap(True)
        f.addRow(self.lb_nota_norma)
        # parâmetros do gerador de combinações (mudam com a norma) + botão
        self.w_par = QWidget()
        self.f_par = QFormLayout(self.w_par)
        self.f_par.setContentsMargins(0, 0, 0, 0)
        self.cb_par: dict = {}
        f.addRow(self.w_par)
        self.bt_gerar = botao("Gerar combinações da norma", self._gerar_combos)
        self.bt_gerar.setToolTip("Cria as combinações da norma a partir do Tipo de cada padrão (aba Cargas) e deixa "
                                 "só elas marcadas para 'Verificar aço'")
        f.addRow(self.bt_gerar)
        self.bt_sugestao = botao("Sugestão (ver antes de criar)…", self._sugestao_combos)
        self.bt_sugestao.setToolTip("Mostra como ficariam as combinações da norma com os carregamentos do modelo e "
                                    "cria só as que você marcar")
        f.addRow(self.bt_sugestao)
        self.lb_preset = QLabel()
        self.lb_preset.setWordWrap(True)
        self.lb_preset.setStyleSheet("color: #555")
        f.addRow(self.lb_preset)
        nota = QLabel("Barras de perfil I, U e tubo circular; K = 1 e comprimento destravado = comprimento da barra. "
                      "São usadas as combinações marcadas 'Verificar aço' na aba Combinações.")
        nota.setWordWrap(True)
        f.addRow(nota)
        self._aba(w, "Norma")

    def _carregar_norma(self):
        from nucleo.normas import NORMAS, metodo_do_modelo, norma_do_modelo
        n = norma_do_modelo(self.m)
        v = self.m.verificacao
        for w in (self.cb_norma, self.cb_metodo, self.cb_anal, self.e_combos13, self.e_cm):
            w.blockSignals(True)
        self.cb_norma.setCurrentText(n)
        self.cb_metodo.clear()
        self.cb_metodo.addItems(NORMAS[n]["metodos"])
        self.cb_metodo.setCurrentText(metodo_do_modelo(self.m))
        self.cb_anal.setCurrentText(str(self.m.preferencias_aco.get("AnalMethod", "Direct Analysis")))
        self.e_combos13.setText(str(v.get("Combos13", "")))
        self.e_cm.setText(str(v.get("Cm", "0,85")).replace(".", ","))
        for w in (self.cb_norma, self.cb_metodo, self.cb_anal, self.e_combos13, self.e_cm):
            w.blockSignals(False)
        aisc = n.startswith("AISC 360")
        self.cb_anal.setEnabled(aisc)
        tensoes = n in ("AISC ASD 1989", "API RP 2A-WSD")
        self.e_combos13.setEnabled(tensoes)
        self.e_cm.setEnabled(tensoes)
        self.lb_nota_norma.setText(f"<b>{NORMAS[n]['titulo']}</b> — {NORMAS[n]['nota']}")
        self._montar_parametros(n)

    def _montar_parametros(self, n):
        from nucleo.normas import NORMAS, PARAMETROS_ROTULO, parametros_do_modelo
        while self.f_par.rowCount():
            self.f_par.removeRow(0)
        self.cb_par = {}
        atuais = parametros_do_modelo(self.m, n)
        for k, ops in NORMAS[n]["parametros"].items():
            cb = QComboBox()
            for rot, val in ops.items():
                cb.addItem(rot, val)
            cb.setCurrentIndex(list(ops.values()).index(atuais[k]))
            cb.currentIndexChanged.connect(lambda _, k=k, cb=cb: self._parametro(k, cb.currentData()))
            self.cb_par[k] = cb
            self.f_par.addRow(PARAMETROS_ROTULO.get(k, k), cb)
        tem = NORMAS[n]["gerar"](self.m.padroes if self.m else {}).combos if self.m else []
        self.bt_gerar.setEnabled(bool(tem))

    def _parametro(self, k, valor):
        self.m.verificacao["P_" + k] = valor
        self._editou()

    def _norma_mudou(self, nome):
        """Escolher a norma já preenche o que ela define: método, Cm, acréscimo de 1/3 nas combinações com carga
        ambiental (ASD 89 / API), método de análise (AISC 360: análise direta, cap. C)."""
        from nucleo.normas import NORMAS, combos_13_automaticas
        e = NORMAS[nome]
        v = self.m.verificacao
        v["Norma"] = nome
        v.pop("Metodo", None)
        feito = [f"método {e['metodos'][0]}"]
        if e["tensoes"]:
            v["Cm"] = v.get("Cm") or "0.85"
            v["Combos13"] = combos_13_automaticas(self.m)
            feito.append(f"Cm {str(v['Cm']).replace('.', ',')}")
            feito.append("1/3 em: " + (v["Combos13"] or "nenhuma combinação com vento/onda/sismo"))
        if e["analise"]:
            self.m.preferencias_aco["AnalMethod"] = e["analise"]
            feito.append(f"análise {e['analise']}")
        self._carregar_norma()
        self._metodo()
        g = e["gerar"](self.m.padroes)
        feito.append(f"{len(g.combos)} combinações prontas para gerar" if g.combos else "sem gerador de combinações")
        self.lb_preset.setText("Preenchido pela norma: " + "; ".join(feito) + "." +
                               ("<br>" + "<br>".join(g.avisos) if g.avisos else ""))

    def _sugestao_combos(self, preencher=None):
        from interface.sugestao_combos_ui import DialogoSugestao
        if not self.m.padroes:
            QMessageBox.information(self, "Combinações", "Crie antes os padrões de carga (aba Cargas).")
            return []
        d = DialogoSugestao(self, self.m)
        ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return []
        nomes = d.criar()
        self._editou(True)
        self.lb_preset.setText(f"{len(nomes)} combinação(ões) da sugestão ({d.norma()}) criadas e marcadas para "
                               "verificação: " + ", ".join(nomes))
        return nomes

    def _gerar_combos(self):
        from nucleo.comparacao import aplicar_combinacoes
        from nucleo.normas import gerar_combinacoes, norma_do_modelo, parametros_do_modelo
        n = norma_do_modelo(self.m)
        g = gerar_combinacoes(n, self.m.padroes, **parametros_do_modelo(self.m, n))
        if not g.combos:
            QMessageBox.information(self, "Combinações", chr(10).join(g.avisos) or "Nada a gerar.")
            return []
        nomes = aplicar_combinacoes(self.m, g, marcar=True)
        self._editou(True)
        linhas = [f"{c.nome}: {escrever_fatores(c.casos)}" + ("  (+1/3)" if c.mais_um_terco else "") +
                  (f" — {c.descricao}" if c.descricao else "") for c in g.combos]
        self.lb_preset.setText(f"{len(nomes)} combinações {n} criadas e marcadas para verificação (as outras foram "
                               "desmarcadas):<br>" + "<br>".join(linhas[:20]) + ("<br>…" if len(linhas) > 20 else "") +
                               ("<br>" + "<br>".join(g.avisos) if g.avisos else ""))
        return nomes

    def _metodo(self, _=None):
        n = self.cb_norma.currentText()
        if n.startswith("AISC 360"):
            self.m.preferencias_aco["Provision"] = self.cb_metodo.currentText()
            self.m.preferencias_aco["AnalMethod"] = self.cb_anal.currentText()
        else:
            self.m.verificacao["Metodo"] = self.cb_metodo.currentText()
        self.m.verificacao["Norma"] = n
        self.m.verificacao["Combos13"] = self.e_combos13.text().strip()
        self.m.verificacao["Cm"] = self.e_cm.text().strip().replace(",", ".") or "0.85"
        self._editou()
