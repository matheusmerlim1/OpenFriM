"""PropertyManager Material: escolher o material e clicar nos perfis (barras) que o recebem, como no SOLIDWORKS."""
from __future__ import annotations
from PySide6.QtWidgets import QComboBox, QFormLayout, QGroupBox, QLabel, QPushButton


class MaterialPMMixin:
    """Grupo Material do PropertyManager e aplicação nas barras. (parte de PainelPM)."""

    def _montar_material(self, v):
        self.g_mat = QGroupBox("Material")
        f = QFormLayout(self.g_mat)
        self.cb_mat = QComboBox()
        self.cb_mat.setToolTip("Material que as barras clicadas recebem (perfil + material vira a seção, como no SAP2000)")
        self.bt_mat_bib = QPushButton("Biblioteca de materiais…")
        self.bt_mat_bib.setToolTip("Escolher outro material: aços das normas e bibliotecas .sldmat do SOLIDWORKS")
        self.bt_mat_bib.clicked.connect(lambda: self.material_da_biblioteca())
        self.lb_mat = QLabel()
        self.lb_mat.setWordWrap(True)
        f.addRow("Material", self.cb_mat)
        f.addRow(self.bt_mat_bib)
        f.addRow(self.lb_mat)
        self.cb_mat.currentIndexChanged.connect(lambda *_: self._mat_resumo())
        self._mat_props = {}                                   # material da biblioteca → propriedades
        v.addWidget(self.g_mat)

    def _mat_preencher(self):
        from nucleo.edicao.secoes import material_padrao
        self.cb_mat.blockSignals(True)
        self.cb_mat.clear()
        self._mat_props = {}
        for nm in self.m.materiais:
            self.cb_mat.addItem(nm, nm)
        pad = material_padrao(self.m)
        if self.cb_mat.findData(pad) < 0:
            self.cb_mat.addItem(pad, pad)
        self.cb_mat.setCurrentIndex(self.cb_mat.findData(pad))
        self.cb_mat.blockSignals(False)
        self._mat_resumo()

    def material_da_biblioteca(self, escolher=None):
        """Diálogo de materiais (biblioteca › classe › material); o escolhido entra na lista e fica selecionado."""
        from interface.material_ui import escolher_material
        mt = (escolher or escolher_material)(self, self.cb_mat.currentData(), "Material")
        if mt is None:
            return None
        self._mat_props[mt.nome_modelo] = mt.props()
        if self.cb_mat.findData(mt.nome_modelo) < 0:
            self.cb_mat.addItem(mt.nome_modelo, mt.nome_modelo)
        self.cb_mat.setCurrentIndex(self.cb_mat.findData(mt.nome_modelo))
        return mt

    def _mat_resumo(self):
        if self.modo != "material" or self.m is None:
            return
        barras = [e for e in self.sel if not isinstance(e, tuple)]
        atuais = sorted({str(self.m.secoes.get(self.m.barras[f]["secao"], {}).get("Material", "?")) for f in barras})
        self.lb_mat.setText(f"{len(barras)} barra(s) escolhida(s)" + (f" — hoje: {', '.join(atuais)}" if atuais else "")
                            + f"; recebem <b>{self.cb_mat.currentData() or '—'}</b>.")

    def aplicar_material(self) -> str:
        from nucleo import modelador as M
        barras = [e for e in self.sel if not isinstance(e, tuple)]
        nm = self.cb_mat.currentData()
        if not nm:
            raise ValueError("Escolha o material.")
        novas = M.aplicar_material(self.m, barras, nm, self._mat_props.get(nm))
        return f"Material {nm} em {len(barras)} barra(s): " + ", ".join(sorted(set(novas.values())))
