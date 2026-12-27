"""Configurar cascas… (aba 6, modelo de análise Cascas — pedido de 27/dez): no padrão dos painéis do programa
(grupos → seleção → parâmetros → ✓), como a definição de casca e o controle de malha do SOLIDWORKS Simulation.

- Geral: tamanho do elemento das barras (0 = automático, ~¼ da maior dimensão do perfil), das áreas, tolerância de
  união casca–barra, formulação e superfície de referência padrão;
- Cascas: árvore com cada barra (e as paredes da seção: mesas, alma, paredes do tubo) e cada área de casca; marcar
  uma, várias ("Selecionar todas") — os parâmetros valem para todas as marcadas;
- Parâmetros: espessura, material, Fina/Espessa, superfície de referência, malha da barra, manter como barra;
- ✓ Aplicar à seleção, Excluir casca (a parede sai da análise; a área sai do modelo), Criar casca… (Chapa / Área),
  Regerar automático (apaga os ajustes das paredes).
Tudo no projeto (nucleo/casca_config, nucleo/casca_conversao)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout)

from nucleo import casca_config as CC
from nucleo import casca_conversao as CV

PADRAO = "(padrão)"


def _spin(maximo=1e5, sufixo=" mm", dec=2) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(0.0, maximo)
    s.setDecimals(dec)
    s.setSuffix(sufixo)
    s.setSpecialValueText("automático")
    return s


class DialogoCascas(QDialog):
    def __init__(self, j):
        super().__init__(j)
        self.j = j
        self.setWindowTitle("Configurar cascas")
        self.setMinimumWidth(540)
        v = QVBoxLayout(self)
        g = QGroupBox("Geral (malha e padrões)")
        f = QFormLayout(g)
        self.sp_tam_barra, self.sp_tam_area = _spin(), _spin()
        self.sp_tam_area.setSpecialValueText("")
        self.sp_tam_area.setMinimum(1.0)
        self.sp_tol = _spin(1e3)
        self.sp_tol.setMinimum(0.01)
        self.cb_form, self.cb_ref = QComboBox(), QComboBox()
        for k, t in CC.FORMULACOES.items():
            self.cb_form.addItem(t, k)
        for k, t in CC.REFERENCIAS.items():
            self.cb_ref.addItem(t, k)
        self.sp_razao = _spin(1.0, "", 3)
        self.sp_razao.setSpecialValueText("")
        f.addRow("Elemento das barras", self.sp_tam_barra)
        f.addRow("Elemento das áreas", self.sp_tam_area)
        f.addRow("Tolerância de união", self.sp_tol)
        f.addRow("Formulação", self.cb_form)
        f.addRow("Superfície de referência", self.cb_ref)
        f.addRow("Razão (0 fundo – 1 topo)", self.sp_razao)
        v.addWidget(g)
        g = QGroupBox("Cascas (marque uma, várias ou todas)")
        gv = QVBoxLayout(g)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderLabels(["Casca", "Espessura", "Material", "Ajuste"])
        self.arvore.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.arvore.setMinimumHeight(180)
        cab = self.arvore.header()                       # nomes inteiros ("Barra 12 — W200X26.6", "mesa superior
        cab.setStretchLastSection(True)                  # (lado −3)"): colunas pelo conteúdo, rolagem se precisar
        for k in range(3):
            cab.setSectionResizeMode(k, QHeaderView.ResizeToContents)
        self.arvore.setTextElideMode(Qt.ElideNone)
        gv.addWidget(self.arvore)
        h = QHBoxLayout()
        for txt, fn in (("Selecionar todas", self.arvore.selectAll), ("Nenhuma", self.arvore.clearSelection)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            h.addWidget(b)
        gv.addLayout(h)
        v.addWidget(g)
        g = QGroupBox("Parâmetros da seleção (vazio / padrão = não muda o automático)")
        f = QFormLayout(g)
        self.sp_t = _spin()
        self.sp_t.setSpecialValueText("do perfil / da seção")
        self.cb_mat, self.cb_form_sel, self.cb_ref_sel = QComboBox(), QComboBox(), QComboBox()
        self.sp_malha = _spin()
        self.sp_malha.setSpecialValueText("a geral")
        self.ck_barra = QCheckBox("Manter como barra (não vira casca)")
        f.addRow("Espessura", self.sp_t)
        f.addRow("Material", self.cb_mat)
        f.addRow("Formulação", self.cb_form_sel)
        f.addRow("Superfície de referência", self.cb_ref_sel)
        f.addRow("Malha (barra / área)", self.sp_malha)
        f.addRow("", self.ck_barra)
        v.addWidget(g)
        h = QHBoxLayout()
        self.bt_aplicar = QPushButton("✓ Aplicar")
        self.bt_aplicar.setToolTip("Grava o geral e aplica os parâmetros às cascas marcadas")
        self.bt_excluir = QPushButton("Excluir casca")
        self.bt_excluir.setToolTip("Parede de barra: sai da análise (Regerar a traz de volta). Área: sai do modelo")
        self.bt_criar = QPushButton("Criar casca…")
        self.bt_criar.setToolTip("Chapa / Área (aba 2): casca nova pelo esboço ou pelas barras do contorno")
        self.bt_regerar = QPushButton("Regerar automático")
        self.bt_regerar.setToolTip("Apaga os ajustes e as exclusões das paredes das barras (volta ao automático)")
        for b, fn in ((self.bt_aplicar, self.aplicar), (self.bt_excluir, self.excluir), (self.bt_criar, self.criar),
                      (self.bt_regerar, self.regerar)):
            b.clicked.connect(lambda _=False, fn=fn: fn())
            h.addWidget(b)
        v.addLayout(h)
        self.lb_info = QLabel("")
        self.lb_info.setWordWrap(True)
        v.addWidget(self.lb_info)

    # ---- carregar ---------------------------------------------------------------------------------------------
    def recarregar(self):
        m = self.j.proj.sap
        g = CC.geral(m)
        try:
            self.sp_tam_barra.setValue(float(CC._v(m).get(CV.K_TAM) or 0.0))
        except (TypeError, ValueError):
            self.sp_tam_barra.setValue(0.0)
        self.sp_tam_area.setValue(g["malha"])
        self.sp_tol.setValue(g["tol"])
        self.cb_form.setCurrentIndex(max(0, self.cb_form.findData(g["form"])))
        self.cb_ref.setCurrentIndex(max(0, self.cb_ref.findData(g["ref"])))
        self.sp_razao.setValue(g["razao"])
        for cb, itens in ((self.cb_mat, list(m.materiais)), (self.cb_form_sel, list(CC.FORMULACOES)),
                          (self.cb_ref_sel, list(CC.REFERENCIAS))):
            cb.clear()
            cb.addItem(PADRAO, None)
            for k in itens:
                cb.addItem(CC.FORMULACOES.get(k) or CC.REFERENCIAS.get(k) or k, k)
        self.arvore.clear()
        for f in sorted(m.barras):
            b = m.barras[f]
            aj = CV.ajustes(m).get(str(f)) or {}
            ps = CV.paredes_da_barra(m, f)
            it = QTreeWidgetItem([f"Barra {m.nome_barra(f)} — {b.get('secao')}", "", "",
                                  "barra" if aj.get("barra") else (f"malha {aj['malha']:g} mm" if aj.get("malha")
                                                                   else ("" if ps else "sem paredes: barra"))])
            it.setData(0, Qt.UserRole, ("barra", f))
            for p in ps:
                filho = QTreeWidgetItem([p["nome"], f"{p['t']:g} mm", p["mat"],
                                         "excluída" if p["excluir"] else " ".join(x for x in (p["form"], p["ref"])
                                                                                  if x)])
                filho.setData(0, Qt.UserRole, ("parede", p["chave"]))
                it.addChild(filho)
            self.arvore.addTopLevelItem(it)
        for k, a in sorted(m.areas.items()):
            s = m.secoes_area.get(a.get("secao")) or {}
            if s.get("tipo") not in ("membrana", "placa", "casca"):
                continue
            e = CC.efetivo(m, k)
            it = QTreeWidgetItem([f"Área {k} — {a.get('chapa') or a.get('secao')}", f"{e['t']:g} mm", e["mat"],
                                  " ".join(str(x) for x in CC.da_area(m, k).values())])
            it.setData(0, Qt.UserRole, ("area", k))
            self.arvore.addTopLevelItem(it)
        n = self.arvore.topLevelItemCount()
        self.lb_info.setText(f"{n} item(ns): barras com as paredes da seção e áreas de casca. Modelo de análise: "
                             f"{CC.MODELOS[CC.modelo(m)]}.")

    def _escolhidos(self) -> list[tuple]:
        return [it.data(0, Qt.UserRole) for it in self.arvore.selectedItems() if it.data(0, Qt.UserRole)]

    # ---- ações -------------------------------------------------------------------------------------------------
    def _mudou(self, txt: str):
        self.j.proj.atualizar()
        self.j.modificado = True
        self.j.log(f"Configurar cascas: {txt}")
        self.recarregar()
        self.j.desenhar()

    def aplicar(self) -> int:
        """Grava o geral e os parâmetros nas cascas marcadas; devolve quantas mudaram."""
        m = self.j.proj.sap
        CC.definir_geral(m, form=self.cb_form.currentData(), ref=self.cb_ref.currentData(),
                         razao=self.sp_razao.value(), tol=self.sp_tol.value(), malha=self.sp_tam_area.value())
        CC._v(m)[CV.K_TAM] = float(self.sp_tam_barra.value())
        if not self.sp_tam_barra.value():
            CC._v(m).pop(CV.K_TAM, None)
        t = self.sp_t.value() or None
        mat, form, ref = self.cb_mat.currentData(), self.cb_form_sel.currentData(), self.cb_ref_sel.currentData()
        malha = self.sp_malha.value() or None
        n = 0
        for tipo, k in self._escolhidos():
            if tipo == "parede":
                CV.definir(m, k, t=t, mat=mat, form=form, ref=ref)
            elif tipo == "barra":
                CV.definir(m, str(k), malha=malha, barra=self.ck_barra.isChecked() or None)
                for p in CV.paredes_da_barra(m, k):
                    CV.definir(m, p["chave"], t=t, mat=mat, form=form, ref=ref)
            else:
                CC.definir_area(m, k, t=t, mat=mat, form=form, ref=ref, malha=malha)
            n += 1
        self._mudou(f"geral gravado; {n} casca(s) ajustada(s)")
        return n

    def excluir(self) -> int:
        from nucleo.edicao.areas import remover_area
        m = self.j.proj.sap
        n = 0
        for tipo, k in self._escolhidos():
            if tipo == "parede":
                CV.definir(m, k, excluir=True)
            elif tipo == "barra":
                for p in CV.paredes_da_barra(m, k):
                    CV.definir(m, p["chave"], excluir=True)
            else:
                remover_area(m, k)
            n += 1
        if n:
            self._mudou(f"{n} casca(s) excluída(s)")
        return n

    def regerar(self):
        CV.regerar(self.j.proj.sap)
        self._mudou("cascas das barras regeradas (automático)")

    def criar(self):
        self.j.esb.abrir_chapa()
