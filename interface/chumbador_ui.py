"""Janela "Chumbador (base em concreto)" (19/dez): aberta pelo botão do painel de fixação (Cargas e fixações › Apoio);
os dados valem para todos os nós de apoio selecionados. Tipo de chumbador (21/dez): genérico (barra roscada,
ACI 318-19 Cap. 17), "Automático — todos os produtos" (o mínimo que passa entre o genérico e todo o catálogo, com
critério e filtro químico/mecânico; nucleo/chumbadores_auto) ou um produto de catálogo, agrupados em químicos e
mecânicos (nucleo/chumbadores_catalogo: com ETA pela EN 1992-4, ou carga admissível do fabricante com o Fs do tipo
de carga) — no produto o automático escolhe o menor tamanho que passa. Tipo (pós-instalado em furo no concreto
existente ou pré-concretado), arranjo linhas × colunas e espaçamentos, diâmetro, material, embutimento hef,
concreto (f'c, fissurado, borda, espessura), Np do fabricante (pós-instalado), automático, graute e fator das
reações. A verificação sai depois da análise: tabela Chumbadores (Ctrl+T), log e rótulo na vista (nucleo/chumbadores)."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout)

from interface.esboco.paineis import _spin, estreitar
from nucleo import chumbadores as CH
from nucleo import chumbadores_adm as ADM
from nucleo import chumbadores_auto as AU
from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_dados as D
from nucleo import chumbadores_en1992 as E

TITULO = "Chumbador (base em concreto)"
AUTO = {False: ("Automático: menor diâmetro e hef que passam",
                "Testa os diâmetros da mesma família (métrica ou polegada), do menor para o maior, e em cada um a hef a "
                "partir da digitada (pós-instalado: a partir de 5d)"),
        True: ("Automático: menor tamanho do produto que passa",
               "Testa os tamanhos do produto escolhido, do menor para o maior, cada um com a hef do ETA / o "
               "embutimento da tabela do catálogo"),
        D.TODOS: ("Automático: o mínimo que passa entre todos os produtos",
                  "Testa o genérico (só pré-concretado ou com Np) e cada tamanho de cada produto do catálogo; "
                  "escolhe o primeiro que passa pelo critério abaixo (empate: genérico, ETA, catálogo); se nada "
                  "passa, mostra o mais resistente como NÃO ATENDE")}


def _combo_produtos(atual) -> QComboBox:
    """Genérico, Automático — todos os produtos e os produtos agrupados: químicos, depois mecânicos."""
    w = QComboBox()
    w.addItem(D.GENERICO, "")
    w.addItem(D.TEXTO_TODOS, D.TODOS)
    for tipo, ids in K.por_tipo().items():
        if ids:
            w.insertSeparator(w.count())
            for fid in ids:
                w.addItem(K.rotulo(fid), fid)
    w.setCurrentIndex(max(0, w.findData(atual)))
    return w


def _combo(itens: dict, atual) -> QComboBox:
    w = QComboBox()
    for k, t in itens.items():
        w.addItem(t, k)
    w.setCurrentIndex(max(0, w.findData(atual)))
    return w


def _inteiro(v: int) -> QSpinBox:
    w = QSpinBox()
    w.setRange(1, 10)
    w.setValue(int(v))
    return w


class DialogoChumbador(QDialog):
    """Dados do chumbador; valores() devolve o dicionário de nucleo/chumbadores (campos de D.PADRAO)."""

    def __init__(self, pai=None, dados: dict | None = None):
        super().__init__(pai)
        self.setWindowTitle(TITULO)
        d = CH.normalizar(dados)
        v = QVBoxLayout(self)
        ajuda = QLabel("Os dados valem para todos os nós de apoio selecionados. A verificação (genérico: ACI 318-19 "
                       "Cap. 17; produto com ETA: EN 1992-4; produto só com cargas de catálogo: carga admissível do "
                       "fabricante) sai depois da análise: botão "
                       "Analisar chumbador (aba Resultados), tabela Chumbadores (Ctrl+T), log e rótulo na vista 3D.")
        ajuda.setWordWrap(True)
        self.setMinimumWidth(860)
        v.addWidget(ajuda)
        h = QHBoxLayout()
        v.addLayout(h)
        g1 = QGroupBox("Chumbadores")
        f1 = QFormLayout(g1)
        f1.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.f1 = f1
        self.cb_prod = _combo_produtos(d["produto"] or "")
        self.cb_prod.setToolTip("Genérico: barra roscada com diâmetro, material e hef livres (ACI 318-19). "
                                "Automático — todos os produtos: o mínimo que passa entre o genérico e todo o "
                                "catálogo. Produto químico ou mecânico: tamanhos do fabricante — com ETA pela "
                                "EN 1992-4; só com cargas de catálogo pela carga admissível do fabricante")
        f1.addRow("Tipo de chumbador:", self.cb_prod)
        self.cb_tipo = _combo(D.TIPOS, d["tipo"])
        f1.addRow("Tipo:", self.cb_tipo)
        self.sp_linhas, self.sp_colunas = _inteiro(d["linhas"]), _inteiro(d["colunas"])
        lc = QHBoxLayout()
        lc.addWidget(self.sp_linhas)
        lc.addWidget(QLabel("linhas (em Y) ×"))
        lc.addWidget(self.sp_colunas)
        lc.addWidget(QLabel("colunas (em X)"))
        lc.addStretch(1)
        f1.addRow("Arranjo:", lc)
        self.sp_sx = _spin(0, 1e5, " mm", 1, d["sx"])
        self.sp_sy = _spin(0, 1e5, " mm", 1, d["sy"])
        f1.addRow("Espaçamento em X (sx):", self.sp_sx)
        f1.addRow("Espaçamento em Y (sy):", self.sp_sy)
        self.cb_d = QComboBox()
        self._encher_d(None if d["produto"] == D.TODOS else d["produto"], d["d"])
        f1.addRow("Diâmetro:", self.cb_d)
        self.cb_mat = _combo({k: t[0] for k, t in D.MATERIAIS.items()}, d["material"])
        f1.addRow("Material:", self.cb_mat)
        self.sp_hef = _spin(1, 5000, " mm", 1, d["hef"])
        f1.addRow("Embutimento efetivo hef:", self.sp_hef)
        self.ck_auto = QCheckBox(AUTO[False][0])
        self.ck_auto.setChecked(d["auto"])
        f1.addRow(self.ck_auto)
        self.cb_crit = _combo(D.CRITERIOS, d["auto_criterio"])
        self.cb_crit.setToolTip("O que é o \"mínimo\" no automático entre todos os produtos; no empate vence o "
                                "genérico, depois o produto com ETA, depois o de carga admissível do fabricante")
        f1.addRow("Mínimo:", self.cb_crit)
        self.cb_tipos = _combo(D.AUTO_TIPOS, d["auto_tipos"])
        self.cb_tipos.setToolTip("Químicos = aderentes (injeção, ampola); mecânicos = expansão, jaqueta, parafuso "
                                 "para concreto. O genérico só entra em \"todos\"")
        f1.addRow("Procurar em:", self.cb_tipos)
        self.cb_fs = _combo(D.CARGAS_FS, d["carga_fs"])
        self.cb_fs.setToolTip("Tipo de carga → fator de segurança do fabricante na carga admissível (Âncora: "
                              "estática 4, variável 7, choque 10, dinâmica 15)")
        f1.addRow("Tipo de carga (Fs):", self.cb_fs)
        self.ck_graute = QCheckBox("Graute sob a placa de base (corte do aço × 0,8)")
        self.ck_graute.setChecked(d["graute"])
        f1.addRow(self.ck_graute)
        h.addWidget(g1)
        g2 = QGroupBox("Concreto e cálculo")
        f2 = QFormLayout(g2)
        f2.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.f2 = f2
        self.sp_fc = _spin(10, 120, " MPa", 1, d["fc"])
        f2.addRow("f'c (fck) do concreto:", self.sp_fc)
        self.ck_fiss = QCheckBox("Concreto fissurado (a favor da segurança)")
        self.ck_fiss.setChecked(d["fissurado"])
        f2.addRow(self.ck_fiss)
        self.sp_borda = _spin(0, 1e5, " mm", 1, d["borda"] or 0.0)
        self.sp_borda.setSpecialValueText("longe de bordas")
        f2.addRow("Distância à borda ca,min:", self.sp_borda)
        self.sp_ha = _spin(0, 1e5, " mm", 1, d["ha"] or 0.0)
        self.sp_ha.setSpecialValueText("não informada")
        f2.addRow("Espessura do concreto ha:", self.sp_ha)
        self.sp_np = QDoubleSpinBox()
        self.sp_np.setRange(0, 1e4)
        self.sp_np.setDecimals(2)
        self.sp_np.setSuffix(" kN")
        self.sp_np.setSpecialValueText("não informado")
        self.sp_np.setValue(d["np"] or 0.0)
        self.sp_np.setToolTip("Resistência ao arrancamento (pullout) Np de UM chumbador, do documento do fabricante "
                              "(ETA/ESR), na condição de fissuração escolhida. Sem ele o arrancamento não é verificado.")
        f2.addRow("Np do fabricante (pós-instalado):", self.sp_np)
        self.sp_fator = QDoubleSpinBox()
        self.sp_fator.setRange(0, 3)
        self.sp_fator.setDecimals(2)
        self.sp_fator.setSpecialValueText("automático")
        self.sp_fator.setValue(d["fator"] or 0.0)
        self.sp_fator.setToolTip("Fator que leva a reação ao valor de cálculo do ACI 318. Automático: 1,6 nas "
                                 "combinações de serviço (ASD) e 1,0 nas já majoradas.")
        f2.addRow("Fator das reações:", self.sp_fator)
        h.addWidget(g2)
        for cb in (self.cb_prod, self.cb_tipo, self.cb_d, self.cb_mat, self.cb_crit, self.cb_tipos, self.cb_fs):
            estreitar(cb)
        self.lb_nota = QLabel(D.NOTA)
        self.lb_nota.setWordWrap(True)
        self.lb_nota.setStyleSheet("color: #888;")
        v.addWidget(self.lb_nota)
        self.lb_aviso = QLabel("")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.setStyleSheet("color: #b35900;")
        v.addWidget(self.lb_aviso)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.cb_prod.currentIndexChanged.connect(lambda *_: self._produto())
        for w in (self.cb_tipo, self.cb_d, self.cb_mat):
            w.currentIndexChanged.connect(lambda *_: self._atualizar())
        for w in (self.sp_linhas, self.sp_colunas, self.sp_sx, self.sp_sy, self.sp_hef, self.sp_fc, self.sp_borda,
                  self.sp_ha, self.sp_np):
            w.valueChanged.connect(lambda *_: self._atualizar())
        self._produto()

    def _encher_d(self, produto: str | None, atual: str):
        """Diâmetros: todos os comerciais (genérico) ou os tamanhos da família do produto."""
        self.cb_d.blockSignals(True)
        self.cb_d.clear()
        for k in (K.tamanhos(produto) if produto else D.DIAMETROS):
            self.cb_d.addItem(K.texto_tamanho(produto, k) if produto else D.texto_diametro(k), k)
        self.cb_d.setCurrentIndex(max(0, self.cb_d.findData(atual)))
        self.cb_d.blockSignals(False)

    def _prod(self) -> str | None:
        """Produto de catálogo escolhido (None = genérico ou automático entre todos)."""
        p = self.cb_prod.currentData() or None
        return None if p == D.TODOS else p

    def _produto(self):
        """Troca genérico × todos × produto: lista de tamanhos, hef fixa no produto, sem tipo/material/Np/graute no
        produto; critério e filtro só no automático entre todos; tipo de carga (Fs) na carga admissível."""
        todos = self.cb_prod.currentData() == D.TODOS
        prod = self._prod()
        atual = self.cb_d.currentData()
        if prod and atual not in K.tamanhos(prod):
            atual = K.tamanhos(prod)[1 if len(K.tamanhos(prod)) > 1 else 0]
        elif not prod and atual not in D.DIAMETROS:
            atual = D.PADRAO["d"]
        self._encher_d(prod, atual)
        for lay, ws in ((self.f1, (self.cb_tipo, self.cb_mat, self.ck_graute)), (self.f2, (self.sp_np,))):
            for w in ws:
                lay.setRowVisible(w, not prod)
        for w in (self.cb_crit, self.cb_tipos):
            self.f1.setRowVisible(w, todos)
        self.f1.setRowVisible(self.cb_fs, todos or K.admissivel(prod))
        self.sp_hef.setEnabled(not prod)
        chave = D.TODOS if todos else bool(prod)
        self.ck_auto.setText(AUTO[chave][0])
        self.ck_auto.setToolTip(AUTO[chave][1])
        if todos:
            self.ck_auto.setChecked(True)
        self.ck_auto.setEnabled(not todos)
        self.lb_nota.setText(AU.NOTA if todos else ADM.NOTA if K.admissivel(prod) else E.NOTA if prod else D.NOTA)
        self._atualizar()

    def valores(self) -> dict:
        return {"tipo": self.cb_tipo.currentData(), "linhas": self.sp_linhas.value(),
                "colunas": self.sp_colunas.value(), "sx": self.sp_sx.value(), "sy": self.sp_sy.value(),
                "d": self.cb_d.currentData(), "material": self.cb_mat.currentData(), "hef": self.sp_hef.value(),
                "fc": self.sp_fc.value(), "fissurado": self.ck_fiss.isChecked(),
                "borda": self.sp_borda.value() or None, "ha": self.sp_ha.value() or None,
                "np": self.sp_np.value() or None, "auto": self.ck_auto.isChecked(),
                "graute": self.ck_graute.isChecked(), "fator": self.sp_fator.value() or None,
                "produto": self.cb_prod.currentData() or None, "auto_criterio": self.cb_crit.currentData(),
                "auto_tipos": self.cb_tipos.currentData(), "carga_fs": self.cb_fs.currentData()}

    def _atualizar(self):
        """Liga o Np só no pós-instalado; mostra a hef do produto e os avisos de geometria (genérico: mínimos da
        N-0134 e ACI 17.9.4; produto: smin, cmin e hmin do ETA)."""
        prod = self._prod()
        self.sp_np.setEnabled(self.cb_tipo.currentData() == "pos")
        if prod and self.cb_d.currentData():
            self.sp_hef.blockSignals(True)
            self.sp_hef.setValue(float(K.item(prod, self.cb_d.currentData())["hef"]))
            self.sp_hef.blockSignals(False)
        self.sp_sx.setEnabled(self.sp_colunas.value() > 1)
        self.sp_sy.setEnabled(self.sp_linhas.value() > 1)
        try:
            av = CH.avisos_geometria(CH.normalizar(self.valores()))
        except ValueError as e:
            av = [str(e)]
        self.lb_aviso.setText(("Atenção: " + "; ".join(av)) if av else "")
