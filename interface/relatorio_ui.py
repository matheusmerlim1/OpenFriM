"""Botão Relatório (aba 4): Word, SMath e PowerPoint com imagens da análise (pedido de 09/dez)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QVBoxLayout)

from nucleo.memoria_mc import PADRAO_DADOS
from nucleo.relatorio_analise import CONTEUDOS, FORMATOS, PRESETS, VISTAS_CONTEUDO

# identificação pedida ao usuário (10/dez): vai na capa do Word, no 1º slide do PowerPoint e no topo do SMath
CAMPOS_ID = [("titulo", "Título do relatório"), ("elaborado", "Autor"), ("verificado", "Verificador"),
             ("aprovado", "Aprovador")]
CAMPOS_CAPA = [("numero", "Nº do documento"), ("cliente", "Cliente"), ("projeto", "Projeto"), ("revisao", "Revisão"),
               ("registro", "Registro profissional"), ("art", "ART nº")]

VISTAS_PADRAO = ["Deformada", "Esforço M3", "Tensão normal", "Tensão de von Mises"]


def _lista(itens, marcados) -> QListWidget:
    w = QListWidget()
    for t in itens:
        it = QListWidgetItem(t)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if t in marcados else Qt.Unchecked)
        w.addItem(it)
    return w


def _marcados(w: QListWidget) -> list[str]:
    return [w.item(k).text() for k in range(w.count()) if w.item(k).checkState() == Qt.Checked]


class DialogoRelatorio(QDialog):
    def __init__(self, pai, combos: list[str], vistas: list[str], pasta: Path, nome: str,
                 formatos=("word", "smath", "pptx"), dados: dict | None = None, sem_analise: list[str] = ()):
        """combos = combinações com análise rodada; sem_analise = as demais (aparecem, mas não podem ser marcadas)."""
        super().__init__(pai)
        self.setWindowTitle("Relatório da análise")
        v = QVBoxLayout(self)
        dados = {**PADRAO_DADOS, "verificar": True, **(dados or {})}
        # identificação (obrigatória)
        gi = QGroupBox("Identificação do relatório (obrigatória — Word, PowerPoint e SMath)")
        fi = QFormLayout(gi)
        self.ed = {}
        for k, t in CAMPOS_ID:
            self.ed[k] = QLineEdit(str(dados.get(k, "")) if k != "titulo" or dados.get(k) != PADRAO_DADOS["titulo"]
                                   else "")
            self.ed[k].setPlaceholderText({"titulo": "ex.: Memória de cálculo — plataforma de acesso"}.get(k, "nome"))
            fi.addRow(t + " *:", self.ed[k])
        self.dt_data = QDateEdit()
        self.dt_data.setCalendarPopup(True)
        self.dt_data.setDisplayFormat("dd/MM/yyyy")
        d0 = QDate.fromString(str(dados.get("data", "")), "dd/MM/yyyy")
        self.dt_data.setDate(d0 if d0.isValid() and dados.get("data") else QDate.currentDate())
        fi.addRow("Data de emissão *:", self.dt_data)
        v.addWidget(gi)
        # conteúdo: completo ou só uma parte (ex.: só deslocamentos)
        gc = QGroupBox("Conteúdo do relatório")
        vc = QVBoxLayout(gc)
        hc = QHBoxLayout()
        hc.addWidget(QLabel("Modelo:"))
        self.cb_conteudo = QComboBox()
        for k in PRESETS:
            self.cb_conteudo.addItem(k)
        self.cb_conteudo.addItem("Personalizado")
        hc.addWidget(self.cb_conteudo, 1)
        vc.addLayout(hc)
        self.ck_cont = {}
        hk = QHBoxLayout()
        for k, t in CONTEUDOS.items():
            self.ck_cont[k] = QCheckBox(t)
            hk.addWidget(self.ck_cont[k])
        vc.addLayout(hk)
        v.addWidget(gc)
        g = QGroupBox("Gerar")
        hb = QHBoxLayout(g)
        self.ck = {}
        for k, t in FORMATOS.items():
            self.ck[k] = QCheckBox(t)
            self.ck[k].setChecked(k in formatos)
            hb.addWidget(self.ck[k])
        v.addWidget(g)
        h = QHBoxLayout()
        c1 = QVBoxLayout()
        c1.addWidget(QLabel("Casos / combinações (marque os que entram):"))
        self.lst_combos = _lista(combos, combos)
        for c in sem_analise:                                  # todos os casos aparecem; sem análise não marca
            it = QListWidgetItem(f"{c}  (sem análise — rode F5)")
            it.setFlags(it.flags() & ~Qt.ItemIsEnabled & ~Qt.ItemIsUserCheckable)
            it.setData(Qt.UserRole, "sem")
            self.lst_combos.addItem(it)
        hb2 = QHBoxLayout()
        for t, on in (("Todos", True), ("Nenhum", False)):
            b = QPushButton(t)
            b.clicked.connect(lambda *_, on=on: self._marcar_combos(on))
            hb2.addWidget(b)
        c1.addLayout(hb2)
        c1.addWidget(self.lst_combos)
        c2 = QVBoxLayout()
        c2.addWidget(QLabel("Imagens (Word e PowerPoint), uma por combinação:"))
        self.lst_vistas = _lista(vistas, [x for x in VISTAS_PADRAO if x in vistas])
        c2.addWidget(self.lst_vistas)
        h.addLayout(c1)
        h.addLayout(c2)
        v.addLayout(h)
        hp = QHBoxLayout()
        hp.addWidget(QLabel("Pasta:"))
        self.ed_pasta = QLineEdit(str(pasta))
        hp.addWidget(self.ed_pasta, 1)
        bt = QPushButton("…")
        bt.clicked.connect(self._escolher)
        hp.addWidget(bt)
        hp.addWidget(QLabel("Nome:"))
        self.ed_nome = QLineEdit(nome)
        hp.addWidget(self.ed_nome)
        v.addLayout(hp)
        # memória de cálculo (Word): capa, documentos de referência, limite de flecha e verificação pela norma
        self.gb_mc = QGroupBox("Memória de cálculo (Word) — demais dados da capa e critérios")
        fm = QFormLayout(self.gb_mc)
        for k, t in CAMPOS_CAPA:
            self.ed[k] = QLineEdit(str(dados.get(k, "")))
            fm.addRow(t + ":", self.ed[k])
        self.sp_flecha = QDoubleSpinBox()
        self.sp_flecha.setRange(50, 2000)
        self.sp_flecha.setDecimals(0)
        self.sp_flecha.setPrefix("L / ")
        self.sp_flecha.setValue(float(dados.get("limite_flecha") or 360))
        from nucleo.memoria_calculo import flecha_els as FE, flecha_secao as FS
        self.cb_crit = QComboBox()
        for k, t in FS.CRITERIOS.items():
            self.cb_crit.addItem(t, k)
        self.cb_crit.setCurrentIndex(max(self.cb_crit.findData(FS.criterio(dados)), 0))
        fm.addRow("Critério de flecha:", self.cb_crit)
        self.cb_viga = QComboBox()
        for k, (t, d, g) in FE.TABELA_C1.items():
            if g == "L":
                self.cb_viga.addItem(f"{t} — L/{d}", k)
        k0 = (dados.get("tipo_flecha") or {}).get("viga") or FE.AUTO["viga"]
        self.cb_viga.setCurrentIndex(max(self.cb_viga.findData(k0), 0))
        fm.addRow("Vigas (Anexo C):", self.cb_viga)
        fm.addRow("Flecha admissível (por barra):", self.sp_flecha)
        self.cb_crit.currentIndexChanged.connect(self._crit)
        self._crit()
        self.sp_razao = QDoubleSpinBox()
        self.sp_razao.setRange(0.0, 2.0)
        self.sp_razao.setDecimals(2)
        self.sp_razao.setSingleStep(0.05)
        self.sp_razao.setValue(float(dados.get("razao_rotulo") or 0.80))
        self.sp_razao.setToolTip("Na figura da razão, número e razão só das barras acima deste valor")
        fm.addRow("Rotular razão acima de:", self.sp_razao)
        self.ed_docs = QPlainTextEdit(str(dados.get("documentos", "")))
        self.ed_docs.setPlaceholderText("Documentos de referência (um por linha): desenhos, especificações…")
        self.ed_docs.setFixedHeight(60)
        fm.addRow("Documentos:", self.ed_docs)
        self.ed_intro = QPlainTextEdit(str(dados.get("introducao", "")))
        self.ed_intro.setPlaceholderText("Objetivo da memória (vazio = texto automático)")
        self.ed_intro.setFixedHeight(50)
        fm.addRow("Introdução:", self.ed_intro)
        self.ck_verificar = QCheckBox("Verificar as barras pela norma do modelo, se ainda não verificou (passo a "
                                      "passo no Word, no PowerPoint e no SMath)")
        self.ck_verificar.setChecked(bool(dados.get("verificar", True)))
        v.addWidget(self.gb_mc)
        # passo a passo da verificação (Word, PowerPoint e SMath): pior caso ou cada elemento, como no SAP2000
        from nucleo.passo_a_passo import PASSO_MODOS
        hp2 = QHBoxLayout()
        hp2.addWidget(QLabel("Passo a passo da verificação:"))
        self.cb_passo = QComboBox()
        for k, t in PASSO_MODOS.items():
            self.cb_passo.addItem(t, k)
        self.cb_passo.setCurrentIndex(max(0, self.cb_passo.findData(dados.get("passo", "pior"))))
        self.cb_passo.setToolTip("Pior caso: uma barra por seção (a de maior razão). Cada elemento: o relatório de "
                                 "todas as barras verificadas, como o relatório por elemento do SAP2000.")
        hp2.addWidget(self.cb_passo, 1)
        v.addLayout(hp2)
        v.addWidget(self.ck_verificar)
        self.ck["word"].toggled.connect(self.gb_mc.setEnabled)
        self.gb_mc.setEnabled(self.ck["word"].isChecked())
        # conteúdo ↔ imagens: o modelo escolhido marca as caixas e as imagens correspondentes
        self._mudando = False
        self.cb_conteudo.currentTextChanged.connect(self._preset)
        for c in self.ck_cont.values():
            c.toggled.connect(lambda _: self._cont_mudou())
        sel = dados.get("conteudo")
        if sel:
            self._mudando = True
            for k, c in self.ck_cont.items():
                c.setChecked(k in sel)
            self._mudando = False
            self._cont_mudou(vistas_tambem=False)
        else:
            self._preset("Completo", vistas_tambem=False)
        self.lb_erro = QLabel("")
        self.lb_erro.setStyleSheet("color: #c62828;")
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Gerar")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def _marcar_combos(self, on: bool):
        for k in range(self.lst_combos.count()):
            it = self.lst_combos.item(k)
            if it.data(Qt.UserRole) != "sem":
                it.setCheckState(Qt.Checked if on else Qt.Unchecked)

    def _preset(self, nome: str, vistas_tambem: bool = True):
        if nome not in PRESETS:
            return
        self._mudando = True
        if self.cb_conteudo.currentText() != nome:
            self.cb_conteudo.setCurrentText(nome)
        for k, c in self.ck_cont.items():
            c.setChecked(k in PRESETS[nome])
        self._mudando = False
        if vistas_tambem:
            self._vistas_do_conteudo()

    def _cont_mudou(self, vistas_tambem: bool = True):
        if self._mudando:
            return
        sel = set(self.conteudo())
        nome = next((n for n, ks in PRESETS.items() if set(ks) == sel), "Personalizado")
        self.cb_conteudo.blockSignals(True)
        self.cb_conteudo.setCurrentText(nome)
        self.cb_conteudo.blockSignals(False)
        if vistas_tambem:
            self._vistas_do_conteudo()

    def _vistas_do_conteudo(self):
        """Imagens marcadas conforme o conteúdo (deslocamentos → deformada, esforços → diagramas…)."""
        sel = set(self.conteudo())
        tem_img = "imagens" in sel
        for k in range(self.lst_vistas.count()):
            it = self.lst_vistas.item(k)
            on = tem_img and any(it.text() in VISTAS_CONTEUDO.get(c, ()) for c in sel)
            it.setCheckState(Qt.Checked if on else Qt.Unchecked)

    def conteudo(self) -> list[str]:
        return [k for k, c in self.ck_cont.items() if c.isChecked()]

    def _escolher(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta do relatório", self.ed_pasta.text())
        if p:
            self.ed_pasta.setText(p)

    def formatos(self) -> list[str]:
        return [k for k, c in self.ck.items() if c.isChecked()]

    def combos(self) -> list[str]:
        return _marcados(self.lst_combos)

    def vistas(self) -> list[str]:
        return _marcados(self.lst_vistas)

    def dados(self) -> dict:
        d = {k: e.text().strip() for k, e in self.ed.items()}
        d.update(criterio_flecha=self.cb_crit.currentData(), tipo_flecha={"viga": self.cb_viga.currentData()},
                 razao_rotulo=self.sp_razao.value())
        d.update(limite_flecha=self.sp_flecha.value(), documentos=self.ed_docs.toPlainText().strip(),
                 introducao=self.ed_intro.toPlainText().strip(),
                 verificar=self.ck_verificar.isChecked() and "verificacao" in self.conteudo(),
                 passo=self.cb_passo.currentData(), data=self.dt_data.date().toString("dd/MM/yyyy"),
                 conteudo=self.conteudo())
        return d

    def _crit(self):
        anexo = self.cb_crit.currentData() == "anexo_c"
        self.cb_viga.setEnabled(anexo)
        self.sp_flecha.setEnabled(not anexo)

    def saidas(self) -> dict:
        base = Path(self.ed_pasta.text()) / (self.ed_nome.text().strip() or "relatorio")
        ext = {"word": ".docx", "smath": ".sm", "pptx": ".pptx"}
        return {k: base.with_suffix(ext[k]) for k in self.formatos()}

    def _ok(self):
        falta = [t for k, t in CAMPOS_ID if not self.ed[k].text().strip()]
        if falta:
            self.lb_erro.setText("Informe: " + ", ".join(falta) + ".")
            self.ed[next(k for k, t in CAMPOS_ID if t == falta[0])].setFocus()
        elif not self.conteudo():
            self.lb_erro.setText("Escolha o conteúdo do relatório.")
        elif not self.formatos():
            self.lb_erro.setText("Escolha ao menos um formato.")
        elif not self.combos():
            self.lb_erro.setText("Escolha ao menos uma combinação.")
        elif not self.ed_nome.text().strip():
            self.lb_erro.setText("Dê um nome ao arquivo.")
        else:
            self.accept()
