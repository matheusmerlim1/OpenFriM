"""Aba "Áreas" do painel Modelo (como Define › Area Sections + Draw › Area + Assign › Area Loads do SAP2000):
seções de área (só carga / diafragma rígido / corpo rígido / membrana / placa / casca), áreas por nós ou nos painéis
fechados entre barras, cargas de área (kN/m²) e tamanho da malha das cascas. As tabelas são só de consulta (22/dez);
os comandos vão para o painel de edição Áreas da esquerda (interface/editor_abas/edicao.py, edicao_areas.py)."""
from __future__ import annotations

import re

import numpy as np
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLineEdit, QVBoxLayout,
                               QWidget)

from nucleo import areas as AR
from nucleo import modelador as M

DISTRIB = {"Duas direções": "Two way", "Uma direção": "One way"}


def lista_ids(txt: str, todos) -> list[int]:
    """'1, 3-5, 8' → [1, 3, 4, 5, 8]; 'todas' / vazio → todos."""
    txt = (txt or "").strip().lower()
    if txt in ("", "todas", "todos", "*"):
        return sorted(todos)
    out = []
    for parte in re.split(r"[,; ]+", txt):
        if not parte:
            continue
        if "-" in parte[1:]:
            a, b = parte.split("-", 1)
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(parte))
    return out


class AbaAreas(QWidget):
    """Tabelas (só consulta, 22/dez) à direita; os comandos de incluir/remover ficam em self.form, que vai para o
    painel de edição Áreas da esquerda (interface/editor_abas/edicao.py)."""

    def __init__(self, editor):
        super().__init__()
        from interface.editor import Tabela, botao
        self.ed = editor
        v = QVBoxLayout(self)
        self.form = QWidget(self)               # filho escondido: sem pai sobrevivia à janela (tempo r44)
        self.form.hide()
        fv = QVBoxLayout(self.form)
        fv.setContentsMargins(0, 0, 0, 0)
        # ---- seções de área
        g = QGroupBox("Seções de área (o que a área faz na análise)")
        gv = QVBoxLayout(g)
        self.t_sec = Tabela(["Nome", "Tipo", "Material", "Espessura (mm)", "Distribuição da carga"], consulta=True)
        gv.addWidget(self.t_sec)
        v.addWidget(g)
        g = QGroupBox("Nova seção de área")
        f = QFormLayout(g)
        self.e_nome = QLineEdit()
        self.e_nome.setPlaceholderText("nome (vazio = automático)")
        self.cb_tipo = QComboBox()
        for k, t in AR.TIPOS.items():
            self.cb_tipo.addItem(t, k)
        self.cb_tipo.setToolTip("Só carga = seção None do SAP2000 (sem rigidez; manda a carga às vigas)\n"
                                "Diafragma rígido = nós rígidos no plano da área (laje), livres fora dele\n"
                                "Corpo rígido = nós andam juntos nos 6 GDL\n"
                                "Membrana / Placa / Casca = elemento com espessura: rigidez e tensões")
        self.sp_t = QDoubleSpinBox()
        self.sp_t.setRange(0, 5000)
        self.sp_t.setDecimals(1)
        self.sp_t.setSuffix(" mm")
        self.sp_t.setValue(10.0)
        f.addRow("Nome", self.e_nome)
        f.addRow("Tipo", self.cb_tipo)
        f.addRow("Espessura", self.sp_t)
        f.addRow(botao("Nova seção", self._nova_secao))
        b = botao("Remover a seção selecionada", self._remover_secao)
        b.setToolTip("Remove as seções de área selecionadas na tabela (à direita), se nenhuma área as usa")
        f.addRow(b)
        fv.addWidget(g)
        # ---- áreas
        g = QGroupBox("Áreas")
        gv = QVBoxLayout(g)
        self.t_areas = Tabela(["Área", "Nós (contorno)", "Seção", "Tipo", "A (m²)"], consulta=True)
        gv.addWidget(self.t_areas)
        v.addWidget(g)
        g = QGroupBox("Nova área")
        f = QFormLayout(g)
        self.e_nos = QLineEdit()
        self.e_nos.setPlaceholderText("ex. 1, 2, 6, 5")
        self.e_nos.setToolTip("Nós do contorno, na ordem (3 ou 4)")
        self.cb_sec_area = QComboBox()
        f.addRow("Nós", self.e_nos)
        f.addRow("Seção", self.cb_sec_area)
        f.addRow(botao("Adicionar área", self._nova_area))
        b = botao("Criar nos painéis fechados", self._paineis)
        b.setToolTip("Procura contornos de 3 ou 4 barras planos e sem nó por dentro e cria uma área em cada um: "
                     "entre as barras selecionadas na aba Barras (qualquer plano) ou, sem seleção, os pisos "
                     "(painéis horizontais entre vigas)")
        f.addRow(b)
        b = botao("Remover as áreas selecionadas", self._remover_areas)
        b.setToolTip("Remove as áreas selecionadas na tabela Áreas (à direita)")
        f.addRow(b)
        self.sp_malha = QDoubleSpinBox()
        self.sp_malha.setRange(10, 1e5)
        self.sp_malha.setDecimals(0)
        self.sp_malha.setSuffix(" mm")
        self.sp_malha.setToolTip("Lado máximo dos elementos de casca (como o Auto Mesh do SAP2000)")
        self.sp_malha.editingFinished.connect(self._malha)
        f.addRow("Malha das cascas", self.sp_malha)
        fv.addWidget(g)
        # ---- cargas de área
        g = QGroupBox("Cargas de área")
        gv = QVBoxLayout(g)
        self.t_cargas = Tabela(["Padrão", "Área", "Direção", "q (kN/m²)"], consulta=True)
        gv.addWidget(self.t_cargas)
        v.addWidget(g)
        g = QGroupBox("Nova carga de área")
        fl = QFormLayout(g)
        self.cb_pad = QComboBox()
        self.e_areas_carga = QLineEdit()
        self.e_areas_carga.setPlaceholderText("todas, ou 1, 3-5")
        self.cb_dir = QComboBox()
        self.cb_dir.addItems(AR.OPCOES_DIRECAO)
        self.sp_q = QDoubleSpinBox()
        self.sp_q.setRange(-1e4, 1e4)
        self.sp_q.setDecimals(3)
        self.sp_q.setSuffix(" kN/m²")
        self.sp_q.setValue(2.0)
        fl.addRow("Padrão", self.cb_pad)
        fl.addRow("Áreas", self.e_areas_carga)
        fl.addRow("Direção", self.cb_dir)
        fl.addRow("q", self.sp_q)
        fl.addRow(botao("Adicionar carga", self._nova_carga))
        b = botao("Remover as cargas selecionadas", self._remover_cargas)
        b.setToolTip("Remove as cargas de área selecionadas na tabela (à direita)")
        fl.addRow(b)
        fv.addWidget(g)
        self._cargas_idx = []
        editor.forms["Áreas"] = self.form
        editor._consulta(v, "Áreas", [self.t_sec, self.t_areas, self.t_cargas])

    @property
    def m(self):
        return self.ed.m

    # ---- carregar --------------------------------------------------------------------------------------------------
    def carregar(self):
        from interface.editor import fmt
        m = self.m
        lin = []
        for nm, s in m.secoes_area.items():
            dist = next((k for k, v in DISTRIB.items() if v == s.get("distribuicao", "Two way")), "")
            lin.append([nm, AR.TIPOS.get(s["tipo"], s["tipo"]), s.get("Material") or "—",
                        fmt(s.get("espessura", 0.0), 1), dist])
        self.t_sec.preencher(lin)
        secs = list(m.secoes_area)
        lin = []
        for k, a in sorted(m.areas.items()):
            tipo = AR.TIPOS.get((m.secoes_area.get(a["secao"]) or {}).get("tipo", ""), "?")
            lin.append([k, ", ".join(str(j) for j in a["nos"]), a["secao"], tipo,
                        fmt(AR.area_poligono(AR.cantos(m, k)) / 1e6, 3)])
        self.t_areas.preencher(lin)
        atual = self.cb_sec_area.currentText()
        self.cb_sec_area.clear()
        self.cb_sec_area.addItems(secs)
        if atual in secs:
            self.cb_sec_area.setCurrentText(atual)
        self.sp_malha.setValue(float(m.malha_area))
        p_atual = self.cb_pad.currentText()
        self.cb_pad.clear()
        self.cb_pad.addItems(list(m.padroes))
        if p_atual in m.padroes:
            self.cb_pad.setCurrentText(p_atual)
        lin, self._cargas_idx = [], []
        for nome, p in m.padroes.items():
            for i, c in enumerate(getattr(p, "areas", [])):
                d = next((k for k, v in AR.DIRECOES.items() if np.allclose(v, c.direcao)),
                         "(" + ", ".join(f"{x:.2f}" for x in c.direcao) + ")")
                lin.append([nome, c.area, d, fmt(c.q * 1e3, 3)])
                self._cargas_idx.append((nome, i))
        self.t_cargas.preencher(lin)

    # ---- seções ----------------------------------------------------------------------------------------------------
    def _nova_secao(self):
        tipo = self.cb_tipo.currentData()
        nome = self.e_nome.text().strip() or f"{tipo.upper()}{len(self.m.secoes_area) + 1}"
        try:
            M.definir_secao_area(self.m, nome, tipo, "", self.sp_t.value() if tipo in AR.COM_RIGIDEZ else 0.0)
        except ValueError as e:
            self.ed._erro(e)
            return
        self.e_nome.clear()
        self.cb_sec_area.setCurrentText(nome)
        self.ed._editou(True)
        self.cb_sec_area.setCurrentText(nome)

    def _remover_secao(self):
        for i in reversed(self.t_sec.linhas_selecionadas()):
            nm = self.t_sec.texto(i, 0)
            if any(a["secao"] == nm for a in self.m.areas.values()):
                self.ed._erro(ValueError(f"seção {nm} em uso por área"))
                return
            self.m.secoes_area.pop(nm, None)
        self.ed._editou(True)

    # ---- áreas -----------------------------------------------------------------------------------------------------
    def _secao_ou_nova(self) -> str:
        nm = self.cb_sec_area.currentText()
        if nm in self.m.secoes_area:
            return nm
        nm = "LAJE"
        if nm not in self.m.secoes_area:
            M.definir_secao_area(self.m, nm, "carga")
        return nm

    def _nova_area(self):
        try:
            nos = lista_ids(self.e_nos.text(), [])
            M.adicionar_area(self.m, nos, self._secao_ou_nova())
        except Exception as e:  # noqa: BLE001
            self.ed._erro(e)
            return
        self.e_nos.clear()
        self.ed._editou(True)

    def criar_paineis(self, barras=None) -> list[int]:
        """Sem barras escolhidas: só painéis horizontais (pisos); com barras: qualquer plano entre elas."""
        sec = self._secao_ou_nova()
        achados = M.paineis_fechados(self.m, barras, normal=None if barras else (0, 0, 1))
        novas = [M.adicionar_area(self.m, c, sec) for c in achados]
        if novas:
            self.ed._editou(True)
        return novas

    def _paineis(self):
        sel = [int(self.ed.t_barras.texto(i, 0)) for i in self.ed.t_barras.linhas_selecionadas()]
        novas = self.criar_paineis(sel if len(sel) >= 3 else None)
        if not novas:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(self, "Áreas", "Nenhum painel fechado de 3 ou 4 barras (plano, sem nó por dentro) "
                                                   "sem área encontrado.")

    def _remover_areas(self):
        for i in self.t_areas.linhas_selecionadas():
            M.remover_area(self.m, int(self.t_areas.texto(i, 0)))
        self.ed._editou(True)

    def _malha(self):
        if abs(self.sp_malha.value() - self.m.malha_area) > 1e-9:
            self.m.malha_area = self.sp_malha.value()
            self.ed._editou()

    # ---- cargas ----------------------------------------------------------------------------------------------------
    def _nova_carga(self):
        try:
            ks = lista_ids(self.e_areas_carga.text(), self.m.areas)
            if not ks:
                raise ValueError("nenhuma área")
            for k in ks:
                M.carga_area(self.m, self.cb_pad.currentText(), k, self.cb_dir.currentText(), self.sp_q.value() * 1e-3)
        except Exception as e:  # noqa: BLE001
            self.ed._erro(e)
            return
        self.ed._editou(True)

    def _remover_cargas(self):
        tirar = sorted((self._cargas_idx[i] for i in self.t_cargas.linhas_selecionadas()), reverse=True)
        for nome, idx in tirar:
            del self.m.padroes[nome].areas[idx]
        self.ed._editou(True)
