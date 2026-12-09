"""Diálogo da figura de utilização: vista geral + detalhes escolhidos pelo usuário (grupo do SAP2000, a região que está
na tela agora, retângulo por coordenadas, região de maior U, barra selecionada), cada um com o seu título."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QVBoxLayout)

from nucleo import figura_razao as F

DESC = {"grupo": "grupo", "caixa": "retângulo", "barras": "barras", "maior_u": "região de maior U"}


class DialogoFigura(QDialog):
    def __init__(self, pai, m, razoes: dict, fontes: list | None = None, barras_na_tela=None, barra_sel=None):
        super().__init__(pai)
        self.m, self.razoes = m, razoes
        self.barras_na_tela = barras_na_tela            # função () → barras visíveis na vista agora
        self.barra_sel = barra_sel
        self.setWindowTitle("Figura de utilização — vistas")
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.cb_plano = QComboBox()
        for p, t in (("auto", "Automático (planta; pórtico plano: a elevação)"), ("XY", "Planta XY"),
                     ("XZ", "Elevação XZ"), ("YZ", "Elevação YZ")):
            self.cb_plano.addItem(t, p)
        f.addRow("Plano", self.cb_plano)
        self.ck_geral = QCheckBox("Vista geral")
        self.ck_geral.setChecked(True)
        self.ed_geral = QLineEdit("Planta geral")
        h = QHBoxLayout()
        h.addWidget(self.ck_geral)
        h.addWidget(self.ed_geral, 1)
        f.addRow(h)
        v.addLayout(f)
        v.addWidget(QLabel("Detalhes (cada um vira uma vista ao lado, com o título dado):"))
        self.lista = QListWidget()
        self.lista.setMinimumHeight(120)
        self.lista.itemDoubleClicked.connect(self._renomear)
        v.addWidget(self.lista)
        hb = QHBoxLayout()
        self.bt_tela = QPushButton("+ Região da vista atual")
        self.bt_tela.setToolTip("Aproxime a vista 3D na região do detalhe e clique: entram as barras que estão na tela")
        self.bt_grupo = QPushButton("+ Grupo…")
        self.bt_caixa = QPushButton("+ Retângulo…")
        self.bt_maior = QPushButton("+ Maior U")
        self.bt_sel = QPushButton("+ Barra selecionada")
        self.bt_tirar = QPushButton("Remover")
        for b in (self.bt_tela, self.bt_grupo, self.bt_caixa, self.bt_maior, self.bt_sel, self.bt_tirar):
            hb.addWidget(b)
        v.addLayout(hb)
        self.bt_grupo.setEnabled(bool(m.grupos))
        self.bt_tela.setEnabled(barras_na_tela is not None)
        self.bt_sel.setEnabled(barra_sel is not None)
        self.bt_tela.clicked.connect(lambda *_: self.add_tela())
        self.bt_grupo.clicked.connect(lambda *_: self.add_grupo())
        self.bt_caixa.clicked.connect(lambda *_: self.add_caixa())
        self.bt_maior.clicked.connect(lambda *_: self.adicionar({"tipo": "maior_u", "titulo": "Detalhe – maior utilização"}))
        self.bt_sel.clicked.connect(lambda *_: self.adicionar({"tipo": "barras", "barras": [barra_sel],
                                                               "titulo": f"Detalhe – barra {barra_sel}"}))
        self.bt_tirar.clicked.connect(lambda *_: self.lista.takeItem(self.lista.currentRow()))
        self.lb_aviso = QLabel()
        self.lb_aviso.setStyleSheet("color: #c62828;")
        v.addWidget(self.lb_aviso)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Gerar figura")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        for fo in fontes or []:
            self.adicionar(fo)

    def _texto(self, fo, n):
        return f"{fo['titulo']}   ({DESC[fo['tipo']]}{': ' + fo['grupo'] if fo['tipo'] == 'grupo' else ''}, {n} barra(s))"

    def adicionar(self, fo: dict) -> bool:
        vd = F.vista_detalhe(self.m, self.razoes, fo)
        if vd is None:
            self.lb_aviso.setText("Nenhuma barra nessa região/grupo.")
            return False
        self.lb_aviso.setText("")
        it = QListWidgetItem(self._texto(fo, len(vd["barras"])))
        it.setData(Qt.UserRole, dict(fo))
        self.lista.addItem(it)
        return True

    def _renomear(self, it):
        fo = it.data(Qt.UserRole)
        t, ok = QInputDialog.getText(self, "Título do detalhe", "Título", text=fo["titulo"])
        if ok and t.strip():
            fo["titulo"] = t.strip()
            it.setData(Qt.UserRole, fo)
            it.setText(self._texto(fo, len(F.vista_detalhe(self.m, self.razoes, fo)["barras"])))

    def add_tela(self, titulo: str = "Detalhe – região da vista"):
        fs = self.barras_na_tela() if self.barras_na_tela else []
        return self.adicionar({"tipo": "barras", "barras": list(fs), "titulo": titulo})

    def add_grupo(self, grupo: str | None = None):
        if grupo is None:
            grupo, ok = QInputDialog.getItem(self, "Grupo", "Grupo do SAP2000", sorted(self.m.grupos), 0, False)
            if not ok:
                return False
        return self.adicionar({"tipo": "grupo", "grupo": grupo, "titulo": f"Detalhe – {grupo}"})

    def add_caixa(self, caixa=None, plano: str | None = None):
        plano = plano or (self.cb_plano.currentData() if self.cb_plano.currentData() != "auto"
                          else F.plano_automatico(self.m))
        if caixa is None:
            d = QDialog(self)
            d.setWindowTitle("Retângulo do detalhe (mm)")
            fl = QFormLayout(d)
            sp = []
            for nome in ("u mín", "u máx", "v mín", "v máx"):
                s = QDoubleSpinBox()
                s.setRange(-1e8, 1e8)
                s.setDecimals(0)
                fl.addRow(f"{nome} ({plano})", s)
                sp.append(s)
            bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            bb.accepted.connect(d.accept)
            bb.rejected.connect(d.reject)
            fl.addRow(bb)
            if not d.exec():
                return False
            caixa = tuple(s.value() for s in sp)
        return self.adicionar({"tipo": "caixa", "caixa": list(caixa), "plano": plano, "titulo": "Detalhe"})

    def fontes(self) -> list:
        return [self.lista.item(k).data(Qt.UserRole) for k in range(self.lista.count())]

    def vistas(self) -> list:
        plano = self.cb_plano.currentData()
        out = [{"titulo": self.ed_geral.text() or "Planta geral", "barras": None}] if self.ck_geral.isChecked() else []
        for fo in self.fontes():
            vd = F.vista_detalhe(self.m, self.razoes, fo)
            if vd is not None:
                out.append(vd)
        if plano != "auto":
            for x in out:
                x["plano"] = plano
        return out
