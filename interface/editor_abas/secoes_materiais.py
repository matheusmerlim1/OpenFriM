"""Abas Seções e Materiais do editor do modelo."""
from __future__ import annotations
import re
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QCompleter, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QVBoxLayout, QWidget)
from nucleo import modelador as M
from interface.editor_abas.util import Tabela, botao, combo, fmt, num


class SecoesMateriaisMixin:
    """Abas Seções e Materiais do editor do modelo. (parte de EditorModelo)."""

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
