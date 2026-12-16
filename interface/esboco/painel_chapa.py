"""PropertyManager Chapa — o "Ressalto extrudado" do SOLIDWORKS para chapa: esboço, direção (Cego / Plano médio,
inverter), espessura, contornos selecionados, material e, para a análise, o tipo de elemento e o tamanho da malha."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QPushButton, QToolButton, QVBoxLayout, QWidget)

from interface.esboco.paineis import _cabecalho, _spin
from nucleo import chapas as CH


class PainelChapa(QWidget):
    ok = Signal()
    cancelar = Signal()
    mudou = Signal()                 # qualquer campo: a prévia na vista acompanha
    esboco_mudou = Signal(str)       # outro esboço escolhido em "De": recarregar os contornos

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h, self.lb_titulo = _cabecalho("Chapa (Ressalto extrudado)", self.ok, self.cancelar)
        v.addLayout(h)
        self.lb_ajuda = QLabel("Contornos fechados do esboço × espessura. Na análise a chapa é uma casca no plano do "
                               "esboço, ligada às vigas desenhadas nele.")
        self.lb_ajuda.setWordWrap(True)
        self.lb_ajuda.setStyleSheet("color: #555;")
        v.addWidget(self.lb_ajuda)
        g = QGroupBox("De")
        f = QFormLayout(g)
        self.cb_esboco = QComboBox()
        self.cb_esboco.setToolTip("Esboço com os contornos da chapa (como o \"De\" do Ressalto extrudado do SOLIDWORKS)")
        self.cb_esboco.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.cb_esboco.currentIndexChanged.connect(self._esboco_escolhido)
        f.addRow("Esboço", self.cb_esboco)
        v.addWidget(g)
        g = QGroupBox("Direção 1")
        f = QFormLayout(g)
        hd = QHBoxLayout()
        self.cb_direcao = QComboBox()
        for k, t in CH.DIRECOES.items():
            self.cb_direcao.addItem(t, k)
        self.bt_inverter = QToolButton()
        self.bt_inverter.setText("⇄")
        self.bt_inverter.setCheckable(True)
        self.bt_inverter.setToolTip("Inverter direção (a chapa cresce para o outro lado do plano do esboço)")
        hd.addWidget(self.cb_direcao, 1)
        hd.addWidget(self.bt_inverter)
        f.addRow("Condição final", hd)
        self.sp_t = _spin(0.1, 1000.0, " mm", 2, 9.5)
        self.sp_t.setToolTip("Espessura da chapa (profundidade da extrusão)")
        f.addRow("Espessura", self.sp_t)
        v.addWidget(g)
        g = QGroupBox("Contornos selecionados")
        gv = QVBoxLayout(g)
        self.lista = QListWidget()
        self.lista.setMaximumHeight(110)
        self.lista.setToolTip("Regiões fechadas do esboço: marque as que viram chapa (padrão: as de fora; o miolo de "
                              "um contorno dentro de outro fica como furo)")
        gv.addWidget(self.lista)
        v.addWidget(g)
        g = QGroupBox("Material")
        hm = QHBoxLayout(g)
        self.lb_material = QLabel("A36")
        self.bt_material = QPushButton("Material…")
        self.bt_material.clicked.connect(lambda: self.escolher_material())
        hm.addWidget(self.lb_material, 1)
        hm.addWidget(self.bt_material)
        v.addWidget(g)
        g = QGroupBox("Análise (malha da casca)")
        f = QFormLayout(g)
        self.cb_tipo = QComboBox()
        for k, t in CH.TIPOS.items():
            self.cb_tipo.addItem(t, k)
        f.addRow("Elemento", self.cb_tipo)
        self.sp_malha = _spin(0.0, 1e5, " mm", 0, 0.0)
        self.sp_malha.setSpecialValueText("o geral do modelo")
        self.sp_malha.setToolTip("Tamanho do elemento da malha desta chapa (como o controle de malha do SOLIDWORKS "
                                 "Simulation). 0 = o tamanho geral (aba Áreas › Malha das cascas).")
        f.addRow("Tamanho do elemento", self.sp_malha)
        self.cb_ligacao = QComboBox()
        for k, t in CH.LIGACOES.items():
            self.cb_ligacao.addItem(t, k)
        self.cb_ligacao.setToolTip("Como a chapa se liga às vigas desenhadas no esboço: soldada (nós comuns, transmite "
                                   "momento) ou rotulada (só forças — a chapa gira livre em torno da borda)")
        f.addRow("Ligação com as vigas", self.cb_ligacao)
        v.addWidget(g)
        v.addStretch(1)
        self._material, self._mat_props = "A36", None
        for w in (self.cb_direcao, self.cb_tipo):
            w.currentIndexChanged.connect(lambda *_: self.mudou.emit())
        for w in (self.sp_t, self.sp_malha):
            w.valueChanged.connect(lambda *_: self.mudou.emit())
        self.bt_inverter.toggled.connect(lambda *_: self.mudou.emit())
        self.lista.itemChanged.connect(lambda *_: self.mudou.emit())

    # ---- valores ---------------------------------------------------------------------------------------------------
    def _esboco_escolhido(self, _k):
        nome = self.cb_esboco.currentData()
        if nome and not self.signalsBlocked():
            self.esboco_mudou.emit(nome)

    def esboco(self) -> str | None:
        """Esboço escolhido em "De"."""
        return self.cb_esboco.currentData()

    def escolher_esboco(self, nome: str) -> bool:
        """Escolhe o esboço (como clicar nele na árvore): emite esboco_mudou se mudou."""
        k = self.cb_esboco.findData(nome)
        if k < 0:
            return False
        self.cb_esboco.setCurrentIndex(k)
        return True

    def carregar(self, c: dict, regioes: list[dict], titulo: str = "Chapa (Ressalto extrudado)",
                 esbocos: list[str] | None = None):
        """Põe a definição c (de nucleo.chapas) nos campos; regioes = todas as do esboço (para marcar); esbocos = os
        que podem ser escolhidos em "De" (com um só, ele já vem escolhido)."""
        from nucleo.regioes_esboco import padrao
        self.blockSignals(True)
        self.lb_titulo.setText(titulo)
        self.cb_esboco.blockSignals(True)
        self.cb_esboco.clear()
        nomes = list(esbocos or [])
        if c.get("esboco") and c["esboco"] not in nomes:
            nomes.append(c["esboco"])
        for nome in nomes:
            self.cb_esboco.addItem(nome, nome)
        self.cb_esboco.setCurrentIndex(max(0, self.cb_esboco.findData(c.get("esboco"))))
        self.cb_esboco.setEnabled(self.cb_esboco.count() > 1)
        self.cb_esboco.blockSignals(False)
        self.cb_direcao.setCurrentIndex(max(0, self.cb_direcao.findData(c.get("direcao", "cego"))))
        self.bt_inverter.setChecked(bool(c.get("inverter")))
        self.sp_t.setValue(float(c.get("espessura", 9.5)))
        self.cb_tipo.setCurrentIndex(max(0, self.cb_tipo.findData(c.get("tipo", "casca"))))
        self.sp_malha.setValue(float(c.get("malha") or 0.0))
        self.cb_ligacao.setCurrentIndex(max(0, self.cb_ligacao.findData(c.get("ligacao", "soldada"))))
        self._material = c.get("material") or "A36"
        self.lb_material.setText(f"<b>{self._material}</b>")
        sel = set(padrao(regioes) if c.get("regioes") is None else c["regioes"])
        self.lista.clear()
        for k, r in enumerate(regioes):
            it = QListWidgetItem(f"Região {k + 1} — {abs(r['area']) / 1e6:.3f} m²"
                                 + (f", {len(r['furos'])} furo(s)" if r["furos"] else ""))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if k in sel else Qt.Unchecked)
            self.lista.addItem(it)
        self.blockSignals(False)

    def valores(self) -> dict:
        marcadas = [k for k in range(self.lista.count()) if self.lista.item(k).checkState() == Qt.Checked]
        return {"espessura": float(self.sp_t.value()), "direcao": self.cb_direcao.currentData(),
                "inverter": self.bt_inverter.isChecked(), "material": self._material,
                "tipo": self.cb_tipo.currentData(), "malha": float(self.sp_malha.value()), "regioes": marcadas,
                "ligacao": self.cb_ligacao.currentData()}

    def material_props(self):
        return self._mat_props

    def escolher_material(self, escolher=None):
        from interface.material_ui import escolher_material
        mt = (escolher or escolher_material)(self, self._material, "Material da chapa")
        if mt is not None:
            self._material, self._mat_props = mt.nome_modelo, mt.props()
            self.lb_material.setText(f"<b>{self._material}</b>")
            self.mudou.emit()
        return mt
