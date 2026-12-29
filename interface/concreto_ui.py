"""Diálogo Pilar / Viga de concreto (aba 4 Concreto; como o "Frame Section Property › Concrete Rectangular /
Circular + Reinforcement" do SAP2000): forma e dimensões, concreto, seção fissurada, cobrimentos superior/inferior/
lateral, armadura longitudinal (pilar: barras por face, Ø dos cantos ≠ Ø das faces; viga: camadas em cima e embaixo,
2ª camada, bitolas misturadas; clique no desenho põe/tira barra) e estribos (Ø, s, pontas, ramos, grampos).

À direita, o desenho animado da seção (interface.concreto_desenho) com a cota do campo em foco realçada, a barra
de taxa de armadura (ρ até 4 %) e os avisos de detalhamento da norma do modelo, que entram deslizando."""
from __future__ import annotations

import copy

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from interface.concreto_avisos import BarraRazao, PainelAvisos
from interface.concreto_campos import TabelaCamadas, bitola, inteiro, numero
from interface.concreto_desenho import DesenhoConcreto
from nucleo.concreto import armadura as AR, detalhamento as DT, materiais as MA, secoes as SC
from nucleo.concreto.normas import norma, norma_do_modelo

FORMAS = {"Retangular": "Rectangular", "Circular": "Circle"}
CLASSES = ("I", "II", "III", "IV")


class DialogoSecaoConcreto(QDialog):
    def __init__(self, pai, m, elemento: str = "pilar", secao: dict | None = None):
        super().__init__(pai)
        self.m, self.elemento = m, (secao or {}).get("Concreto", {}).get("elemento", elemento)
        self.setWindowTitle("Pilar de concreto" if self.elemento == "pilar" else "Viga de concreto")
        s = secao or {}
        self.conc = copy.deepcopy(s.get("Concreto") or AR.padrao(self.elemento))
        self.conc["elemento"] = self.elemento
        self.nome_original = s.get("SectionName")
        self._foco: dict = {}
        raiz = QHBoxLayout(self)
        esq = QWidget()
        self.v = QVBoxLayout(esq)
        rol = QScrollArea(widgetResizable=True)
        rol.setWidget(esq)
        rol.setMinimumWidth(600)
        rol.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        raiz.addWidget(rol, 3)
        self._secao(s)
        self._cobrimento()
        self._longitudinal()
        self._estribos()
        dir_ = QVBoxLayout()
        self.desenho = DesenhoConcreto()
        self.desenho.clicado.connect(self._clique)
        self.rho = BarraRazao()
        self.avisos = PainelAvisos()
        dir_.addWidget(self.desenho, 1)
        dir_.addWidget(QLabel("Taxa de armadura ρ (escala até 6 %; traço = 4 %)"))
        dir_.addWidget(self.rho)
        dir_.addWidget(self.avisos)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        dir_.addWidget(bb)
        raiz.addLayout(dir_, 4)
        from interface.dica_campos import instalar
        instalar(self)
        self.resize(1200, 760)
        self._forma()
        self.atualizar()

    # ---- montagem ---------------------------------------------------------------------------------------------
    def _grupo(self, titulo: str) -> QFormLayout:
        g = QGroupBox(titulo)
        f = QFormLayout(g)
        self.v.addWidget(g)
        return f

    def _ligar(self, w, chave: str | None = None):
        sinal = (w.currentIndexChanged if isinstance(w, QComboBox) else
                 w.textChanged if isinstance(w, QLineEdit) else w.valueChanged)
        sinal.connect(self.atualizar)
        if chave:
            self._foco[w] = chave
            w.installEventFilter(self)
        return w

    def _secao(self, s: dict):
        f = self._grupo("Seção")
        self.ed_nome = QLineEdit(s.get("SectionName", ""))
        self.ed_nome.setPlaceholderText("automático (ex. P30X50-C30)")
        f.addRow("Nome da seção", self.ed_nome)
        self.cb_forma = QComboBox()
        self.cb_forma.addItems(list(FORMAS) if self.elemento == "pilar" else ["Retangular"])
        self.cb_forma.setCurrentText("Circular" if s.get("Shape") == "Circle" else "Retangular")
        self.cb_forma.currentIndexChanged.connect(self._forma)
        f.addRow("Forma da seção", self.cb_forma)
        h0 = float(s.get("t3", 500 if self.elemento == "viga" else 400))
        self.sp_b = self._ligar(numero(float(s.get("t2", 200 if self.elemento == "viga" else 400)), 50, 5000), "b")
        self.sp_h = self._ligar(numero(h0, 50, 5000), "h")
        self.sp_d = self._ligar(numero(h0, 100, 5000), "h")
        f.addRow("Largura b da seção", self.sp_b)
        f.addRow("Altura h da seção", self.sp_h)
        f.addRow("Diâmetro D da seção", self.sp_d)
        self.f_secao = f
        self.cb_conc = QComboBox()
        self.cb_conc.addItems(MA.concretos(self.m))
        if s.get("Material") in MA.concretos(self.m):
            self.cb_conc.setCurrentText(s["Material"])
        f.addRow("Concreto", self._ligar(self.cb_conc))
        self.cb_fiss = QComboBox()
        self.cb_fiss.addItems(list(SC.FISSURADA))
        self.cb_fiss.setCurrentText(self.conc.get("fissurada") or next(iter(SC.FISSURADA)))
        f.addRow("Seção fissurada (modificadores)", self.cb_fiss)

    def _cobrimento(self):
        f = self._grupo("Cobrimento e agregado")
        cob = self.conc.get("cobrimento") or {}
        self.cb_classe = QComboBox()
        self.cb_classe.addItems(CLASSES)
        self.cb_classe.setCurrentText(self.conc.get("classe", "II"))
        self.cb_classe.currentIndexChanged.connect(self._classe)
        f.addRow("Classe de agressividade", self.cb_classe)
        self.sp_cs = self._ligar(numero(cob.get("sup", 30), 10, 100), "cob_sup")
        self.sp_ci = self._ligar(numero(cob.get("inf", 30), 10, 100), "cob_inf")
        self.sp_cl = self._ligar(numero(cob.get("lat", 30), 10, 100), "cob_lat")
        f.addRow("Cobrimento superior", self.sp_cs)
        f.addRow("Cobrimento inferior", self.sp_ci)
        f.addRow("Cobrimento lateral", self.sp_cl)
        self.sp_ag = self._ligar(numero(self.conc.get("agregado", 19), 9.5, 50, passo=0.5), "espaco")
        f.addRow("Agregado graúdo (dmáx)", self.sp_ag)

    def _longitudinal(self):
        f = self._grupo("Armadura longitudinal")
        self.cb_aco = QComboBox()
        self.cb_aco.addItems(list(MA.ACOS))
        self.cb_aco.setCurrentText(self.conc.get("aco_long", "CA-50"))
        f.addRow("Aço das barras", self._ligar(self.cb_aco))
        self.cb_modo = QComboBox()
        self.cb_modo.addItem("Verificar a existente (Check)", "Check")
        self.cb_modo.addItem("Projetar — calcular As (Design)", "Design")
        self.cb_modo.setCurrentIndex(1 if self.conc.get("modo") == "Design" else 0)
        f.addRow("Armadura", self.cb_modo)
        p = self.conc.get("pilar") or {"n_b": 2, "n_h": 2, "d_canto": 12.5, "d_face": 12.5, "n_circ": 6}
        self.sp_nb = self._ligar(inteiro(p.get("n_b", 2), 2, 30), "barras")
        self.sp_nh = self._ligar(inteiro(p.get("n_h", 2), 2, 30), "barras")
        self.cb_dc = self._ligar(bitola(p.get("d_canto", 12.5)), "barras")
        self.cb_df = self._ligar(bitola(p.get("d_face", 12.5)), "barras")
        self.sp_nc = self._ligar(inteiro(p.get("n_circ", 6), 4, 60), "barras")
        self.cb_dcirc = self._ligar(bitola(p.get("d_face", 12.5)), "barras")
        for rot, w in (("Barras na face b (com os cantos)", self.sp_nb),
                       ("Barras na face h (com os cantos)", self.sp_nh),
                       ("Ø dos cantos", self.cb_dc), ("Ø das faces", self.cb_df), ("Nº de barras", self.sp_nc),
                       ("Ø das barras", self.cb_dcirc)):
            f.addRow(rot, w)
        self.tab = TabelaCamadas(self.conc.get("camadas") or [])
        self.tab.mudou.connect(self.atualizar)
        self.tab.bt_dividir.clicked.connect(self._dividir)
        f.addRow("Camadas de barras", self.tab)
        lin = QHBoxLayout()
        self.lb_barras = QLabel()
        self.lb_barras.setWordWrap(True)
        self.bt_repor = QPushButton("Repor arranjo", toolTip="Desfaz as barras postas/tiradas com clique no desenho")
        self.bt_repor.clicked.connect(self._repor)
        lin.addWidget(self.lb_barras, 1)
        lin.addWidget(self.bt_repor)
        f.addRow("Barras da seção", lin)
        self.f_long = f

    def _estribos(self):
        f = self._grupo("Estribos (armadura transversal)")
        e = self.conc.get("estribo") or {}
        self.cb_acoe = QComboBox()
        self.cb_acoe.addItems(list(MA.ACOS))
        self.cb_acoe.setCurrentText(self.conc.get("aco_estribo", "CA-50"))
        f.addRow("Aço dos estribos", self.cb_acoe)
        self.cb_tipo = QComboBox()
        self.cb_tipo.addItems(["Estribo", "Espiral"])
        self.cb_tipo.setCurrentText("Espiral" if e.get("tipo") == "Spiral" else "Estribo")
        f.addRow("Tipo de armadura transversal", self.cb_tipo)
        self.cb_et = self._ligar(bitola(e.get("d", 6.3), AR.BITOLAS_ESTRIBO), "estribo")
        self.sp_s = self._ligar(numero(e.get("s", 150), 30, 600), "estribo")
        self.sp_se = self._ligar(numero(e.get("s_ext", 0), 0, 600), "estribo")
        self.sp_le = self._ligar(numero(e.get("L_ext", 0), 0, 20000, passo=50), "estribo")
        self.sp_r2 = self._ligar(inteiro(e.get("ramos2", 2), 2, 8), "estribo")
        self.sp_r3 = self._ligar(inteiro(e.get("ramos3", 2), 2, 8), "estribo")
        self.sp_gr = self._ligar(inteiro(e.get("grampos", 0), 0, 8), "estribo")
        for rot, w in (("Ø do estribo", self.cb_et), ("Espaçamento s", self.sp_s),
                       ("Espaçamento nas pontas", self.sp_se), ("Comprimento das pontas", self.sp_le),
                       ("Ramos (cortante V2)", self.sp_r2), ("Ramos (cortante V3)", self.sp_r3),
                       ("Grampos (ramos a mais em V2)", self.sp_gr)):
            f.addRow(rot, w)
        self.f_est = f

    # ---- reações ----------------------------------------------------------------------------------------------
    def eventFilter(self, w, ev):
        if ev.type() == QEvent.FocusIn and w in self._foco:
            self.desenho.focar(self._foco[w])
        return super().eventFilter(w, ev)

    def forma(self) -> str:
        return FORMAS[self.cb_forma.currentText()]

    def _forma(self):
        circ, pilar = self.forma() == "Circle", self.elemento == "pilar"
        vis = {self.f_secao: {self.sp_b: not circ, self.sp_h: not circ, self.sp_d: circ},
               self.f_long: {self.sp_nb: pilar and not circ, self.sp_nh: pilar and not circ,
                             self.cb_dc: pilar and not circ, self.cb_df: pilar and not circ,
                             self.sp_nc: circ, self.cb_dcirc: circ, self.tab: not pilar},
               self.f_est: {self.sp_r3: not circ, self.sp_gr: not circ}}
        for f, ws in vis.items():
            for w, sim in ws.items():
                f.setRowVisible(w, sim)
        self.f_est.setRowVisible(self.cb_tipo, circ)
        self.atualizar()

    def _classe(self):
        nm = norma(norma_do_modelo(self.m))
        c = nm.cobrimento(self.cb_classe.currentText(), self.elemento)
        for w in (self.sp_cs, self.sp_ci, self.sp_cl):
            w.setValue(c)

    def _dividir(self):
        self.tab.definir(AR.dividir_camadas(self.armadura(), self.dims()[0])["camadas"])
        self.atualizar()

    def _repor(self):
        self.conc["extras"], self.conc["removidas"] = [], []
        self.atualizar()

    def _clique(self, y: float, z: float):
        b, h = self.dims()
        d = self.cb_dcirc.currentData() if self.forma() == "Circle" else (
            self.cb_df.currentData() if self.elemento == "pilar" else 10.0)
        novo = AR.alternar_barra(self.armadura(), self.forma(), b, h, y, z, d)
        self.conc["extras"], self.conc["removidas"] = novo["extras"], novo["removidas"]
        self.atualizar()

    # ---- dados ------------------------------------------------------------------------------------------------
    def dims(self) -> tuple[float, float]:
        if self.forma() == "Circle":
            return self.sp_d.value(), self.sp_d.value()
        return self.sp_b.value(), self.sp_h.value()

    def armadura(self) -> dict:
        c = copy.deepcopy(self.conc)
        c.update(cobrimento={"sup": self.sp_cs.value(), "inf": self.sp_ci.value(), "lat": self.sp_cl.value()},
                 agregado=self.sp_ag.value(), classe=self.cb_classe.currentText(), aco_long=self.cb_aco.currentText(),
                 aco_estribo=self.cb_acoe.currentText(), modo=self.cb_modo.currentData(),
                 fissurada=self.cb_fiss.currentText())
        c["estribo"] = {"d": self.cb_et.currentData(), "s": self.sp_s.value(), "s_ext": self.sp_se.value(),
                        "L_ext": self.sp_le.value(), "ramos2": self.sp_r2.value(), "ramos3": self.sp_r3.value(),
                        "grampos": self.sp_gr.value()}
        if self.forma() == "Circle" and self.cb_tipo.currentText() == "Espiral":
            c["estribo"]["tipo"] = "Spiral"
        if self.elemento == "pilar":
            circ = self.forma() == "Circle"
            c["pilar"] = {"n_b": self.sp_nb.value(), "n_h": self.sp_nh.value(), "d_canto": self.cb_dc.currentData(),
                          "d_face": self.cb_dcirc.currentData() if circ else self.cb_df.currentData(),
                          "n_circ": self.sp_nc.value()}
            c.pop("camadas", None)
        else:
            c["camadas"] = self.tab.camadas()
            c.pop("pilar", None)
        return c

    def nome(self) -> str:
        b, h = self.dims()
        return self.ed_nome.text().strip() or SC.nome_sugerido(self.forma(), b, h, self.elemento,
                                                                 self.cb_conc.currentText())

    def secao(self) -> dict:
        b, h = self.dims()
        return SC.montar(self.nome(), self.forma(), b, h, self.cb_conc.currentText(), self.armadura(),
                         self.cb_fiss.currentText())

    def atualizar(self, *_):
        if not hasattr(self, "avisos"):
            return
        b, h = self.dims()
        try:
            s = self.secao()
        except ValueError:
            return
        c = s["Concreto"]
        el = "Pilar" if self.elemento == "pilar" else "Viga"
        med = f"Ø{AR.fmt(h)}" if self.forma() == "Circle" else f"{AR.fmt(b)} × {AR.fmt(h)}"
        self.desenho.definir(self.forma(), b, h, c, f"{el} {med} — {self.nome()}")
        ctx = DT.contexto(s, self.m)
        rho = ctx["As"] / ctx["Ac"] if ctx["Ac"] else 0.0
        self.rho.definir(rho / 0.04, f"As = {ctx['As']:.0f} mm² · ρ = {100 * rho:.2f} %")
        self.lb_barras.setText(f"{len(ctx['barras'])} barras ({AR.contar(d for *_, d in ctx['barras'])}) — "
                               "clique no desenho para pôr ou tirar uma barra")
        self.avisos.definir(DT.avisos(s, self.m))

    def accept(self):
        """OK: nome que não pode ir para o .$2k (aspas, ;, |, só número…) avisa e o diálogo fica aberto (erros-45)."""
        from nucleo.renomear import motivo_nome
        nome = self.nome()
        if nome != self.nome_original and motivo_nome(nome):
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, self.windowTitle(), motivo_nome(nome))
            return
        super().accept()

    def aplicar(self, barras=()) -> str:
        """Grava a seção no modelo e atribui às barras dadas; devolve o nome."""
        s = self.secao()
        nome = SC.criar(self.m, s["SectionName"], s["Shape"], float(s["t2"]), float(s["t3"]), s["Material"],
                        s["Concreto"], s["Concreto"].get("fissurada"))
        if barras:
            SC.atribuir(self.m, barras, nome)
        return nome
