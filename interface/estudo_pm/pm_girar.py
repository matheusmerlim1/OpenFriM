"""PropertyManager Girar perfil (pedido de 19/dez): escolher uma ou várias barras na vista (clique; clicar de novo
tira) e girar o perfil em torno do eixo da barra — como Assign › Frame › Local Axes do SAP2000 e o "Ângulo de
rotação" do SOLIDWORKS —, com atalhos +90°/−90°/180°, ponto de inserção opcional e prévia laranja na vista 3D.
Abre pela faixa (2 Perfil › Girar perfil) ou pelo botão direito sobre um perfil. Núcleo: nucleo.giro_barra."""
from __future__ import annotations
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton,
    QRadioButton, QVBoxLayout)
from nucleo import giro_barra as GB
from interface.estudo_pm.textos import _spin

COR_PREVIA = "#ff9800"
ATALHOS = (("+90°", 90.0), ("−90°", -90.0), ("180°", 180.0))


def abrir_girar(j, barras=None):
    """Abre o painel com as barras dadas (None = as marcadas na vista/árvore) já escolhidas."""
    pre = list(barras) if barras is not None else (sorted(j.barras_realcadas()) if j.proj else [])
    j.abrir_pm("girar")
    j.pm.definir_selecao([f for f in pre if f in j.proj.sap.barras])


class GirarPMMixin:
    """Grupo Girar perfil do PropertyManager, prévia e aplicação. (parte de PainelPM)."""

    def _montar_girar(self, v):
        self.g_gir = QGroupBox("Girar perfil")
        k = QVBoxLayout(self.g_gir)
        h = QHBoxLayout()
        h.addWidget(QLabel("Ângulo"))
        self.sp_gir = _spin("°", -360.0, 360.0, 2)
        self.sp_gir.setSingleStep(15.0)
        self.sp_gir.setToolTip("Giro do perfil em torno do eixo da barra (eixo local 1), em graus decimais")
        h.addWidget(self.sp_gir, 1)
        k.addLayout(h)
        self.rb_gir_somar = QRadioButton("Somar ao ângulo de cada barra")
        self.rb_gir_final = QRadioButton("Ângulo final (o mesmo em todas)")
        self.rb_gir_somar.setChecked(True)
        grp = QButtonGroup(self)
        for rb in (self.rb_gir_somar, self.rb_gir_final):
            grp.addButton(rb)
            rb.toggled.connect(lambda *_: self._gir_mudou())
            k.addWidget(rb)
        g = QGridLayout()
        self.bt_gir = []
        for c, (txt, a) in enumerate(ATALHOS):
            b = QPushButton(txt)
            b.setToolTip(f"Gira mais {txt} (somado ao valor do campo)")
            b.clicked.connect(lambda *_, a=a: self.atalho_girar(a))
            g.addWidget(b, 0, c)
            self.bt_gir.append(b)
        zero = QPushButton("Zerar")
        zero.setToolTip("Campo em 0° (somar: nada muda; final: perfil na posição padrão do SAP2000)")
        zero.clicked.connect(lambda: self.sp_gir.setValue(0.0))
        g.addWidget(zero, 0, len(ATALHOS))
        self.bt_gir.append(zero)
        k.addLayout(g)
        h2 = QHBoxLayout()
        h2.addWidget(QLabel("Inserção"))
        self.cb_gir_card = QComboBox()
        self.cb_gir_card.setToolTip("Ponto da seção por onde passa o eixo da barra (ponto cardinal do SAP2000)")
        from nucleo.edicao.constantes import INSERCAO
        self.cb_gir_card.addItem("(manter a de cada barra)", None)
        for nm, c in INSERCAO.items():
            self.cb_gir_card.addItem(nm, c)
        h2.addWidget(self.cb_gir_card, 1)
        k.addLayout(h2)
        self.lb_gir = QLabel()
        self.lb_gir.setWordWrap(True)
        k.addWidget(self.lb_gir)
        self.sp_gir.valueChanged.connect(lambda *_: self._gir_mudou())
        self.cb_gir_card.currentIndexChanged.connect(lambda *_: self._gir_mudou())
        v.addWidget(self.g_gir)

    # ---- estado ----------------------------------------------------------------------------------------------
    def _gir_barras(self) -> list[int]:
        return [e for e in self.sel if not isinstance(e, tuple) and self.m is not None and e in self.m.barras]

    def parametros_girar(self) -> dict:
        """{"ang" ou "delta", "cardinal"} do painel, para nucleo.giro_barra."""
        a = float(self.sp_gir.value())
        par = {"ang": a % 360.0} if self.rb_gir_final.isChecked() else {"delta": a}
        par["cardinal"] = self.cb_gir_card.currentData()
        return par

    def _gir_preencher(self):
        for w in (self.sp_gir, self.cb_gir_card, self.rb_gir_somar):
            w.blockSignals(True)
        self.sp_gir.setValue(0.0)
        self.cb_gir_card.setCurrentIndex(0)
        self.rb_gir_somar.setChecked(True)
        for w in (self.sp_gir, self.cb_gir_card, self.rb_gir_somar):
            w.blockSignals(False)
        self._gir_resumo()

    def atalho_girar(self, a: float):
        """+90/−90/180: soma ao valor do campo (no modo final, fica entre 0 e 360°)."""
        v = self.sp_gir.value() + a
        v = v % 360.0 if self.rb_gir_final.isChecked() else (v if abs(v) < 360.0 else v % 360.0)
        self.sp_gir.setValue(v)

    def _gir_mudou(self):
        if self.modo != "girar":
            return
        self._gir_resumo()
        self.selecao_mudou.emit()                             # a vista redesenha a prévia

    def _gir_resumo(self):
        if self.modo != "girar" or self.m is None:
            return
        fs = self._gir_barras()
        txt = GB.resumo(self.m, fs)
        if fs:
            novos = sorted({round(GB.novo_angulo(self.m, f, **{k: v for k, v in self.parametros_girar().items()
                                                                 if k != "cardinal"}), 3) for f in fs})
            txt += " → <b>" + ", ".join(f"{a:g}°" for a in novos[:6]) + ("…" if len(novos) > 6 else "") + \
                   "</b> (prévia em laranja)"
        self.lb_gir.setText(txt)

    # ---- vista e aplicar -------------------------------------------------------------------------------------
    def desenhar_previa_girar(self, pl):
        """Sólido laranja translúcido das barras escolhidas já giradas (o modelo só muda no ✓)."""
        fs = self._gir_barras()
        if not fs:
            return None
        from interface.perfil_ui import desenhar_solido, malha_perfis
        return desenhar_solido(pl, malha_perfis(GB.previa(self.m, fs, **self.parametros_girar())), COR_PREVIA,
                               opacidade=0.6, nome="previa_giro")

    def aplicar_girar(self) -> str:
        fs = self._gir_barras()
        par = self.parametros_girar()
        r = GB.girar(self.m, fs, **par)
        quanto = f"ângulo {par['ang']:g}°" if "ang" in par else f"{par['delta']:+g}°"
        msg = f"Girar perfil ({quanto}): {len(r['barras'])} barra(s)"
        if r["features"]:
            msg += f"; guardado em {', '.join(r['features'])} (vale para o tubo inteiro e fica ao refazer)"
        return msg + " — Ctrl+Z desfaz."
