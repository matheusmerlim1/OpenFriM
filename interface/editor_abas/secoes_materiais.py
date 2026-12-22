"""Abas Seções e Materiais do editor do modelo: tabelas só de consulta à direita; incluir/remover no painel de
edição da esquerda (interface/editor_abas/edicao.py, 22/dez)."""
from __future__ import annotations
import re
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QCompleter, QFormLayout, QGridLayout, QGroupBox, QLabel, QLineEdit,
    QMessageBox, QVBoxLayout, QWidget)
from nucleo import modelador as M
from interface.editor_abas.util import ComboPreguicoso, Tabela, botao, combo, fmt, num


class SecoesMateriaisMixin:
    """Abas Seções e Materiais do editor do modelo. (parte de EditorModelo)."""

    # ---- seções ------------------------------------------------------------------------------------------------
    def _aba_secoes(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.t_secoes = Tabela(["Seção", "Forma", "Material", "d (mm)", "bf (mm)", "tf (mm)", "tw (mm)", "A (mm²)",
                                "I33 (mm⁴)", "I22 (mm⁴)"], consulta=True)
        v.addWidget(self.t_secoes)
        self._consulta(v, "Seções", [self.t_secoes])
        v = self._form("Seções")
        c1 = QGroupBox("Do catálogo")
        c1.setToolTip("AISC, Gerdau, DIN 1025, ArcelorMittal — perfis I, U e tubo redondo")
        f1 = QGridLayout(c1)
        self.cb_perfil = ComboPreguicoso(lambda cb: cb.addItems(sorted(M.catalogo(), key=self._ordem_perfil)))   # lista ao usar
        self.cb_perfil.completer().setFilterMode(Qt.MatchContains)
        self.cb_perfil.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.cb_perfil.setCurrentText("W150X29.8")
        self.cb_mat_cat = QComboBox()
        f1.addWidget(QLabel("Perfil"), 0, 0)
        f1.addWidget(self.cb_perfil, 0, 1)
        f1.addWidget(QLabel("Material"), 1, 0)
        f1.addWidget(self.cb_mat_cat, 1, 1)
        f1.addWidget(botao("Adicionar", self._secao_catalogo), 2, 0, 1, 2)
        f1.setColumnStretch(1, 1)
        v.addWidget(c1)
        c2 = QGroupBox("Paramétrica")
        c2.setToolTip("Perfil I, U ou tubo pelas dimensões (sem raios de concordância)")
        g = QFormLayout(c2)
        self.e_sec_nome = QLineEdit("Perfil 1")
        self.cb_forma = combo(["I", "C", "Pipe"])
        self.cb_mat_par = QComboBox()
        self.e_dim = {k: QLineEdit(v) for k, v in (("d", "200"), ("bf", "100"), ("tf", "8"), ("tw", "6"))}
        g.addRow("Nome", self.e_sec_nome)
        g.addRow("Forma", self.cb_forma)
        g.addRow("Material", self.cb_mat_par)
        rot = {"d": "d / Ø (mm)", "bf": "bf (mm)", "tf": "tf (mm)", "tw": "tw / parede (mm)"}
        for k, e in self.e_dim.items():
            g.addRow(rot[k], e)
        g.addRow(botao("Adicionar", self._secao_parametrica))
        v.addWidget(c2)
        bt = botao("Remover as seções selecionadas", self._remover_secoes)
        bt.setToolTip("Remove as seções selecionadas na tabela Seções (à direita) — só as que não estão em barra")
        v.addWidget(bt)
        self._aba(w, "Seções")

    @staticmethod
    def _ordem_perfil(nome):
        m = re.match(r"([A-Za-z]+)(\d+)", nome)
        return (m.group(1), int(m.group(2)), nome) if m else (nome, 0, nome)

    def _carregar_secoes(self):
        mats = list(self.m.materiais)
        linhas = []
        for nm, s in self.m.secoes.items():
            linhas.append([nm, s["Shape"], s.get("Material", ""), fmt(s.get("t3", 0), 1), fmt(s.get("t2", 0), 1),
                           fmt(s.get("tf", 0), 2), fmt(s.get("tw", 0), 2),
                           fmt(s["Area"], 0), f"{s['I33']:.4g}", f"{s['I22']:.4g}"])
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
        self.t_mat = Tabela(["Material", "E (MPa)", "ν", "γ (kN/m³)", "Fy (MPa)", "Fu (MPa)"], consulta=True)
        v.addWidget(self.t_mat)
        self._consulta(v, "Materiais", [self.t_mat])
        f = self._form("Materiais")
        caixa = QGroupBox("Novo material")
        g = QGridLayout(caixa)
        self.cb_mat_padrao = combo(M.MATERIAIS_PADRAO)
        g.addWidget(self.cb_mat_padrao, 0, 0)
        g.addWidget(botao("Adicionar da lista", self._mat_padrao), 0, 1)
        self.e_mat_nome = QLineEdit("Aço 1")
        g.addWidget(self.e_mat_nome, 1, 0)
        bt = botao("Novo (cópia do A36)", self._mat_novo)
        bt.setToolTip("Material novo com o nome ao lado e as propriedades do A36 (edite depois: duplo clique na "
                      "tabela Materiais)")
        g.addWidget(bt, 1, 1)
        f.addWidget(caixa)
        self._aba(w, "Materiais")

    def _carregar_materiais(self):
        self.t_mat.preencher([[k] + [fmt(d.get(c, 0.0) / f, 4 if c in ("nu",) else 2) for c, f in self.CAMPOS_MAT]
                              for k, d in self.m.materiais.items()])

    def _mat_padrao(self):
        nm = self.cb_mat_padrao.currentText()
        self.m.materiais[nm] = dict(M.MATERIAIS_PADRAO[nm])
        self._editou(True)

    def _mat_novo(self):
        nm = self.e_mat_nome.text().strip()
        if nm:
            self.m.materiais[nm] = dict(M.MATERIAIS_PADRAO["A36"])
            self._editou(True)
