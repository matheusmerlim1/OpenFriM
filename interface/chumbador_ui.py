"""Janela "Chumbador (base em concreto)" (19/dez): aberta pelo botão do painel de fixação (Cargas e fixações › Apoio);
os dados valem para todos os nós de apoio selecionados. Tipo de chumbador (21/dez): genérico (barra roscada,
ACI 318-19 Cap. 17), "Automático — todos os produtos" (o mínimo que passa entre o genérico e todo o catálogo, com
critério e filtro químico/mecânico; nucleo/chumbadores_auto) ou um produto de catálogo, agrupados em químicos e
mecânicos (nucleo/chumbadores_catalogo: com ETA pela EN 1992-4, ou carga admissível do fabricante com o Fs do tipo
de carga) — no produto o automático escolhe o menor tamanho que passa. Tipo (pós-instalado em furo no concreto
existente ou pré-concretado), ligação (21/dez, nucleo/chumbadores_geom): placa de base — quantidade (atalho para
a grade), arranjo linhas × colunas com o total e espaçamentos — ou ressalto de concreto com a barra soldada nos
chumbadores — quantidade em circunferência (ou automática), raio (automático = barra/2 + d/2), ressalto B × L × H e
laje (bordas e espessura pela geometria); diâmetro, material, embutimento hef,
concreto (f'c, fissurado, borda, espessura), Np do fabricante (pós-instalado), automático, graute e fator das
reações. Vergalhão (21/dez): material "Vergalhão CA-50" troca os diâmetros pela série Ø8…Ø32, fixa o pré-concretado e
mostra a ponta (reta / com gancho) e o eh do gancho (nucleo/chumbadores_vergalhao). A verificação sai depois da
análise: tabela Chumbadores (Ctrl+T), log e rótulo na vista (nucleo/chumbadores). Solda barra–membro do ressalto e
mínimos da N-0134 (opção): interface/chumbador_solda_ui."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout, QWidget)

from interface import chumbador_solda_ui as SU
from interface.chumbador_desenho import DesenhoChumbador
from interface.esboco.paineis import _spin, estreitar
from nucleo import chumbadores as CH
from nucleo import chumbadores_adm as ADM
from nucleo import chumbadores_auto as AU
from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_dados as D
from nucleo import chumbadores_en1992 as E
from nucleo import chumbadores_geom as G

TITULO = "Chumbador (base em concreto)"
AUTO = {False: ("Automático: menor diâmetro e hef que passam",
                "Testa os diâmetros da mesma família (métrica ou polegada), do menor para o maior, e em cada um a hef "
                "a partir da digitada (com a N-0134, pós-instalado a partir de 5d)"),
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


GRADES = {2: (1, 2), 4: (2, 2), 6: (2, 3), 8: (2, 4), 9: (3, 3), 12: (3, 4)}   # quantidade → linhas × colunas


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
        self.cb_lig = _combo(G.LIGACOES, d["ligacao"])
        self.cb_lig.setToolTip("Placa de base: chumbadores na chapa (linhas × colunas). Ressalto: a barra do apoio "
                               "(em geral um tubo) é soldada direto nos chumbadores, concretados num ressalto sobre "
                               "o piso — chumbadores em volta da barra; bordas pela geometria do ressalto")
        f1.addRow("Ligação:", self.cb_lig)
        self._linhas_placa(f1, d)
        self._linhas_ressalto(f1, d)
        self.cb_mat = _combo({k: t[0] for k, t in D.MATERIAIS.items()}, d["material"])   # antes: lista de diâmetros
        self.cb_d = QComboBox()
        self._encher_d(None if d["produto"] == D.TODOS else d["produto"], d["d"])
        f1.addRow("Diâmetro:", self.cb_d)
        f1.addRow("Material:", self.cb_mat)
        self.cb_mat.setToolTip("Vergalhão CA-50: barra nervurada concretada junto (pré-concretado), série Ø8…Ø32 da "
                               "NBR 7480, ponta reta ou com gancho — usar CA-50 soldável quando soldado no tubo")
        self.cb_ponta = _combo(D.PONTAS, d["ponta"])
        self.cb_ponta.setToolTip("Reta: arrancamento pela aderência no embutimento (ld do ACI 318-19 25.4.2.4). "
                                 "Com gancho: Np = 0,9·f'c·eh·d (ACI 318-19 17.6.3.2.2 b)")
        f1.addRow("Ponta do vergalhão:", self.cb_ponta)
        self.sp_eh = _spin(0, 1000, " mm", 1, d["eh"] or 0.0)
        self.sp_eh.setSpecialValueText("4,5·d (gancho padrão)")
        self.sp_eh.setToolTip("Comprimento do gancho eh (da face interna da barra à ponta): de 3·d a 4,5·d no "
                              "cálculo; abaixo de 3·d o gancho não vale e a barra é calculada como reta")
        f1.addRow("Gancho eh:", self.sp_eh)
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
        self.sp_bx, self.sp_by = _spin(1, 1e5, " mm", 1, d["bx"]), _spin(1, 1e5, " mm", 1, d["by"])
        self.sp_hp, self.sp_laje = _spin(1, 1e5, " mm", 1, d["hp"]), _spin(0, 1e5, " mm", 1, d["laje"])
        f2.addRow("Ressalto B (em X):", self.sp_bx)
        f2.addRow("Ressalto L (em Y):", self.sp_by)
        f2.addRow("Altura do ressalto H:", self.sp_hp)
        f2.addRow("Laje sob o ressalto:", self.sp_laje)
        self.sp_laje.setToolTip("Espessura da laje/piso sob o ressalto: espessura do concreto ha = H + laje")
        self.sp_np = QDoubleSpinBox()
        self.sp_np.setRange(0, 1e4)
        self.sp_np.setDecimals(2)
        self.sp_np.setSuffix(" kN")
        self.sp_np.setSpecialValueText("não informado")
        self.sp_np.setValue(d["np"] or 0.0)
        self.sp_np.setToolTip("Resistência ao arrancamento (pullout) Np de UM chumbador, do documento do "
                              "fabricante (ETA/ESR), na condição de fissuração escolhida. Sem ele o arrancamento "
                              "não é verificado.")
        f2.addRow("Np do fabricante (pós-instalado):", self.sp_np)
        self.sp_fator = QDoubleSpinBox()
        self.sp_fator.setRange(0, 3)
        self.sp_fator.setDecimals(2)
        self.sp_fator.setSpecialValueText("automático")
        self.sp_fator.setValue(d["fator"] or 0.0)
        self.sp_fator.setToolTip("Fator que leva a reação ao valor de cálculo do ACI 318. Automático: 1,6 nas "
                                 "combinações de serviço (ASD) e 1,0 nas já majoradas.")
        f2.addRow("Fator das reações:", self.sp_fator)
        SU.criar(self, f1, f2, d)
        self.desenho = DesenhoChumbador()                       # planta + corte, refeito a cada mudança
        f2.addRow(self.desenho)
        h.addWidget(g2)
        for cb in (self.cb_prod, self.cb_tipo, self.cb_lig, self.cb_qtd, self.cb_n, self.cb_d, self.cb_mat,
                   self.cb_ponta, self.cb_crit, self.cb_tipos, self.cb_fs, self.cb_eletrodo):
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
        self.cb_lig.currentIndexChanged.connect(lambda *_: self._ligacao(True))
        self.cb_qtd.currentIndexChanged.connect(lambda *_: self._grade())
        self.cb_mat.currentIndexChanged.connect(lambda *_: self._material())
        for w in (self.cb_tipo, self.cb_d, self.cb_n, self.cb_ponta):
            w.currentIndexChanged.connect(lambda *_: self._atualizar())
        for w in (self.sp_linhas, self.sp_colunas, self.sp_sx, self.sp_sy, self.sp_hef, self.sp_fc, self.sp_borda,
                  self.sp_ha, self.sp_np, self.sp_raio, self.sp_bx, self.sp_by, self.sp_hp, self.sp_laje, self.sp_eh):
            w.valueChanged.connect(lambda *_: self._atualizar())
        self.ck_nauto.toggled.connect(lambda *_: self._atualizar())
        SU.conectar(self, self._atualizar)
        self._ligacao(False)
        self._produto()

    def _linhas_placa(self, f1: QFormLayout, d: dict):
        """Placa de base: quantidade (atalho para a grade), arranjo linhas × colunas com o total, sx e sy."""
        self.cb_qtd = QComboBox()
        self.cb_qtd.addItem("outra (linhas × colunas abaixo)", 0)
        for q, (li, co) in GRADES.items():
            self.cb_qtd.addItem(f"{q} chumbadores ({li} × {co})", q)
        q = int(d["linhas"]) * int(d["colunas"])
        self.cb_qtd.setCurrentIndex(max(0, self.cb_qtd.findData(q) if GRADES.get(q) == (d["linhas"], d["colunas"])
                                        else 0))
        f1.addRow("Quantidade:", self.cb_qtd)
        self.sp_linhas, self.sp_colunas = _inteiro(d["linhas"]), _inteiro(d["colunas"])
        lc = QHBoxLayout()
        lc.addWidget(self.sp_linhas)
        lc.addWidget(QLabel("linhas (em Y) ×"))
        lc.addWidget(self.sp_colunas)
        lc.addWidget(QLabel("colunas (em X)"))
        self.lb_total = QLabel("")
        self.lb_total.setMinimumWidth(self.lb_total.fontMetrics().horizontalAdvance("= 100 chumbadores") + 4)
        lc.addWidget(self.lb_total)
        lc.addStretch(1)
        self.w_arranjo = QWidget()
        self.w_arranjo.setLayout(lc)
        lc.setContentsMargins(0, 0, 0, 0)
        f1.addRow("Arranjo:", self.w_arranjo)
        self.sp_sx = _spin(0, 1e5, " mm", 1, d["sx"])
        self.sp_sy = _spin(0, 1e5, " mm", 1, d["sy"])
        f1.addRow("Espaçamento em X (sx):", self.sp_sx)
        f1.addRow("Espaçamento em Y (sy):", self.sp_sy)

    def _linhas_ressalto(self, f1: QFormLayout, d: dict):
        """Ressalto: quantidade em circunferência (ou automática) e o raio (automático = meia seção + d/2)."""
        self.cb_n = QComboBox()
        for q in G.QTDS:
            self.cb_n.addItem(f"{q} chumbadores em volta da barra", q)
        self.cb_n.setCurrentIndex(max(0, self.cb_n.findData(int(d["n"]))))
        f1.addRow("Quantidade:", self.cb_n)
        self.ck_nauto = QCheckBox("Quantidade automática (a menor que passa)")
        self.ck_nauto.setToolTip(f"Testa {', '.join(map(str, G.QTDS))} chumbadores, do menor para o maior")
        self.ck_nauto.setChecked(d["n_auto"])
        f1.addRow(self.ck_nauto)
        self.sp_raio = _spin(0, 1e4, " mm", 1, d["raio"] or 0.0)
        self.sp_raio.setSpecialValueText("automático (barra/2 + d/2)")
        self.sp_raio.setToolTip("Raio da circunferência dos centros dos chumbadores. Automático: meia seção da barra "
                                "que chega no apoio (tubo: Ø/2) + metade do diâmetro do chumbador — chumbador "
                                "encostado na parede, soldado nela")
        f1.addRow("Raio dos chumbadores:", self.sp_raio)

    def _grade(self):
        q = self.cb_qtd.currentData()
        if q:
            for sp, v in zip((self.sp_linhas, self.sp_colunas), GRADES[q]):
                sp.blockSignals(True)
                sp.setValue(v)
                sp.blockSignals(False)
        self._atualizar()

    def _ligacao(self, trocou: bool):
        """Mostra os campos da placa ou do ressalto; ao trocar para ressalto, o tipo passa a pré-concretado."""
        res = self.cb_lig.currentData() == "ressalto"
        f1, f2 = self.f1, self.f2
        for w in (self.cb_qtd, self.w_arranjo, self.sp_sx, self.sp_sy):
            f1.setRowVisible(w, not res)
        for w in (self.cb_n, self.ck_nauto, self.sp_raio):
            f1.setRowVisible(w, res)
        for w in (self.sp_borda, self.sp_ha):
            f2.setRowVisible(w, not res)
        for w in (self.sp_bx, self.sp_by, self.sp_hp, self.sp_laje, *SU.widgets(self)):
            f2.setRowVisible(w, res)
        if res and trocou and not self._prod():
            self.cb_tipo.setCurrentIndex(self.cb_tipo.findData("pre"))
        self.f1.setRowVisible(self.ck_graute, not res and not self._prod())
        self._atualizar()

    def _encher_d(self, produto: str | None, atual: str):
        """Diâmetros: todos os comerciais (genérico) ou os tamanhos da família do produto."""
        self.cb_d.blockSignals(True)
        self.cb_d.clear()
        for k in (K.tamanhos(produto) if produto else self._lista()):
            self.cb_d.addItem(K.texto_tamanho(produto, k) if produto else D.texto_diametro(k), k)
        self.cb_d.setCurrentIndex(max(0, self.cb_d.findData(atual)))
        self.cb_d.blockSignals(False)

    def _verg(self) -> bool:
        """Vergalhão (material CA-50, sem produto de catálogo)?"""
        return self.cb_mat.currentData() == D.VERGALHAO and not self._prod()

    def _lista(self) -> tuple:
        """Diâmetros do genérico: a série do vergalhão (CA-50) ou os comerciais da barra roscada."""
        return D.VERGALHOES if self._verg() else tuple(D.DIAMETROS)

    def _material(self):
        """Troca barra roscada × vergalhão: lista de diâmetros (vergalhão: Ø16 se o atual não é da série)."""
        if not self._prod():
            atual = self.cb_d.currentData()
            self._encher_d(None, atual if atual in self._lista() else ("V16" if self._verg() else D.PADRAO["d"]))
        self._atualizar()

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
        elif not prod and atual not in self._lista():
            atual = "V16" if self._verg() else D.PADRAO["d"]
        self._encher_d(prod, atual)
        for lay, ws in ((self.f1, (self.cb_tipo, self.cb_mat, self.ck_graute)), (self.f2, (self.sp_np,))):
            for w in ws:
                lay.setRowVisible(w, not prod)
        self.f1.setRowVisible(self.ck_graute, not prod and self.cb_lig.currentData() != "ressalto")
        for w in (self.cb_crit, self.cb_tipos):
            self.f1.setRowVisible(w, todos)
        self.f1.setRowVisible(self.ck_n0134, not prod)                # produto: mínimos do ETA / catálogo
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
                "auto_tipos": self.cb_tipos.currentData(), "carga_fs": self.cb_fs.currentData(),
                "ligacao": self.cb_lig.currentData(), "n": self.cb_n.currentData(),
                "n_auto": self.ck_nauto.isChecked(), "raio": self.sp_raio.value() or None,
                "bx": self.sp_bx.value(), "by": self.sp_by.value(), "hp": self.sp_hp.value(),
                "laje": self.sp_laje.value(), "ponta": self.cb_ponta.currentData(), "eh": self.sp_eh.value() or None,
                **SU.valores(self)}

    def _atualizar(self):
        """Liga o Np só no pós-instalado; mostra a hef do produto e os avisos de geometria (genérico: mínimos do
        ACI 318-19 17.9 e, se marcada, da N-0134; produto: smin, cmin e hmin do ETA)."""
        prod = self._prod()
        self.sp_np.setEnabled(self.cb_tipo.currentData() == "pos")
        if prod and self.cb_d.currentData():
            self.sp_hef.blockSignals(True)
            self.sp_hef.setValue(float(K.item(prod, self.cb_d.currentData())["hef"]))
            self.sp_hef.blockSignals(False)
        self.sp_sx.setEnabled(self.sp_colunas.value() > 1)
        self.sp_sy.setEnabled(self.sp_linhas.value() > 1)
        self.lb_total.setText(f"= {self.sp_linhas.value() * self.sp_colunas.value()} chumbadores")
        self.cb_n.setEnabled(not self.ck_nauto.isChecked())
        verg = self._verg()
        if verg and self.cb_tipo.currentData() != "pre":                # vergalhão: sempre pré-concretado
            self.cb_tipo.blockSignals(True)
            self.cb_tipo.setCurrentIndex(self.cb_tipo.findData("pre"))
            self.cb_tipo.blockSignals(False)
        self.cb_tipo.setEnabled(not verg)
        self.f1.setRowVisible(self.cb_ponta, verg)
        self.f1.setRowVisible(self.sp_eh, verg and self.cb_ponta.currentData() == "gancho")
        try:
            av = CH.avisos_geometria(CH.normalizar(self.valores()))
        except ValueError as e:
            av = [str(e)]
        self.lb_aviso.setText(("Atenção: " + "; ".join(av)) if av else "")
        self.desenho.definir(self.valores())
