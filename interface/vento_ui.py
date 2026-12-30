"""Janela "Vento NBR 6123" (aba 5 Fixações e cargas): o vento entra como força nas barras — escolhe a velocidade
básica e os fatores S1, S2 (categoria e classe) e S3, a direção, o plano atingido e os perfis atingidos. Mostra q no
topo e quantas barras recebem carga antes de aplicar."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton,
                               QVBoxLayout)

from interface.numero_tela import num, sig
from nucleo import vento_nbr6123 as V

TODOS = "Todas as barras atingidas"


def _spin(v, lo, hi, dec=2, suf=""):
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setDecimals(dec)
    w.setValue(v)
    if suf:
        w.setSuffix(" " + suf)
    return w


def _largura_itens(cb) -> int:
    """Largura para o maior item da lista como está na tela (no idioma da interface): texto + seta e margens do
    estilo (sizeFromContents, como o próprio QComboBox)."""
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import QStyle, QStyleOptionComboBox
    from interface.idioma_qt import exibido
    fm = cb.fontMetrics()
    larg = max((fm.horizontalAdvance(exibido(cb, "itemText", k)) for k in range(cb.count())), default=0)
    op = QStyleOptionComboBox()
    cb.initStyleOption(op)
    return cb.style().sizeFromContents(QStyle.CT_ComboBox, op, QSize(larg + 8, fm.height()), cb).width()


class DialogoVento(QDialog):
    def __init__(self, pai, m, dados: dict | None = None, escolhidas: list[int] | None = None):
        """escolhidas = barras escolhidas na vista (botão "Escolher na vista…"); None = automático."""
        super().__init__(pai)
        self.m = m
        self.escolhidas = [f for f in (escolhidas or []) if f in m.barras]
        self.pedir_selecao = False
        self.setWindowTitle("Vento — ABNT NBR 6123")
        self.resize(760, 560)
        d = dict(dados or {})
        P = np.array(list(m.juntas.values()))
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        # ---- pressão dinâmica
        g1 = QGroupBox("Pressão dinâmica  q = 0,613·Vk²,  Vk = V0·S1·S2·S3")
        f1 = QFormLayout(g1)
        self.sp_v0 = _spin(float(d.get("V0", 35)), 10, 100, 1, "m/s")
        f1.addRow("V0 (isopletas, 5.1):", self.sp_v0)
        self.sp_s1 = _spin(float(d.get("S1", 1.0)), 0.5, 2.0, 2)
        f1.addRow("S1 topográfico (5.2):", self.sp_s1)
        self.cb_cat = QComboBox()
        for k, t in V.CATEGORIAS.items():
            self.cb_cat.addItem(t, k)
        self.cb_cat.setCurrentIndex(list(V.CATEGORIAS).index(d.get("categoria", "II")))
        f1.addRow("Categoria (S2, 5.3.1):", self.cb_cat)
        self.cb_cls = QComboBox()
        for k, t in V.CLASSES.items():
            self.cb_cls.addItem(t, k)
        dim = float(np.ptp(P[:, :2], axis=0).max()) / 1e3 if len(P) else 0.0
        self.cb_cls.setCurrentIndex("ABC".index(d.get("classe", "A" if dim <= 20 else "B" if dim <= 50 else "C")))
        f1.addRow("Classe (S2, 5.3.2):", self.cb_cls)
        self.cb_s3 = QComboBox()
        self.cb_s3.addItems(list(V.S3_GRUPOS))
        self.cb_s3.setCurrentIndex(int(d.get("s3_idx", 1)))
        f1.addRow("S3 estatístico (Tab. 3):", self.cb_s3)
        self.sp_terreno = _spin(float(d.get("cota_terreno", P[:, 2].min() if len(P) else 0)), -1e6, 1e6, 0, "mm")
        f1.addRow("Cota do terreno (z do modelo):", self.sp_terreno)
        h.addWidget(g1, 1)
        # ---- coeficientes
        g2 = QGroupBox("Coeficientes de força (7.1–7.3)")
        f2 = QFormLayout(g2)
        self.cb_modo = QComboBox()
        for k, t in V.MODOS_CA.items():
            self.cb_modo.addItem(t, k)
        self.cb_modo.setCurrentIndex(list(V.MODOS_CA).index(d.get("modo_ca", "nbr")))
        f2.addRow("Ca:", self.cb_modo)
        self.sp_ca = _spin(float(d.get("ca", 2.0)), 0.1, 5.0, 2)
        self.lb_ca = QLabel()
        f2.addRow(self.lb_ca, self.sp_ca)
        self.ck_k = QCheckBox("Fator K de comprimento finito (Tab. 11, pela relação l/c)")
        self.ck_k.setChecked(bool(d.get("usar_k", True)))
        f2.addRow(self.ck_k)
        self.lb_ajuda = QLabel("Barras circulares: Ca pela Tab. 13 conforme Re = 70 000·Vk·d (1,2 subcrítico). "
                               "Faces planas: Cx da Tab. 12 conforme a forma (I, U, L…) e o ângulo do vento. "
                               "Força = Ca·K·q·c·sen θ por metro, com c = largura do perfil vista pelo vento.")
        self.lb_ajuda.setWordWrap(True)
        self.lb_ajuda.setStyleSheet("color: gray;")
        f2.addRow(self.lb_ajuda)
        h.addWidget(g2, 1)
        v.addLayout(h)
        # ---- onde aplica
        g3 = QGroupBox("Onde o vento atua")
        f3 = QHBoxLayout(g3)
        col = QFormLayout()
        self.cb_dir = QComboBox()
        self.cb_dir.addItems(list(V.DIRECOES))
        self.cb_dir.setCurrentText(d.get("direcao", "+X"))
        col.addRow("Direção do vento:", self.cb_dir)
        self.cb_plano = QComboBox()
        col.addRow("Plano atingido:", self.cb_plano)
        self.ed_padrao = QLineEdit()
        col.addRow("Padrão de carga:", self.ed_padrao)
        self.ck_subst = QCheckBox("Substituir as cargas que já estão neste padrão")
        self.ck_subst.setChecked(bool(d.get("substituir", True)))
        col.addRow(self.ck_subst)
        f3.addLayout(col, 1)
        cp = QVBoxLayout()                                       # barras atingidas: automático ou escolhidas (10/dez)
        cp.addWidget(QLabel("Barras atingidas:"))
        self.rb_auto = QRadioButton("Automático — todas as barras que o vento atinge (no plano escolhido)")
        self.rb_sel = QRadioButton("Só as barras que eu escolher na vista")
        grp = QButtonGroup(self)
        grp.addButton(self.rb_auto)
        grp.addButton(self.rb_sel)
        (self.rb_sel if self.escolhidas else self.rb_auto).setChecked(True)
        self.rb_sel.setEnabled(bool(self.escolhidas))
        self.lb_sel = QLabel()
        self.lb_sel.setWordWrap(True)
        self.bt_escolher = QPushButton("Escolher na vista…")
        self.bt_escolher.setToolTip("Fecha esta janela e abre a seleção de barras na vista (como o Membro "
                                    "estrutural); ✓ volta aqui com as barras escolhidas")
        self.bt_escolher.clicked.connect(self._escolher_na_vista)
        for w in (self.rb_auto, self.rb_sel, self.lb_sel, self.bt_escolher):
            cp.addWidget(w)
        cp.addStretch(1)
        f3.addLayout(cp, 1)
        v.addWidget(g3, 1)
        self.lb_previa = QLabel()
        self.lb_previa.setWordWrap(True)
        v.addWidget(self.lb_previa)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bt_ok = bb.button(QDialogButtonBox.Ok)
        self.bt_ok.setText("Aplicar")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self._padrao_auto = True
        self.ed_padrao.textEdited.connect(lambda _: setattr(self, "_padrao_auto", False))
        for w in (self.sp_v0, self.sp_s1, self.sp_terreno, self.sp_ca):
            w.valueChanged.connect(self._previa)
        for w in (self.cb_cat, self.cb_cls, self.cb_s3, self.cb_plano):
            w.currentIndexChanged.connect(self._previa)
        self.cb_modo.currentIndexChanged.connect(self._modo)
        self.ck_k.toggled.connect(self._previa)
        self.cb_dir.currentIndexChanged.connect(self._direcao)
        self.rb_auto.toggled.connect(self._direcao)
        for cb in self.findChildren(QComboBox):                    # textos longos não alargam a janela
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(24)
        for f in (f1, f2):                          # r50: rótulo em cima do campo — a lista tem o texto inteiro
            f.setRowWrapPolicy(QFormLayout.WrapAllRows)  # (cortava em 235 px: "II — campo aberto plano, poucos ob")

        self._modo()
        self._direcao()
        from interface.ordem_tab import ligar as ligar_tab
        ligar_tab(self)                                             # Tab na ordem da tela (UX A18)

    def showEvent(self, ev):
        """r50: listas com a largura do maior item, medida já com a fonte da tela (antes de aparecer, a menor)."""
        for cb in (self.cb_cat, self.cb_cls, self.cb_s3, self.cb_modo):
            cb.setMinimumWidth(_largura_itens(cb))
        super().showEvent(ev)

    # ---- leitura
    def secoes(self) -> list[str]:
        """Perfis das barras consideradas: todos (automático) ou só os das barras escolhidas."""
        if self.rb_sel.isChecked():
            return sorted({self.m.barras[f]["secao"] for f in self.escolhidas})
        return sorted({b["secao"] for b in self.m.barras.values()})

    def _escolher_na_vista(self):
        self.pedir_selecao = True
        self.accept()

    def param(self) -> V.ParamVento:
        return V.ParamVento(V0=self.sp_v0.value(), S1=self.sp_s1.value(), categoria=self.cb_cat.currentData(),
                            classe=self.cb_cls.currentData(), S3=V.S3_GRUPOS[self.cb_s3.currentText()],
                            cota_terreno=self.sp_terreno.value(), modo_ca=self.cb_modo.currentData(),
                            ca=self.sp_ca.value(), usar_k=self.ck_k.isChecked())

    def direcao(self) -> str:
        return self.cb_dir.currentText()

    def plano(self) -> float | None:
        return self.cb_plano.currentData()

    def padrao(self) -> str:
        return self.ed_padrao.text().strip() or V.nome_padrao(self.direcao())

    def barras(self) -> list[int]:
        fs = V.barras_do_plano(self.m, self.direcao(), self.plano(), set(self.secoes()))
        if self.rb_sel.isChecked():
            esc = set(self.escolhidas)
            fs = [f for f in fs if f in esc]
        return fs

    def dados(self) -> dict:
        p = self.param()
        return {"V0": p.V0, "S1": p.S1, "categoria": p.categoria, "classe": p.classe,
                "s3_idx": self.cb_s3.currentIndex(), "cota_terreno": p.cota_terreno, "modo_ca": p.modo_ca,
                "ca": p.ca, "usar_k": p.usar_k, "direcao": self.direcao(), "substituir": self.ck_subst.isChecked()}

    def descricao(self) -> str:
        p = self.param()
        return (f"V0 = {p.V0:g} m/s, S1 = {p.S1:g}, cat. {p.categoria} classe {p.classe}, S3 = {p.S3:g}, "
                f"vento {self.direcao()}, plano {self.cb_plano.currentText()}")

    # ---- reações da tela
    def _modo(self, *_):
        modo = self.cb_modo.currentData()
        self.sp_ca.setEnabled(modo != "n2891")
        self.lb_ca.setText("Cx faces planas (Tab. 12):" if modo == "nbr" else "Ca:")
        self._previa()

    def _direcao(self, *_):
        dir_ = self.direcao()
        eixo = "X" if "X" in dir_ else "Y"
        atual = self.cb_plano.currentData()
        self.cb_plano.blockSignals(True)
        self.cb_plano.clear()
        self.cb_plano.addItem(TODOS, None)
        for c in V.planos(self.m, dir_, set(self.secoes())):
            self.cb_plano.addItem(f"Plano {eixo} = {sig(c)} mm", c)
        k = self.cb_plano.findData(atual)
        self.cb_plano.setCurrentIndex(max(k, 0))
        self.cb_plano.blockSignals(False)
        if self._padrao_auto:
            self.ed_padrao.setText(V.nome_padrao(dir_))
        self._previa()

    def _previa(self, *_):
        fs = self.barras()
        p = self.param()
        P = np.array(list(self.m.juntas.values()))
        ztopo = (P[:, 2].max() - p.cota_terreno) / 1e3 if len(P) else 0.0
        S2, Vk, q = V.q_vento(max(ztopo, 0), p.V0, p.S1, p.categoria, p.classe, p.S3)
        w = np.array(V.DIRECOES[self.direcao()])
        expostas = [f for f in fs if V.largura_exposta(self.m, f, w)[0] > 0]
        self.lb_sel.setText(f"{len(self.escolhidas)} barra(s) escolhida(s) na vista." if self.escolhidas else
                            "Nenhuma barra escolhida — use “Escolher na vista…”.")
        self.lb_previa.setText(f"No topo (z = {num(ztopo, 2)} m): S2 = {num(S2, 3)}, Vk = {num(Vk, 2)} m/s, "
                               f"q = {q:.0f} N/m².  Barras atingidas: {len(expostas)} de {len(fs)} escolhidas "
                               "(as paralelas ao vento não recebem carga).")
        self.bt_ok.setEnabled(bool(expostas))

    def aplicar(self) -> list:
        return V.aplicar(self.m, self.padrao(), self.barras(), self.direcao(), self.param(),
                         self.ck_subst.isChecked())

    def _ok(self):
        if self.bt_ok.isEnabled():
            self.accept()
