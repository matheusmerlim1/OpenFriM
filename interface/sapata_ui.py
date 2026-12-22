"""Janela "Sapata (fundação)" (22/dez): todos os dados da sapata isolada — geometria (A, B, h, h0, pilar a0 × b0,
pedestal, aterro), solo e concreto (σadm, γs, μ, fck, cobrimentos, molas kv) e a armadura com controle completo
(bitola e espaçamento OU quantidade em cada direção, malha superior, arranques, ganchos, automático) —, o desenho
interativo e animado (interface/sapata_desenho; o campo em foco realça a cota dele) e, se já há análise, as razões
de cada verificação em barras que enchem e os avisos deslizando. Os dados valem para todos os nós escolhidos."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout,
                               QLabel, QSpinBox, QVBoxLayout, QWidget)

from interface import sapata_anim as AN
from interface.esboco.paineis import _spin, estreitar
from interface.sapata_desenho import DesenhoSapata
from nucleo import sapatas_dados as D

TITULO = "Sapata (fundação)"
# chave → (rótulo, mín, máx, sufixo, casas, cota do desenho)
GEOMETRIA = (("A", "Largura A (em X)", 0, 1e5, " mm", 0, "A"), ("B", "Comprimento B (em Y)", 0, 1e5, " mm", 0, "B"),
             ("h", "Altura h (na face do pilar)", 50, 1e4, " mm", 0, "h"),
             ("h0", "Altura na borda h0", 0, 1e4, " mm", 0, "h0"),
             ("a0", "Pilar a0 (em X)", 0, 1e4, " mm", 0, "a0"), ("b0", "Pilar b0 (em Y)", 0, 1e4, " mm", 0, "b0"),
             ("hs", "Aterro sobre a sapata hs", 0, 1e4, " mm", 0, "hs"))
PEDESTAL = (("ap", "Pedestal ap (em X)", 1, 1e4, " mm", 0, "a0"), ("bp", "Pedestal bp (em Y)", 1, 1e4, " mm", 0, "b0"),
            ("hp", "Altura do pedestal hp", 1, 1e4, " mm", 0, "hp"))
SOLO = (("sigma", "Tensão admissível do solo σadm", 1, 1e4, " kPa", 0, None),
        ("gs", "Peso específico do solo γs", 0, 30, " kN/m³", 1, None),
        ("mu", "Atrito solo–concreto μ", 0, 1.5, "", 2, None), ("fck", "Concreto fck", 15, 90, " MPa", 0, None),
        ("c_inf", "Cobrimento inferior", 20, 150, " mm", 0, None), ("c_lat", "Cobrimento lateral", 20, 150, " mm", 0,
                                                                     None),
        ("kv", "Coeficiente de reação kv", 1, 1e7, " kN/m³", 0, None))
MARCAR = (("ped", "Pedestal (pescoço) entre o nó e a sapata"),
          ("auto_dim", "Dimensionar automaticamente (A × B e h pela σadm)"),
          ("molas", "Apoio elástico (molas)"), ("sup", "Malha superior"),
          ("gancho", "Ganchos nas pontas das barras"), ("auto_arm", "Dimensionar a armadura (bitola e espaçamento)"))


def _bitolas(atual: float, sem: bool = False) -> QComboBox:
    w = QComboBox()
    if sem:
        w.addItem("sem arranques", 0.0)
    for b in D.BITOLAS:
        w.addItem(f"Ø{b:g}".replace(".", ","), b)
    w.setCurrentIndex(max(0, w.findData(float(atual))))
    estreitar(w)
    return w


def _inteiro(v: int, txt: str) -> QSpinBox:
    w = QSpinBox()
    w.setRange(0, 200)
    w.setValue(int(v))
    w.setSpecialValueText(txt)
    return w


class _Foco(QObject):
    """Campo em foco → a cota dele pulsa no desenho."""

    def __init__(self, desenho, cotas: dict):
        super().__init__(desenho)
        self.desenho, self.cotas = desenho, cotas

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.FocusIn and obj in self.cotas:
            self.desenho.destacar(self.cotas[obj])
        elif ev.type() == QEvent.FocusOut and obj in self.cotas:
            self.desenho.destacar(None)
        return False


class BarraRazao(QWidget):
    """Razão de uma verificação: barra que enche (animada) até min(r, 1,5)/1,5; vermelha acima de 1."""

    def __init__(self, texto: str, razao: float | None, pai=None):
        super().__init__(pai)
        self.texto, self.razao, self.t = texto, razao, 0.0
        self.setMinimumHeight(self.fontMetrics().height() + 6)
        self.anim = AN.Animacao(self, 350, self._passo)
        self.anim.iniciar()

    def _passo(self, t):
        self.t = t
        self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        w, h = self.width(), self.height()
        r = self.razao
        larg = 0.42 * w
        p.setPen(self.palette().color(self.palette().ColorRole.WindowText))
        p.drawText(0, 0, int(w - larg - 60), h, Qt.AlignVCenter | Qt.AlignLeft, self.texto)
        x0 = w - larg - 52
        p.setPen(Qt.NoPen)
        p.setBrush(self.palette().color(self.palette().ColorRole.Base).darker(115))
        p.drawRect(int(x0), 3, int(larg), h - 6)
        if r is not None:
            f = min(r if r == r else 1.5, 1.5) / 1.5 * self.t
            p.setBrush(QColor("#2e7d32" if r <= 1.0 else "#d32f2f"))
            p.drawRect(int(x0), 3, int(larg * f), h - 6)
        p.setPen(self.palette().color(self.palette().ColorRole.WindowText))
        txt = "–" if r is None else ("∞" if r == float("inf") else f"{r:.2f}".replace(".", ","))
        p.drawText(int(w - 48), 0, 48, h, Qt.AlignVCenter | Qt.AlignRight, txt)
        p.end()


class DialogoSapata(QDialog):
    """Dados da sapata; valores() devolve o dicionário de nucleo/sapatas_dados (campos de PADRAO).
    resultado = um item de nucleo/sapatas.resultados (mostra as razões e o diagrama de tensões)."""

    def __init__(self, pai=None, dados: dict | None = None, resultado: dict | None = None, pilar=None):
        super().__init__(pai)
        self.setWindowTitle(TITULO)
        self.setMinimumWidth(980)
        d = D.normalizar(dados) if dados else dict(D.PADRAO)
        self.res, self.pilar = resultado, pilar or (0.0, 0.0)
        v = QVBoxLayout(self)
        aj = QLabel("Os dados valem para todos os nós de apoio escolhidos. A sapata não entra na malha (como no "
                    "SAP2000): é verificada depois da análise com a reação do apoio — tabela Footings - Checks "
                    "(Ctrl+T), log e memória de cálculo.")
        aj.setWordWrap(True)
        v.addWidget(aj)
        h = QHBoxLayout()
        v.addLayout(h)
        col = QVBoxLayout()
        h.addLayout(col, 3)
        self.w: dict = {}
        self.desenho = DesenhoSapata()
        cotas = {}
        g1, f1 = self._grupo("Geometria", col)
        for spec in GEOMETRIA:
            cotas[self._spin(f1, spec, d)] = spec[6]
        for k, txt in MARCAR[:2]:
            self._marcar(f1, k, txt, d)
        for spec in PEDESTAL:
            cotas[self._spin(f1, spec, d)] = spec[6]
        self.w["a0"].setSpecialValueText("automático")
        self.w["b0"].setSpecialValueText("automático")
        g2, f2 = self._grupo("Solo e concreto", col)
        for spec in SOLO:
            self._spin(f2, spec, d)
        self._marcar(f2, "molas", MARCAR[2][1], d)
        g3, f3 = self._grupo("Armadura", col)
        for k, nome in (("a", "A"), ("b", "B")):
            self.w["phi_" + k] = _bitolas(d["phi_" + k])
            f3.addRow(f"Barras em {nome} — bitola", self.w["phi_" + k])
            self._spin(f3, ("s_" + k, f"Barras em {nome} — espaçamento", 0, 1000, " mm", 0, None), d)
            self.w["n_" + k] = _inteiro(d["n_" + k], "pelo espaçamento")
            f3.addRow(f"Barras em {nome} — quantidade", self.w["n_" + k])
        self._marcar(f3, "sup", MARCAR[3][1], d)
        self.w["phi_sup"] = _bitolas(d["phi_sup"])
        f3.addRow("Malha superior — bitola", self.w["phi_sup"])
        self._spin(f3, ("s_sup", "Malha superior — espaçamento", 50, 1000, " mm", 0, None), d)
        self.w["phi_arr"] = _bitolas(d["phi_arr"], sem=True)
        f3.addRow("Arranques — bitola", self.w["phi_arr"])
        self.w["n_arr"] = _inteiro(d["n_arr"], "sem arranques")
        f3.addRow("Arranques — quantidade", self.w["n_arr"])
        for k, txt in MARCAR[4:]:
            self._marcar(f3, k, txt, d)
        self.lb_arm = QLabel("")
        self.lb_arm.setWordWrap(True)
        f3.addRow(self.lb_arm)
        dir_ = QVBoxLayout()
        h.addLayout(dir_, 2)
        dir_.addWidget(self.desenho, 1)
        self.caixa_res = QGroupBox("Verificações (depois da análise)")
        QVBoxLayout(self.caixa_res)
        dir_.addWidget(self.caixa_res)
        self.lb_aviso = QLabel("")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.setStyleSheet("color: #b35900;")
        v.addWidget(self.lb_aviso)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.foco = _Foco(self.desenho, cotas)
        for wd in cotas:
            wd.installEventFilter(self.foco)
        for wd in self.w.values():
            sinal = getattr(wd, "valueChanged", None) or getattr(wd, "toggled", None)
            if isinstance(wd, QComboBox):
                sinal = wd.currentIndexChanged
            sinal.connect(lambda *_: self._atualizar())
        from interface.dica_campos import instalar
        instalar(self)
        self._mostrar_resultado()
        self._atualizar()

    def _grupo(self, titulo, col):
        g = QGroupBox(titulo)
        f = QFormLayout(g)
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        col.addWidget(g)
        return g, f

    def _spin(self, f, spec, d):
        k, rot, mn, mx, suf, dec, _ = spec
        w = self.w[k] = _spin(mn, mx, suf, dec, float(d[k]))
        f.addRow(rot, w)
        return w

    def _marcar(self, f, k, txt, d):
        w = self.w[k] = QCheckBox(txt)
        w.setChecked(bool(d[k]))
        f.addRow(w)

    def valores(self) -> dict:
        out = {}
        for k, w in self.w.items():
            if isinstance(w, QCheckBox):
                out[k] = w.isChecked()
            elif isinstance(w, QComboBox):
                out[k] = float(w.currentData())
            else:
                out[k] = w.value()
        return out

    def _atualizar(self):
        v = self.valores()
        f = self.w
        for k in ("ap", "bp", "hp"):
            f[k].setEnabled(v["ped"])
        for k in ("phi_sup", "s_sup"):
            f[k].setEnabled(v["sup"])
        f["kv"].setEnabled(v["molas"])
        f["s_a"].setEnabled(v["n_a"] == 0)
        f["s_b"].setEnabled(v["n_b"] == 0)
        f["n_arr"].setEnabled(v["phi_arr"] > 0)
        try:
            s = D.normalizar(v)
            self.lb_arm.setText(f"{D.texto_armadura(s)} — {D.n_barras(s, 'a')} barras em A, {D.n_barras(s, 'b')} "
                                "em B")
            self.lb_aviso.setText(self._aviso_res())             # avisos do resultado continuam à vista
        except ValueError as e:
            self.lb_aviso.setText(str(e))
        a0 = v["a0"] or self.pilar[0] or 400.0
        b0 = v["b0"] or self.pilar[1] or 400.0
        dd = {**v, "a0_ef": a0, "b0_ef": b0}
        if self.res and self.res.get("caso"):
            pr = self.res["caso"]["pr"]
            dd["pressao"] = {"plano": pr["plano"], "smax": pr["smax"], "combo": self.res["combo"]}
        self.desenho.definir(dd)

    def _mostrar_resultado(self):
        from nucleo import sapatas_verif as V
        lay = self.caixa_res.layout()
        if not self.res:
            lay.addWidget(QLabel("Rode a análise para ver as razões de cada verificação."))
            return
        self.barras = [BarraRazao(V.NOMES[k], self.res["razoes"].get(k)) for k in V.CHAVES
                       if self.res["razoes"].get(k) is not None]
        for b in self.barras:
            lay.addWidget(b)
        if self.res.get("avisos"):
            self.lb_aviso.setText(self._aviso_res())
            self.lb_aviso.setMaximumHeight(0)
            alvo = self.lb_aviso.sizeHint().height() + 20
            self.a_aviso = AN.Animacao(self, 300, lambda t: self.lb_aviso.setMaximumHeight(int(alvo * t)))
            self.a_aviso.iniciar()

    def _aviso_res(self) -> str:
        av = (self.res or {}).get("avisos")
        return "Atenção: " + "; ".join(av) if av else ""

    def terminar(self):
        """Animações no estado final (testes)."""
        self.desenho.terminar()
        for b in getattr(self, "barras", []):
            b.anim.terminar()
        if getattr(self, "a_aviso", None) is not None:
            self.a_aviso.terminar()
