"""Abas Combinações e Norma do editor do modelo: à direita só consulta (tabela de combinações e resumo da norma);
incluir/remover combinações e o formulário da norma ficam no painel de edição da esquerda
(interface/editor_abas/edicao.py, 22/dez)."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QLabel, QLineEdit, QMessageBox,
    QVBoxLayout, QWidget)
from interface.editor_abas.util import Tabela, botao, combo, escrever_fatores
from interface.tema import ajuda as ajuda_tema


class CombosNormaMixin:
    """Abas Combinações e Norma do editor do modelo. (parte de EditorModelo)."""

    # ---- combinações -------------------------------------------------------------------------------------------
    def _aba_combos(self):
        w = QWidget()
        v = QVBoxLayout(w)
        lb = QLabel("Combinações e fatores. 'Verificar aço' = entra na verificação da norma (combinação de "
                    "resistência).")
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.t_comb = Tabela(["Combinação", "Verificar aço", "Fatores"], consulta=True)
        v.addWidget(self.t_comb)
        self._consulta(v, "Combinações", [self.t_comb])
        f = self._form("Combinações")
        g = QGroupBox("Nova combinação")
        gl = QGridLayout(g)
        bt = botao("Escolher cargas e fatores…", self._nova_combo_dialogo)
        bt.setToolTip("Diálogo Combinação: padrões (e outras combinações) marcados com o fator de cada um")
        gl.addWidget(bt, 0, 0, 1, 2)
        self.e_comb = QLineEdit("C1")
        gl.addWidget(self.e_comb, 1, 0)
        bt = botao("Todos os padrões × 1", self._nova_combo)
        bt.setToolTip("Combinação com o nome ao lado e todos os padrões com fator 1 (edite depois: duplo clique)")
        gl.addWidget(bt, 1, 1)
        f.addWidget(g)
        bt = botao("Remover as combinações selecionadas", self._remover_combos)
        bt.setToolTip("Remove as combinações selecionadas na tabela Combinações (à direita)")
        f.addWidget(bt)
        self._aba(w, "Combinações")

    def _nova_combo_dialogo(self):
        jan = self._janela_principal()
        return jan.nova_combinacao() if jan is not None and hasattr(jan, "nova_combinacao") else None

    def _carregar_combos(self):
        self.t_comb.preencher([[c, "Sim" if d.get("aco") == "Strength" else "Não", escrever_fatores(d["casos"])]
                               for c, d in self.m.combos.items()])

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
        r = QWidget()                                       # à direita: só o resumo (consulta)
        v = QVBoxLayout(r)
        self.lb_norma_resumo = QLabel()
        self.lb_norma_resumo.setWordWrap(True)
        self.lb_norma_resumo.setTextInteractionFlags(Qt.TextSelectableByMouse)      # copiar o texto
        v.addWidget(self.lb_norma_resumo)
        v.addStretch(1)
        self._consulta(v, "Norma", [])
        self._aba(r, "Norma")
        w = QWidget()                                       # formulário: vai para o painel da esquerda
        self._form("Norma").addWidget(w)
        f = QFormLayout(w)
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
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
        from PySide6.QtWidgets import QCheckBox
        self.ck_kl = QCheckBox("KL pela flambagem global (λ da combinação)")
        self.ck_kl.setToolTip("Roda a flambagem elástica (solver interno) de cada combinação verificada e usa o λ do "
                              "1º modo positivo com a compressão de cada barra (AISC 360 Ap. 7 / NBR 8800 Anexo E). "
                              "Desmarcado: K = 1 e o comprimento da barra")
        self.ck_kl.toggled.connect(self._metodo)
        f.addRow(self.ck_kl)
        self.e_lz = QLineEdit()
        self.e_lz.setPlaceholderText("vazio = Lz = KL lateral (ou L da barra)")
        self.e_lz.setToolTip("Comprimento destravado à torção e à flambagem lateral com torção (mm), igual para "
                             "todas as barras — ex.: torção travada nos nós soldados da treliça")
        self.e_lz.editingFinished.connect(self._metodo)
        f.addRow("Lz fixo (mm)", self.e_lz)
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
        ajuda_tema(self.lb_preset)
        f.addRow(self.lb_preset)
        nota = QLabel("Barras de perfil I, U, tubo circular e perfil composto (NBR); cantoneira na AISC 360 e NBR "
                      "14762; tubo retangular na AISC 360 e DNV. K = 1 e comprimento destravado = comprimento da barra, salvo a opção acima. São usadas as combinações marcadas 'Verificar aço' na aba Combinações.")
        nota.setWordWrap(True)
        f.addRow(nota)

    def _carregar_norma(self):
        from nucleo.normas import NORMAS, metodo_do_modelo, norma_do_modelo
        n = norma_do_modelo(self.m)
        v = self.m.verificacao
        for w in (self.cb_norma, self.cb_metodo, self.cb_anal, self.e_combos13, self.e_cm, self.ck_kl, self.e_lz):
            w.blockSignals(True)
        self.ck_kl.setChecked(str(v.get("KLGlobal", "")).lower() in ("sim", "yes", "true", "1"))
        self.e_lz.setText(str(v.get("Lz", "")).replace(".", ","))
        self.cb_norma.setCurrentText(n)
        self.cb_metodo.clear()
        self.cb_metodo.addItems(NORMAS[n]["metodos"])
        self.cb_metodo.setCurrentText(metodo_do_modelo(self.m))
        self.cb_anal.setCurrentText(str(self.m.preferencias_aco.get("AnalMethod", "Direct Analysis")))
        self.e_combos13.setText(str(v.get("Combos13", "")))
        self.e_cm.setText(str(v.get("Cm", "0,85")).replace(".", ","))
        for w in (self.cb_norma, self.cb_metodo, self.cb_anal, self.e_combos13, self.e_cm, self.ck_kl, self.e_lz):
            w.blockSignals(False)
        aisc = n.startswith("AISC 360")
        self.cb_anal.setEnabled(aisc)
        tensoes = n in ("AISC ASD 1989", "API RP 2A-WSD")
        self.e_combos13.setEnabled(tensoes)
        self.e_cm.setEnabled(tensoes)
        self.lb_nota_norma.setText(f"<b>{NORMAS[n]['titulo']}</b> — {NORMAS[n]['nota']}")
        self._montar_parametros(n)
        self._resumo_norma()

    def _resumo_norma(self):
        """Aba Norma da direita (consulta): o que está valendo no modelo."""
        from nucleo.normas import NORMAS
        n = self.cb_norma.currentText()
        v = self.m.verificacao
        lin = [f"<b>{n}</b> — {NORMAS[n]['titulo']}", f"Método: {self.cb_metodo.currentText()}"]
        if self.cb_anal.isEnabled():
            lin.append(f"Método de análise: {self.cb_anal.currentText()}")
        if self.e_cm.isEnabled():
            lin.append(f"Cm: {self.e_cm.text()}; acréscimo de 1/3 em: {v.get('Combos13') or 'nenhuma'}")
        lin.append("KL pela flambagem global" if self.ck_kl.isChecked() else "K = 1 e L da barra")
        if v.get("Lz"):
            lin.append(f"Lz fixo: {str(v['Lz']).replace('.', ',')} mm")
        from nucleo.normas import PARAMETROS_ROTULO
        for k, cb in self.cb_par.items():
            lin.append(f"{PARAMETROS_ROTULO.get(k, k)}: {cb.currentText()}")
        self.lb_norma_resumo.setText("<br>".join(lin))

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
        self._resumo_norma()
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
        self._marco_desfazer()                                   # r49: Ctrl+Z tira as combinações geradas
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
        if self.ck_kl.isChecked():
            self.m.verificacao["KLGlobal"] = "Sim"
        else:
            self.m.verificacao.pop("KLGlobal", None)
        lz = self.e_lz.text().strip().replace(",", ".")
        try:
            ok_lz = float(lz) > 0
        except ValueError:
            ok_lz = False
        if ok_lz:
            self.m.verificacao["Lz"] = lz
        else:
            self.m.verificacao.pop("Lz", None)
        self._resumo_norma()
        self._editou()
