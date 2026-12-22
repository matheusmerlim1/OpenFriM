"""Caixas dos GRUPOS do Membro estrutural (22/dez, como Weldments › Structural Member do SOLIDWORKS): abaixo do
perfil, a lista "Grupos" (Grupo1, Grupo2…) com Novo grupo / Excluir; a caixa "Configurações" do grupo selecionado com os
"Segmentos do caminho" (L1@Esboço1…: todas as linhas do grupo — clicar destaca na vista e mostra o perfil que ela
já tem; Del / botão direito › Remover tira), o tratamento de canto padrão do grupo (aplicar, tipo, folgas G1/G2) e,
na caixa Alinhamento, espelhar o perfil. O estado dos grupos (pm.gr, pm.gr_ativo) fica no painel; o controle
(interface/esboco/acoes_grupos.py) liga as linhas da vista."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QMenu, QPushButton, QToolButton, QVBoxLayout, QWidget)

from nucleo import cantos as K
from nucleo.esboco_modelo import membro_grupos as MG


def criar_grupos(pm, v) -> QGroupBox:
    """Caixa "Grupos": lista + Novo grupo + Excluir (logo abaixo do perfil, como no SOLIDWORKS)."""
    g = pm.g_grupos = QGroupBox("Grupos")
    gv = QVBoxLayout(g)
    pm.lista_grupos = QListWidget()
    pm.lista_grupos.setToolTip("Cada grupo tem a sua configuração (rotação, alinhamento, espelho, canto). Clique "
                               "num grupo para ver/editar as linhas dele; clicar linhas na vista põe no grupo ativo.")
    pm.lista_grupos.setMaximumHeight(96)
    gv.addWidget(pm.lista_grupos)
    h = QHBoxLayout()
    pm.bt_novo_grupo = QPushButton("Novo grupo")
    pm.bt_novo_grupo.setToolTip("Grupo novo do mesmo perfil, com a sua própria configuração")
    pm.bt_excluir_grupo = QPushButton("Excluir grupo")
    pm.bt_excluir_grupo.setToolTip("Tira o grupo selecionado (as linhas dele saem do membro) — Del na lista")
    h.addWidget(pm.bt_novo_grupo)
    h.addWidget(pm.bt_excluir_grupo)
    gv.addLayout(h)
    QShortcut(QKeySequence(Qt.Key_Delete), pm.lista_grupos, context=Qt.WidgetShortcut).activated.connect(
        lambda: pm.bt_excluir_grupo.click())
    pm.gr, pm.gr_ativo, pm.membro_nome, pm._gr_carregando = [MG.grupo_novo("Grupo1", linhas=[])], 0, "", False
    v.addWidget(g)
    return g


def criar_configuracoes(pm, v) -> QGroupBox:
    """Caixa "Configurações" do grupo ativo: Segmentos do caminho + perfil atual do segmento clicado."""
    g = pm.g_linhas = QGroupBox("Configurações — Grupo1")
    g.setProperty("titulo_base", "Configurações")
    gv = QVBoxLayout(g)
    gv.addWidget(QLabel("Segmentos do caminho"))
    pm.lista = QListWidget()
    pm.lista.setSelectionMode(QAbstractItemView.ExtendedSelection)
    pm.lista.setToolTip("Linhas do grupo ativo. Clique: destaca na vista. Del ou botão direito › Remover: tira do "
                        "grupo. Clique numa linha na vista: põe/tira.")
    pm.lista.setContextMenuPolicy(Qt.CustomContextMenu)
    pm.lista.customContextMenuRequested.connect(lambda pos: _menu_segmentos(pm, pos))
    QShortcut(QKeySequence(Qt.Key_Delete), pm.lista, context=Qt.WidgetShortcut).activated.connect(
        lambda: remover_marcados(pm))
    gv.addWidget(pm.lista, 1)
    pm.g_atual = QWidget()                                    # perfil que o segmento clicado JÁ tem (10/dez)
    ga = QVBoxLayout(pm.g_atual)
    ga.setContentsMargins(0, 0, 0, 0)
    pm.lb_atual = QLabel("Clique numa linha (na vista ou na lista) para ver o perfil que ela já tem.")
    pm.lb_atual.setWordWrap(True)
    ga.addWidget(pm.lb_atual)
    pm.bt_usar = QPushButton("Usar este perfil no seletor")
    pm.bt_usar.setToolTip("Põe o perfil (e o material) da linha clicada no seletor")
    pm.bt_usar.setEnabled(False)
    pm.bt_usar.clicked.connect(lambda: pm.usar_atual())
    ga.addWidget(pm.bt_usar)
    gv.addWidget(pm.g_atual)
    hb = QHBoxLayout()
    pm.bt_todas = QPushButton("Todas sem perfil")
    pm.bt_limpar = QPushButton("Limpar")
    pm.bt_remover = QPushButton("Remover")
    pm.bt_remover.setToolTip("Tira do grupo as linhas marcadas na lista (Del)")
    pm.bt_remover.clicked.connect(lambda: remover_marcados(pm))
    for b in (pm.bt_todas, pm.bt_remover, pm.bt_limpar):
        hb.addWidget(b)
    gv.addLayout(hb)
    v.addWidget(g, 1)
    return g


def criar_canto(pm, v) -> QGroupBox:
    """Caixa "Tratamento de canto" padrão do grupo (vale nos cantos sem escolha na bolinha)."""
    from interface.esboco.paineis import _spin
    from interface.esboco.popup_canto import icone_canto
    g = pm.g_canto = QGroupBox("Tratamento de canto (grupo)")
    f = QFormLayout(g)
    pm.ck_canto = QCheckBox("Aplicar tratamento de canto")
    pm.ck_canto.setToolTip("Os cantos do grupo sem escolha própria recebem este tratamento; clique na bolinha de um "
                           "canto na vista para escolher só ele")
    f.addRow(pm.ck_canto)
    h = QHBoxLayout()
    pm.bt_canto_tipo = {}
    for k, dica in K.BOTOES_SW.items():
        b = QToolButton()
        b.setCheckable(True)
        b.setAutoExclusive(True)
        b.setIcon(icone_canto(k))
        b.setIconSize(QSize(24, 24))
        b.setToolTip(dica)
        pm.bt_canto_tipo[k] = b
        h.addWidget(b)
    h.addStretch(1)
    pm.bt_canto_tipo["esquadria"].setChecked(True)
    f.addRow(h)
    pm.sp_g1 = _spin(0.0, 1000.0, " mm", 1, 0.0)
    pm.sp_g1.setToolTip("Folga de solda entre segmentos do mesmo grupo (G1)")
    pm.sp_g2 = _spin(0.0, 1000.0, " mm", 1, 0.0)
    pm.sp_g2.setToolTip("Folga de solda com segmentos de outros grupos (G2)")
    f.addRow("G1 (no grupo)", pm.sp_g1)
    f.addRow("G2 (outros)", pm.sp_g2)
    pm.ck_canto.toggled.connect(lambda on: _habilitar_canto(pm))
    _habilitar_canto(pm)
    v.addWidget(g)
    return g


def criar_espelho(pm, gv):
    """Espelhar perfil (eixo horizontal / vertical) dentro da caixa Alinhamento."""
    h = QHBoxLayout()
    h.addWidget(QLabel("Espelhar"))
    pm.ck_esp_h = QCheckBox("Horizontal")
    pm.ck_esp_h.setToolTip("Espelha o perfil no eixo horizontal (cima ↔ baixo)")
    pm.ck_esp_v = QCheckBox("Vertical")
    pm.ck_esp_v.setToolTip("Espelha o perfil no eixo vertical (esquerda ↔ direita)")
    h.addWidget(pm.ck_esp_h)
    h.addWidget(pm.ck_esp_v)
    h.addStretch(1)
    gv.addLayout(h)


def _habilitar_canto(pm):
    on = pm.ck_canto.isChecked()
    for w in list(pm.bt_canto_tipo.values()) + [pm.sp_g1, pm.sp_g2]:
        w.setEnabled(on)


def sinais_config(pm) -> list:
    """Sinais dos campos que fazem parte da configuração do grupo (o controle grava no grupo ativo)."""
    return [pm.seletor.mudou, pm.sp_ang.valueChanged, pm.ck_esp_h.toggled, pm.ck_esp_v.toggled, pm.ck_canto.toggled,
            pm.sp_g1.valueChanged, pm.sp_g2.valueChanged] + [b.toggled for b in pm.bt_canto_tipo.values()]


def config(pm) -> dict:
    """Configuração do grupo como está no painel."""
    trat = next((k for k, b in pm.bt_canto_tipo.items() if b.isChecked()), "esquadria")
    return {"cardinal": int(pm.seletor.cardinal), "ang": float(pm.sp_ang.value()), "esp_h": pm.ck_esp_h.isChecked(),
            "esp_v": pm.ck_esp_v.isChecked(), "canto": pm.ck_canto.isChecked(), "tratamento": trat,
            "folga1": float(pm.sp_g1.value()), "folga2": float(pm.sp_g2.value())}


def mostrar_config(pm, g: dict):
    """Põe a configuração do grupo nos campos (sem gravar de volta)."""
    pm._gr_carregando = True
    try:
        pm.seletor.definir(cardinal=int(g.get("cardinal", 10)))
        pm.sp_ang.setValue(float(g.get("ang", 0.0)))
        pm.ck_esp_h.setChecked(bool(g.get("esp_h")))
        pm.ck_esp_v.setChecked(bool(g.get("esp_v")))
        pm.ck_canto.setChecked(bool(g.get("canto")))
        pm.bt_canto_tipo.get(g.get("tratamento", "esquadria"), pm.bt_canto_tipo["esquadria"]).setChecked(True)
        pm.sp_g1.setValue(float(g.get("folga1", 0.0)))
        pm.sp_g2.setValue(float(g.get("folga2", 0.0)))
    finally:
        pm._gr_carregando = False
    _habilitar_canto(pm)


def ativo(pm) -> dict:
    return pm.gr[pm.gr_ativo]


def encher_grupos(pm):
    """Lista "Grupos": nome, nº de linhas e rotação; o ativo selecionado."""
    lst = pm.lista_grupos
    lst.blockSignals(True)
    lst.clear()
    for g in pm.gr:
        lst.addItem(f"{g['nome']} — {len(g.get('linhas', []))} linha(s), {g.get('ang', 0.0):g}°")
    lst.setCurrentRow(pm.gr_ativo)
    lst.blockSignals(False)
    pm.bt_excluir_grupo.setEnabled(len(pm.gr) > 1)
    pm.g_linhas.setTitle(f"Configurações — {ativo(pm)['nome']}")


def nome_segmento(k: int, ln: dict) -> str:
    """"L1@Esboço1" — como "Line1@Sketch1" do SOLIDWORKS."""
    return f"L{k + 1}@{ln.get('esboco') or ln.get('plano') or 'Modelo'}"


def remover_marcados(pm):
    ks = [it.data(Qt.UserRole) for it in pm.lista.selectedItems() if it.data(Qt.UserRole) is not None]
    if ks:
        pm.remover_segmentos.emit(ks)


def _menu_segmentos(pm, pos):
    it = pm.lista.itemAt(pos)
    if it is None:
        return
    if not it.isSelected():
        pm.lista.setCurrentItem(it)
    mn = QMenu(pm.lista)
    mn.addAction("Remover", lambda: remover_marcados(pm))
    mn.addAction("Mostrar na vista", lambda: pm.segmento_clicado.emit(it.data(Qt.UserRole)))
    mn.popup(pm.lista.mapToGlobal(pos))
