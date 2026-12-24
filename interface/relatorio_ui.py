"""Botão Relatório (aba Resultados): Word, SMath e PowerPoint com imagens da análise (pedido de 09/dez). Desde 21/dez
o diálogo é em abas para personalizar o relatório: Identificação | Conteúdo | Seções | Verificação | Figuras |
Formatação | Saída, com predefinições salvas (interface/relatorio_predef) — o padrão é a memória aprovada."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QTabWidget, QVBoxLayout,
                               QWidget)

from interface import relatorio_abas as AB
from interface.campo_multi import CampoMulti
from interface.relatorio_abas import CAMPOS_ID, OPCIONAIS_COM_RESPONSAVEL
from interface.relatorio_predef import PADRAO_USUARIO, BarraPredef, padrao
from nucleo.memoria_calculo import opcoes as OP
from nucleo.memoria_mc import PADRAO_DADOS
from nucleo.relatorio_analise import CONTEUDOS, FORMATOS, PRESETS, VISTAS_CONTEUDO

VISTAS_PADRAO = ["Deformada", "Esforço M3", "Tensão normal", "Tensão de von Mises"]
ABAS = ("Identificação", "Conteúdo", "Seções", "Verificação", "Figuras", "Formatação", "Saída")


def _lista(itens, marcados) -> QListWidget:
    w = QListWidget()
    for t in itens:
        it = QListWidgetItem(t)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if t in marcados else Qt.Unchecked)
        w.addItem(it)
    return w


_marcados = CampoMulti.marcados          # textos marcados de uma lista (a mesma conta do CampoMulti)


class DialogoRelatorio(QDialog):
    def __init__(self, pai, combos: list[str], vistas: list[str], pasta: Path, nome: str,
                 formatos=("word", "smath", "pptx"), dados: dict | None = None, sem_analise: list[str] = (),
                 verificacoes: list[str] | None = None, cfg=None, normas: list[str] | None = None):
        """combos = combinações com análise rodada; sem_analise = as demais (aparecem, mas não podem ser marcadas);
        verificacoes = as que o modelo tem (opcoes.disponiveis; None = barras e flechas); cfg = QSettings das
        predefinições (None = o do pai); normas = a(s) norma(s) do modelo (padrão das normas do relatório)."""
        super().__init__(pai)
        self.setWindowTitle("Relatório da análise — personalizar")
        v = QVBoxLayout(self)
        dados = {**PADRAO_DADOS, "verificar": True, **(dados or {})}
        self.ed = {}
        self.abas = QTabWidget()
        self.abas.addTab(AB.aba_identificacao(self, dados), ABAS[0])
        self.abas.addTab(self._aba_conteudo(combos, sem_analise), ABAS[1])
        self.abas.addTab(AB.aba_secoes(self, dados), ABAS[2])
        if normas is None:
            from nucleo.normas import norma_do_modelo
            pj = getattr(pai, "proj", None)
            normas = [norma_do_modelo(pj.sap)] if pj is not None else []
        self.abas.addTab(AB.aba_verificacao(self, dados, verificacoes or ["barras", "flechas"], normas), ABAS[3])
        self.abas.addTab(AB.aba_figuras(self, dados, _lista(vistas, [x for x in VISTAS_PADRAO if x in vistas])),
                         ABAS[4])
        self.abas.addTab(AB.aba_formatacao(self, dados), ABAS[5])
        self.abas.addTab(self._aba_saida(pasta, nome, formatos), ABAS[6])
        v.addWidget(self.abas, 1)
        self.cfg = cfg if cfg is not None else getattr(pai, "cfg", None)
        self.predef = BarraPredef(self, self.cfg)
        v.addLayout(self.predef.lay)
        self.cb_crit.currentIndexChanged.connect(self._crit)
        self._crit()
        self.formatacao_mudou(inicial=True)
        self._so_word = [self.gb_mc, self.abas.widget(2), self.cb_tam_fig, self.sp_razao, self.ck_deformada,
                         self.abas.widget(5)]
        self.ck["word"].toggled.connect(self._word)
        self._word()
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
        p = padrao(self.cfg)
        if p:                                         # o padrão salvo pelo usuário abre já aplicado
            self.aplicar_opcoes({k: x for k, x in p.items() if k != "formatos"})
            self.predef.recarregar(PADRAO_USUARIO)
        self.lb_erro = QLabel("")
        self.lb_erro.setStyleSheet("color: #c62828;")
        v.addWidget(self.lb_erro)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Gerar")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    # ---- abas montadas aqui (usam os presets do conteúdo) ---------------------------------------------------------
    def _aba_conteudo(self, combos, sem_analise) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        gc = QGroupBox("Conteúdo do relatório (Word, PowerPoint e SMath)")
        vc = QVBoxLayout(gc)
        hc = QHBoxLayout()
        hc.addWidget(QLabel("Modelo:"))
        self.cb_conteudo = QComboBox()
        self.cb_conteudo.addItems(list(PRESETS) + ["Personalizado"])
        hc.addWidget(self.cb_conteudo, 1)
        vc.addLayout(hc)
        self.ck_cont = {k: QCheckBox(t) for k, t in CONTEUDOS.items()}
        vc.addLayout(AB.grade(self.ck_cont, 4))
        v.addWidget(gc)
        v.addWidget(QLabel("Casos / combinações (marque os que entram):"))
        self.lst_combos = _lista(combos, combos)
        for c in sem_analise:                                  # todos os casos aparecem; sem análise não marca
            it = QListWidgetItem(f"{c}  (sem análise — rode F5)")
            it.setFlags(it.flags() & ~Qt.ItemIsEnabled & ~Qt.ItemIsUserCheckable)
            it.setData(Qt.UserRole, "sem")
            self.lst_combos.addItem(it)
        v.addLayout(AB.botoes(lambda: self._marcar_combos(True), lambda: self._marcar_combos(False)))
        v.addWidget(self.lst_combos, 1)
        return w

    def _aba_saida(self, pasta, nome, formatos) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox("Gerar")
        hb = QHBoxLayout(g)
        self.ck = {}
        for k, t in FORMATOS.items():
            self.ck[k] = QCheckBox(t)
            self.ck[k].setChecked(k in formatos)
            hb.addWidget(self.ck[k])
        v.addWidget(g)
        hp = QHBoxLayout()
        hp.addWidget(QLabel("Pasta:"))
        self.ed_pasta = QLineEdit(str(pasta))
        hp.addWidget(self.ed_pasta, 1)
        bt = QPushButton("…")
        bt.clicked.connect(self._escolher)
        hp.addWidget(bt)
        v.addLayout(hp)
        hn = QHBoxLayout()
        hn.addWidget(QLabel("Nome:"))
        self.ed_nome = QLineEdit(nome)
        hn.addWidget(self.ed_nome, 1)
        v.addLayout(hn)
        v.addStretch(1)
        return w

    # ---- comportamento -------------------------------------------------------------------------------------------
    def _word(self):
        on = self.ck["word"].isChecked()
        for wd in self._so_word:
            wd.setEnabled(on)

    def _marcar_combos(self, on: bool):
        for k in range(self.lst_combos.count()):
            it = self.lst_combos.item(k)
            if it.data(Qt.UserRole) != "sem":
                it.setCheckState(Qt.Checked if on else Qt.Unchecked)

    def marcar_secoes(self, on: bool):
        for c in list(self.ck_sec.values()) + list(self.ck_ind.values()):
            c.setChecked(on)

    def marcar_verif(self, on: bool):
        for c in self.ck_verif.values():
            c.setChecked(on)

    def _preset(self, nome: str, vistas_tambem: bool = True):
        if nome not in PRESETS:
            return
        self._mudando = True
        if self.cb_conteudo.currentText() != nome:
            self.cb_conteudo.setCurrentText(nome)
        for k, c in self.ck_cont.items():
            c.setChecked(k in PRESETS[nome])
        self._mudando = False
        self._dependencias()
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
        self._dependencias()
        if vistas_tambem:
            self._vistas_do_conteudo()

    def _dependencias(self):
        """Seções que dependem de um conteúdo (materiais ← modelo…) só ficam ativas com ele marcado."""
        sel = set(self.conteudo())
        for k, (_, pai) in OP.SECOES.items():
            self.ck_sec[k].setEnabled(pai is None or pai in sel)

    def _vistas_do_conteudo(self):
        """Imagens marcadas conforme o conteúdo (deslocamentos → deformada, esforços → diagramas…)."""
        sel = set(self.conteudo())
        tem_img = "imagens" in sel
        for k in range(self.lst_vistas.count()):
            it = self.lst_vistas.item(k)
            on = tem_img and any(it.text() in VISTAS_CONTEUDO.get(c, ()) for c in sel)
            it.setCheckState(Qt.Checked if on else Qt.Unchecked)

    def formatacao_mudou(self, inicial: bool = False):
        """ABNT: mostra os valores da ABNT e trava; Personalizado: libera e volta aos valores do usuário."""
        abnt = self.rb_abnt.isChecked()
        if abnt and not inicial and self.cb_fonte.isEnabled():
            self._fmt_pers = self._fmt_lidos()
        self._fmt_mostrar(OP.ABNT if abnt else {**OP.ABNT, **self._fmt_pers})
        for wd in (self.cb_fonte, self.sp_fonte, self.cb_alin, self.cb_esp, *self.sp_marg):
            wd.setEnabled(not abnt)

    def _fmt_lidos(self) -> dict:
        return {"fonte": self.cb_fonte.currentText().strip() or "Arial", "fonte_tam": self.sp_fonte.value(),
                "alinhamento": self.cb_alin.currentData(), "espacamento": self.cb_esp.currentData(),
                "margens": [s.value() for s in self.sp_marg]}

    def _fmt_mostrar(self, f: dict):
        self.cb_fonte.setCurrentText(str(f["fonte"]))
        self.sp_fonte.setValue(float(f["fonte_tam"]))
        self.cb_alin.setCurrentIndex(max(0, self.cb_alin.findData(f["alinhamento"])))
        i = self.cb_esp.findData(float(f["espacamento"]))
        if i < 0:
            self.cb_esp.addItem(str(f["espacamento"]).replace(".", ","), float(f["espacamento"]))
            i = self.cb_esp.count() - 1
        self.cb_esp.setCurrentIndex(i)
        for s, x in zip(self.sp_marg, f["margens"]):
            s.setValue(float(x))

    def escolher_logo(self):
        p, _ = QFileDialog.getOpenFileName(self, "Logotipo do cabeçalho", self.ed_logo.text(),
                                           "Imagens (*.png *.jpg *.jpeg *.bmp)")
        if p:
            self.ed_logo.setText(p)

    def _escolher(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta do relatório", self.ed_pasta.text())
        if p:
            self.ed_pasta.setText(p)

    def _crit(self):
        anexo = self.cb_crit.currentData() == "anexo_c"
        self.cb_viga.setEnabled(anexo)
        self.sp_flecha.setEnabled(not anexo)

    # ---- leitura ---------------------------------------------------------------------------------------------------
    def conteudo(self) -> list[str]:
        return [k for k, c in self.ck_cont.items() if c.isChecked()]

    def normas(self) -> list[str]:
        """Normas marcadas para a verificação das barras; a do modelo primeiro (ela abre o relatório)."""
        sel = [n for n, c in self.ck_norma.items() if c.isChecked()]
        return [n for n in self.normas_modelo if n in sel] + [n for n in sel if n not in self.normas_modelo]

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
                 conteudo=self.conteudo(), titulo_cabecalho=self.ck_titulo_cab.isChecked())
        d.update(self._personalizacao())
        return d

    def _personalizacao(self) -> dict:
        """Opções da personalização (opcoes.PADRAO) como estão nos controles."""
        pers = self.rb_pers.isChecked()
        return {"normas": self.normas(),
                "secoes_off": [k for k, c in {**self.ck_ind, **self.ck_sec}.items() if not c.isChecked()],
                "lista_simbolos": self.ck_simbolos.isChecked(),
                "verificacoes_off": [k for k, c in self.ck_verif.items() if not c.isChecked()],
                "nivel": self.cb_nivel.currentData(), "detalhe_secoes": self.cb_det_sec.currentData(),
                "largura_fig": self.cb_tam_fig.currentData(), "deformada_fig": self.ck_deformada.isChecked(),
                "passo_min": self.sp_passo_min.value(), "dividir_tabelas": self.ck_dividir.isChecked(),
                "max_linhas": self.sp_max_lin.value(), "papel": self.cb_papel.currentData(),
                "orientacao": self.cb_orient.currentData(), "formatacao": "personalizado" if pers else "abnt",
                **(self._fmt_lidos() if pers else {k: (list(x) if isinstance(x, list) else x)
                                                   for k, x in OP.ABNT.items()}),
                "logo": self.ed_logo.text().strip()}

    def opcoes(self) -> dict:
        """O que uma predefinição guarda: personalização, conteúdo, imagens, formatos, passo a passo e flecha."""
        d = self.dados()
        o = {k: d[k] for k in OP.PADRAO if k in d}
        o.update(normas=d["normas"], conteudo=d["conteudo"], vistas=self.vistas(), formatos=self.formatos(),
                 passo=d["passo"],
                 razao_rotulo=d["razao_rotulo"], criterio_flecha=d["criterio_flecha"],
                 tipo_flecha=d["tipo_flecha"], limite_flecha=d["limite_flecha"],
                 verificar=self.ck_verificar.isChecked())
        return o

    def aplicar_opcoes(self, o: dict | None):
        """Põe nos controles as opções de uma predefinição (None = memória aprovada)."""
        from interface import relatorio_aplicar
        relatorio_aplicar.aplicar(self, o)

    def saidas(self) -> dict:
        base = Path(self.ed_pasta.text()) / (self.ed_nome.text().strip() or "relatorio")
        ext = {"word": ".docx", "smath": ".sm", "pptx": ".pptx"}
        return {k: base.with_suffix(ext[k]) for k in self.formatos()}

    def _erro(self, texto: str, aba: int):
        self.lb_erro.setText(texto)
        self.abas.setCurrentIndex(aba)

    def _ok(self):
        livres = OPCIONAIS_COM_RESPONSAVEL if self.ed["responsavel"].text().strip() else ()
        falta = [t for k, t in CAMPOS_ID if k not in livres and not self.ed[k].text().strip()]
        if falta:
            self._erro("Informe: " + ", ".join(falta) + ".", 0)
            self.ed[next(k for k, t in CAMPOS_ID if t == falta[0])].setFocus()
        elif not self.conteudo():
            self._erro("Escolha o conteúdo do relatório.", 1)
        elif ("verificacao" in self.conteudo() and self.ck_verif.get("barras") is not None
              and self.ck_verif["barras"].isChecked() and not self.normas()):
            self._erro("Escolha ao menos uma norma para a verificação das barras.", 3)
        elif not self.formatos():
            self._erro("Escolha ao menos um formato.", 6)
        elif not self.combos():
            self._erro("Escolha ao menos uma combinação.", 1)
        elif not self.ed_nome.text().strip():
            self._erro("Dê um nome ao arquivo.", 6)
        else:
            self.accept()
