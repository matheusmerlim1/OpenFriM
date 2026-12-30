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
                               QTabWidget, QVBoxLayout)

from nucleo import casca_chapas as CCH
from nucleo import casca_config as CC
from nucleo import casca_conversao as CV
from nucleo import casca_forma as CF

PADRAO = "(padrão)"
DICA_FORMA = ("Forma dos elementos das áreas de casca: quadriláteros (grade), triângulos (placa DKT, como o SAP2000) "
              "ou misto (quadriláteros com triângulos na transição, como o SOLIDWORKS). Não existe elemento de casca "
              "hexagonal: as cascas têm 3 ou 4 nós. As paredes das barras ficam em quadriláteros.")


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
        v = QVBoxLayout(self)                     # r50: Geral e Parâmetros lado a lado (empilhados, 784 px de
        topo = QHBoxLayout()                      # altura mínima: a janela passava da tela de 1280×720)
        v.addLayout(topo)
        g = QGroupBox("Geral (malha e padrões)")
        f = QFormLayout(g)
        f.setVerticalSpacing(3)                           # casca-6: cabe em 1280×720 com título e barra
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
        self.cb_forma = QComboBox()                      # casca-4: forma do elemento (nucleo/casca_forma)
        for k, t in CF.FORMAS.items():
            self.cb_forma.addItem(t, k)
        self.cb_forma.setToolTip(DICA_FORMA)
        f.addRow("Forma do elemento", self.cb_forma)
        self.cb_chapas = QComboBox()                     # casca-5: chapas "só carga"/"diafragma" (nucleo/casca_chapas)
        for k, t in CCH.OPCOES_CARGA.items():
            self.cb_chapas.addItem(t, k)
        f.addRow("Chapas só carga / diafragma", self.cb_chapas)
        topo.addWidget(g)
        g = QGroupBox("Cascas (marque uma, várias ou todas)")
        gv = QVBoxLayout(g)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderLabels(["Casca", "Espessura", "Material", "Ajuste"])
        self.arvore.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.arvore.setMinimumHeight(140)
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
        meio = QHBoxLayout()                             # casca-4: lista + Controle de malha lado a lado (altura)
        meio.addWidget(g, 3)
        from interface.casca_controle_ui import GrupoControle
        from interface.casca_inteligente_ui import GrupoInteligente
        self.ctrl = GrupoControle(self)
        self.intel = GrupoInteligente(self)                # casca-5: análise inteligente (barras + cascas)
        self.abas = QTabWidget()                           # em abas ao lado da lista: empilhado passava de 720 px
        self.abas.addTab(self.ctrl, "Controle de malha")
        self.abas.addTab(self.intel, "Análise inteligente")
        meio.addWidget(self.abas, 2)
        v.addLayout(meio)
        g = QGroupBox("Parâmetros da seleção (vazio / padrão = não muda o automático)")
        f = QFormLayout(g)
        f.setVerticalSpacing(3)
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
        self.cb_forma_sel = QComboBox()
        self.cb_forma_sel.setToolTip(DICA_FORMA)
        f.addRow("Forma do elemento (área)", self.cb_forma_sel)
        f.addRow("", self.ck_barra)
        topo.addWidget(g)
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
        from interface.dica_campos import _ligar, instalar
        from interface.dicas_campos_casca import DICAS_CASCA
        instalar(self)                                   # casca-4: balão animado em cada campo e botão
        for f in self.findChildren(QFormLayout):         # os só desta janela (Espessura, Controle de malha…)
            for r in range(f.rowCount()):
                lb, cp = f.itemAt(r, QFormLayout.LabelRole), f.itemAt(r, QFormLayout.FieldRole)
                if lb is not None and isinstance(lb.widget(), QLabel) and lb.widget().text() in DICAS_CASCA:
                    _ligar(lb.widget(), lb.widget())
                    _ligar(cp.widget() if cp is not None else None, lb.widget())
        for lb in self.intel.rotulos.values():           # casca-6: a Análise inteligente é uma grade (não form)
            if lb.text() in DICAS_CASCA:
                _ligar(lb, lb)
                _ligar(lb.buddy(), lb)
        for b in self.findChildren(QPushButton):
            _ligar(b, b)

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
        self.cb_forma.setCurrentIndex(max(0, self.cb_forma.findData(CF.forma_geral(m))))
        self.cb_chapas.setCurrentIndex(0 if CCH.carga_converte(m) else 1)
        self.cb_forma_sel.clear()
        self.cb_forma_sel.addItem(PADRAO, None)
        for k, t in CF.FORMAS.items():
            self.cb_forma_sel.addItem(t, k)
        for cb, itens in ((self.cb_mat, list(m.materiais)), (self.cb_form_sel, list(CC.FORMULACOES)),
                          (self.cb_ref_sel, list(CC.REFERENCIAS))):
            cb.clear()
            cb.addItem(PADRAO, None)
            for k in itens:
                cb.addItem(CC.FORMULACOES.get(k) or CC.REFERENCIAS.get(k) or k, k)
        marcadas = set(self._escolhidos())             # casca-4: a marcação fica depois de aplicar/adicionar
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
        self.ctrl.recarregar()
        self.intel.recarregar()
        n = self.arvore.topLevelItemCount()
        for i in range(n):
            it = self.arvore.topLevelItem(i)
            for x in [it] + [it.child(c) for c in range(it.childCount())]:
                x.setSelected(x.data(0, Qt.UserRole) in marcadas)
        self.lb_info.setText(f"{n} item(ns): barras com as paredes da seção e áreas de casca. Modelo de análise: "
                             f"{CC.MODELOS[CC.modelo(m)]}.")

    def _escolhidos(self) -> list[tuple]:
        return [it.data(0, Qt.UserRole) for it in self.arvore.selectedItems() if it.data(0, Qt.UserRole)]

    # ---- ações -------------------------------------------------------------------------------------------------
    def _marco(self):
        """r49: cada ação entra no desfazer (antes o Ctrl+Z seguinte voltava a edição anterior E os ajustes)."""
        if hasattr(self.j, "marco"):
            self.j.marco()

    def _mudou(self, txt: str):
        self.j.proj.atualizar()
        self.j.modificado = True
        self.j.log(f"Configurar cascas: {txt}")
        self.recarregar()
        self.j.desenhar()

    def aplicar(self) -> int:
        """Grava o geral e os parâmetros nas cascas marcadas; devolve quantas mudaram."""
        m = self.j.proj.sap
        self._marco()
        CC.definir_geral(m, form=self.cb_form.currentData(), ref=self.cb_ref.currentData(),
                         razao=self.sp_razao.value(), tol=self.sp_tol.value(), malha=self.sp_tam_area.value())
        CF.definir_geral(m, self.cb_forma.currentData() or "quad")
        CCH.definir_carga(m, self.cb_chapas.currentData() or "converter")
        self.intel.aplicar(m)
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
                CC.definir_area(m, k, t=t, mat=mat, form=form, ref=ref, malha=malha,
                                forma=self.cb_forma_sel.currentData())
            n += 1
        self._mudou(f"geral gravado; {n} casca(s) ajustada(s)")
        return n

    def excluir(self) -> int:
        from nucleo.edicao.areas import remover_area
        m = self.j.proj.sap
        n = 0
        if self._escolhidos():
            self._marco()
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
        self._marco()
        CV.regerar(self.j.proj.sap)
        self._mudou("cascas das barras regeradas (automático)")

    def criar(self):
        self.j.esb.abrir_chapa()
