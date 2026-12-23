"""Diálogo "Cargas EN 12811-1" (pedido de 16/dez): classe de carga, níveis de trabalho, vento máximo, cs⊥, item
içado (meio motorizado), guarda-corpo e imperfeição → cria os padrões EN_ e as combinações ENU (cálculo) / ENK
(característica) do andaime (nucleo/en12811_combos.py). Cada campo tem a dica com o item da norma."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from nucleo import en12811_combos as EC
from nucleo import en12811_dados as D
from nucleo import en12811_geo as G
from nucleo import en12811_soltos as S

DICAS = D.explicacoes()


def _spin(v, lo, hi, dec=3, passo=0.05, sufixo="") -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSingleStep(passo)
    s.setValue(v)
    if sufixo:
        s.setSuffix(sufixo)
    return s


def _lista(itens, marcados, dica="") -> QListWidget:
    w = QListWidget()
    for txt, dado in itens:
        it = QListWidgetItem(txt)
        it.setData(Qt.UserRole, dado)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if dado in marcados else Qt.Unchecked)
        w.addItem(it)
    w.setMaximumHeight(max(48, min(6, len(itens)) * 22 + 6))
    w.setToolTip(dica)
    return w


def _marcados(w: QListWidget) -> list:
    return [w.item(i).data(Qt.UserRole) for i in range(w.count()) if w.item(i).checkState() == Qt.Checked]


class DialogoEN12811(QDialog):
    def __init__(self, pai, m, selecionadas=()):
        super().__init__(pai)
        self.m = m
        self.setWindowTitle("Cargas EN 12811-1 — andaime")
        self.resize(620, 760)
        self.andaimes = S.andaimes_ou_soltos(m)     # sem feature Andaime: os tubos soltos (do SOLIDWORKS)
        raiz = QVBoxLayout(self)
        topo = QLabel("Ações e combinações da " + D.NORMA + " para o andaime: carga de plataforma por classe, carga "
                      "horizontal de trabalho, vento de serviço e máximo, item içado, guarda-corpo e imperfeição. "
                      "Gerar de novo substitui só os padrões EN_ e as combinações ENU/ENK.")
        topo.setWordWrap(True)
        raiz.addWidget(topo)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        corpo = QWidget()
        self.v = QVBoxLayout(corpo)
        sa.setWidget(corpo)
        raiz.addWidget(sa, 1)
        self._geral()
        self._vento()
        self._icamento(selecionadas)
        self._imperfeicao()
        self._combinacoes()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Criar cargas e combinações")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        raiz.addWidget(bb)

    def _grupo(self, titulo, dica) -> QFormLayout:
        g = QGroupBox(titulo)
        g.setToolTip(dica)
        f = QFormLayout(g)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.v.addWidget(g)
        return f

    def _geral(self):
        f = self._grupo("Andaime e plataformas", DICAS["classe"])
        self.cb_andaime = QComboBox()
        for t in self.andaimes:
            self.cb_andaime.addItem(t["nome"], t["nome"])
        self.cb_andaime.currentIndexChanged.connect(self._niveis)
        f.addRow("Andaime", self.cb_andaime)
        self.cb_classe = QComboBox()
        for k, txt in D.CLASSES.items():
            self.cb_classe.addItem(txt, k)
        self.cb_classe.setCurrentIndex(2)
        self.cb_classe.setToolTip(DICAS["classe"])
        self.cb_classe.currentIndexChanged.connect(self._classe)
        f.addRow("Classe de carga", self.cb_classe)
        self.lb_classe = QLabel()
        self.lb_classe.setWordWrap(True)
        f.addRow(self.lb_classe)
        self.ls_niveis = QListWidget()
        self.ls_niveis.setToolTip(DICAS["niveis"])
        f.addRow("Níveis de trabalho", self.ls_niveis)
        self.cb_gaiola = QComboBox()
        for txt, d in (("Pela geometria", None), ("Sim (gaiola)", True), ("Não", False)):
            self.cb_gaiola.addItem(txt, d)
        self.cb_gaiola.setToolTip(DICAS["gaiola"])
        f.addRow("Andaime tipo gaiola (6.2.2.6)", self.cb_gaiola)
        self.ck_q2 = QCheckBox("Combinações também com a área parcial q2 (classes 4 a 6)")
        self.ck_q2.setChecked(True)
        self.ck_q2.setToolTip(DICAS["q2"])
        f.addRow(self.ck_q2)
        perm = set(EC.permanentes_padrao(self.m))
        itens = [(p + (" (permanente)" if p in perm else " (variável, só em serviço)"), p)
                 for p in self.m.padroes if not p.startswith("EN_")]
        self.ls_padroes = _lista(itens, perm, "Cargas que já estão no modelo: as permanentes (peso próprio, Dead) "
                                 "entram em todas as combinações; as variáveis marcadas, só nas de serviço")
        f.addRow("Outras cargas do modelo", self.ls_padroes)
        self._niveis()
        self._classe()

    def _niveis(self):
        self.ls_niveis.clear()
        t = self.feature()
        if t is None:
            return
        try:
            zs = G.geometria(self.m, t)["z"]
        except ValueError:
            zs = []
        for k, z in enumerate(zs):
            it = QListWidgetItem(f"Nível {k} — z = {z:g} mm" + (" (base)" if k == 0 else ""))
            it.setData(Qt.UserRole, k)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if k > 0 else Qt.Unchecked)
            self.ls_niveis.addItem(it)
        self.ls_niveis.setMaximumHeight(max(48, min(6, len(zs)) * 22 + 6))

    def _classe(self):
        d = D.dados_classe(self.cb_classe.currentData())
        txt = (f"Tabela 3: q1 = {d['q1']:g} kN/m² · F1 = {d['F1']:g} kN (500 × 500 mm) · F2 = {d['F2']:g} kN "
               f"(200 × 200 mm)" + (f" · q2 = {d['q2']:g} kN/m², ap = {d['ap']:g}" if d["q2"] else "")
               + f" · fora de serviço {d['fora_de_servico']:.0%} de q1")
        if self.cb_classe.currentData() == 1:
            txt += " · plataformas com a carga da classe 2 (6.2.2.1)"
        self.lb_classe.setText(txt.replace(".", ","))
        self.ck_q2.setEnabled(d["q2"] is not None)

    def _vento(self):
        f = self._grupo("Vento (6.2.7)", DICAS["cf"])
        self.sp_q50 = _spin(0.0, 0.0, 10.0, 3, 0.05, " kN/m²")
        self.sp_q50.setToolTip(DICAS["vento_max"])
        f.addRow("Vento máximo: q (50 anos)", self.sp_q50)
        self.sp_fator = _spin(1.0, D.FATOR_ESTATISTICO_MIN, 1.0, 2, 0.05)
        self.sp_fator.setToolTip(DICAS["vento_max"])
        f.addRow("Fator estatístico (≥ 0,7)", self.sp_fator)
        h = QHBoxLayout()
        self.sp_cs = _spin(1.0, 0.0, 1.0, 3, 0.05)
        self.sp_cs.setToolTip(DICAS["cs"])
        self.sp_phi = _spin(0.0, 0.0, 1.0, 2, 0.05)
        self.sp_phi.setPrefix("φB = ")
        self.sp_phi.setToolTip("φB = área líquida da fachada (sem as aberturas) / área bruta — eq. (3)")
        bt = QPushButton("Da Figura 6")
        bt.setToolTip(DICAS["cs"])
        bt.clicked.connect(lambda: self.sp_cs.setValue(D.cs_normal(self.sp_phi.value())))
        h.addWidget(self.sp_cs)
        h.addWidget(self.sp_phi)
        h.addWidget(bt)
        f.addRow("cs⊥ (normal à fachada)", h)
        lb = QLabel(f"Vento de serviço: {D.Q_SERVICO:g} kN/m² com faixa de {D.FAIXA_SERVICO:g} mm; vento máximo com "
                    f"faixa de {D.FAIXA_MAXIMO:g} mm; cf = {D.CF:g}; cs = 1,0 paralelo à fachada.".replace(".", ",", 2))
        lb.setWordWrap(True)
        lb.setToolTip(DICAS["vento_servico"])
        f.addRow(lb)

    def _icamento(self, sel):
        f = self._grupo("Item içado e guarda-corpo (6.2.8, 6.2.5)", DICAS["icamento"])
        self.gb_icar = QCheckBox("Há item içado / movido no andaime")
        self.gb_icar.setToolTip(DICAS["icamento"])
        f.addRow(self.gb_icar)
        self.ed_no = QLineEdit()
        self.ed_no.setPlaceholderText("nome do nó onde o item fica pendurado")
        self.ed_no.setToolTip("Nó do modelo onde a talha / o item está (o nome que aparece na vista)")
        f.addRow("Nó", self.ed_no)
        self.sp_peso = _spin(1.0, 0.0, 1000.0, 2, 0.5, " kN")
        f.addRow("Peso do item", self.sp_peso)
        self.ck_motor = QCheckBox("Içado por meio motorizado (+20 % do peso)")
        self.ck_motor.setChecked(True)
        self.ck_motor.setToolTip(DICAS["icamento"])
        f.addRow(self.ck_motor)
        self.ck_horiz = QCheckBox("Movido na horizontal (10 % do peso, em U e em V)")
        self.ck_horiz.setToolTip(DICAS["icamento"])
        f.addRow(self.ck_horiz)
        self.ed_gc = QLineEdit(", ".join(self.m.nome_barra(b) for b in sorted(sel)))
        self.ed_gc.setPlaceholderText("barras do guarda-corpo (nomes separados por vírgula) — opcional")
        self.ed_gc.setToolTip(DICAS["guarda_corpo"])
        f.addRow("Guarda-corpo", self.ed_gc)
        self.ed_rodape = QLineEdit()
        self.ed_rodape.setPlaceholderText("barras de rodapé — opcional")
        self.ed_rodape.setToolTip(DICAS["guarda_corpo"])
        f.addRow("Rodapé", self.ed_rodape)

    def _imperfeicao(self):
        f = self._grupo("Imperfeição (10.2.2.2)", DICAS["imperfeicao"])
        self.ck_imp = QCheckBox("Forças horizontais equivalentes à inclinação dos montantes")
        self.ck_imp.setChecked(True)
        self.ck_imp.setToolTip(DICAS["imperfeicao"])
        f.addRow(self.ck_imp)
        self.sp_tan = _spin(D.TAN_PSI_MIN, D.TAN_PSI_MIN, 0.2, 4, 0.001)
        self.sp_tan.setToolTip("tan ψ da eq. (6), nunca menor que 0,01; a eq. (7) reduz pelo nº de montantes lado a "
                               "lado em cada direção")
        f.addRow("tan ψ", self.sp_tan)
        h = QHBoxLayout()
        self.sp_di = _spin(41.9, 1.0, 500.0, 1, 0.5)
        self.sp_di.setPrefix("Di ")
        self.sp_di.setToolTip("Diâmetro interno nominal do montante (mm)")
        self.sp_d0 = _spin(41.9, 1.0, 500.0, 1, 0.5)
        self.sp_d0.setPrefix("d0 ")
        self.sp_d0.setToolTip("Diâmetro externo nominal do espigão ou da base regulável (mm) — informe o da peça usada")
        self.sp_l0 = _spin(150.0, 1.0, 2000.0, 0, 10)
        self.sp_l0.setPrefix("l0 ")
        self.sp_l0.setToolTip("Comprimento nominal de encaixe (mm)")
        bt = QPushButton("Eq. (6)")
        bt.setToolTip("tan ψ = (Di − d0)/l0, no mínimo 0,01")
        bt.clicked.connect(self._eq6)
        for w in (self.sp_di, self.sp_d0, self.sp_l0, bt):
            h.addWidget(w)
        f.addRow("Encaixe", h)

    def _eq6(self):
        try:
            self.sp_tan.setValue(D.tan_psi(self.sp_di.value(), self.sp_d0.value(), self.sp_l0.value()))
        except ValueError as e:
            QMessageBox.warning(self, "Eq. (6)", str(e))

    def _combinacoes(self):
        f = self._grupo("Combinações (6.2.9.2, 10.3.2.1)", DICAS["combinacoes"])
        self.ck_calc = QCheckBox("ENU — cálculo (γF = 1,5; acidental 1,0)")
        self.ck_calc.setChecked(True)
        self.ck_calc.setToolTip(DICAS["combinacoes"])
        self.ck_carac = QCheckBox("ENK — característica (γF = 1,0: flechas e verificações que multiplicam por γF)")
        self.ck_carac.setChecked(True)
        self.ck_carac.setToolTip(DICAS["combinacoes"])
        f.addRow(self.ck_calc)
        f.addRow(self.ck_carac)
        lb = QLabel(DICAS["segunda_ordem"] + " " + DICAS["flechas"])
        lb.setWordWrap(True)
        f.addRow(lb)

    # ---- leitura
    def feature(self):
        nome = self.cb_andaime.currentData()
        return next((t for t in self.andaimes if t["nome"] == nome), None)

    def _nomes(self, txt: str, tipo: str) -> list[int]:
        rot = self.m.rotulos.get(tipo, {})
        inv = {str(v): k for k, v in rot.items()}
        dados = self.m.barras if tipo == "barras" else self.m.juntas
        out = []
        for x in (s.strip() for s in txt.replace(";", ",").split(",")):
            if not x:
                continue
            k = inv.get(x, int(x) if x.isdigit() else None)
            if k not in dados:
                raise ValueError(f"{'barra' if tipo == 'barras' else 'nó'} '{x}' não existe")
            out.append(k)
        return out

    def opcoes(self) -> EC.Opcoes:
        perm = set(EC.permanentes_padrao(self.m))
        marc = _marcados(self.ls_padroes)
        ic = None
        if self.gb_icar.isChecked():
            nos = self._nomes(self.ed_no.text(), "juntas")
            if len(nos) != 1:
                raise ValueError("escreva o nó (um só) onde o item içado fica")
            ic = {"no": nos[0], "peso": self.sp_peso.value(), "motorizado": self.ck_motor.isChecked(),
                  "horizontal": self.ck_horiz.isChecked()}
        return EC.Opcoes(classe=self.cb_classe.currentData(), niveis=_marcados(self.ls_niveis),
                         q50=self.sp_q50.value(), fator_estatistico=self.sp_fator.value(), cs_normal=self.sp_cs.value(),
                         gaiola=self.cb_gaiola.currentData(), q2=self.ck_q2.isChecked(), icamento=ic,
                         guarda_corpo=self._nomes(self.ed_gc.text(), "barras"),
                         rodape=self._nomes(self.ed_rodape.text(), "barras"), tan_psi=self.sp_tan.value(),
                         imperfeicao=self.ck_imp.isChecked(), permanentes=[p for p in marc if p in perm],
                         servico=[p for p in marc if p not in perm], calculo=self.ck_calc.isChecked(),
                         caracteristica=self.ck_carac.isChecked())


def abrir(jan, preencher=None):
    """Botão "Cargas EN 12811-1" (aba 3, grupo Cargas de andaime): diálogo → padrões e combinações;
    preencher(diálogo) → bool (testes)."""
    if not jan.proj:
        jan.novo()
    m = jan.proj.sap
    if not S.andaimes_ou_soltos(m):
        QMessageBox.information(jan, "Cargas EN 12811-1", "O modelo não tem Andaime (aba Treliça e pau de carga › "
                                                          "Andaime) nem tubos soltos de andaime.")
        return None
    d = DialogoEN12811(jan, m, jan.barras_realcadas() if hasattr(jan, "barras_realcadas") else ())
    ok = preencher(d) if preencher is not None else d.exec() == QDialog.Accepted
    if not ok:
        return None
    try:
        op = d.opcoes()
        if not (op.calculo or op.caracteristica):
            raise ValueError("marque ENU, ENK ou os dois")
        jan.marco()
        res = EC.gerar(m, d.feature(), op)
    except ValueError as e:
        QMessageBox.warning(jan, "Cargas EN 12811-1", str(e))
        return None
    for ln in res.memoria + [f"Aviso: {a}" for a in res.avisos]:
        jan.log(ln)
    jan.log(f"EN 12811-1: {len(res.padroes)} padrões EN_ e {len(res.combos)} combinações (ENU/ENK) criados.")
    jan.editor.recarregar()
    jan._modelo_mudou()
    k = jan.cb_analise.findData("2a")
    if k >= 0:
        jan.cb_analise.setCurrentIndex(k)                  # 10.3.1: 2ª ordem
    jan.desenhar()
    return res
