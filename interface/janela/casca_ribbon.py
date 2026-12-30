"""Aba 6 (Análise e ajustes): "Modelo de análise" Barras | Cascas, "Configurar cascas…" e "Ver malha" (27/dez).

Barras = a análise de sempre (nada muda). Cascas = as barras viram cascas pelas superfícies médias do perfil
(nucleo/casca_conversao) e as áreas de casca do modelo entram com os ajustes (nucleo/casca_config); os combos
Análise e Motor passam a listar só o que a casca faz (solver interno: 1ª ordem, 2ª ordem, flambagem). A escolha
fica no projeto (.$2k, tabela VERIFICACAO) e na configuração da janela (modelo novo começa com a última)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QSizePolicy, QVBoxLayout, QWidget

from nucleo import casca_config as CC

DICAS = {"barras": ("Barras (beam): cada membro é um elemento de barra com as propriedades do perfil — a análise de "
                    "sempre, com todos os motores e análises e a verificação pela norma."),
         "cascas": ("Cascas (shell): cada membro vira cascas pelas superfícies médias do perfil (mesas, alma, "
                    "paredes do tubo), como o SOLIDWORKS; mostra tensões locais (von Mises por face) e a malha. Só "
                    "o solver interno tem casca: 1ª ordem, 2ª ordem e flambagem. Ajuste em Configurar cascas…"),
         "inteligente": ("Inteligente: a estrutura em barras e as ligações (e os trechos mais tensionados) em cascas, "
                         "com a geometria real da ligação, num só cálculo. Automático, tudo casca, tudo barra ou "
                         "escolher as partes em Configurar cascas…")}


def combo_modelo(j, p) -> QComboBox:
    """Combo "Modelo de análise" (antes do Análise; a faixa o põe em botoes())."""
    cb = j.cb_modelo = QComboBox()
    for k, v in CC.MODELOS.items():
        cb.addItem(v.split(" (")[0], k)                 # "Barras" / "Cascas" / "Inteligente" (a dica diz o resto)
        cb.setItemData(cb.count() - 1, DICAS[k], Qt.ToolTipRole)
    cb.setToolTip(DICAS["barras"])
    cb.currentIndexChanged.connect(lambda _: mudar(j))
    for x in (j.cb_analise, j.cb_motor):                # em CASCAS as listas são curtas: o combo encolhe junto
        x.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    return cb


def botoes(j, p, c) -> None:
    """Grupo "Modelo" (casca-2, 27/dez — a faixa da aba 6 compactava em 1280/1366 px com o combo e mais uma coluna de
    2 botões): o combo com o Ver malha embaixo, na mesma coluna; Configurar cascas… numa coluna que só aparece em
    CASCAS (em BARRAS não tem o que configurar)."""
    j.ac_cfg_casca = c("casca_config", "Configurar cascas…", lambda: abrir_config(j),
                       "Cascas da análise: cada barra (por parede) e cada área — espessura, material, Fina/Espessa, "
                       "superfície de referência, tamanho da malha; editar uma, várias ou todas; criar, excluir, "
                       "regerar automático", demo="chapa")
    j.ac_ver_malha = c("ver_malha", "Ver malha", lambda: None,
                       "Mostra a malha da análise: elementos e nós das cascas (com a qualidade) e a divisão das "
                       "barras em elementos (nós de junta e intermediários) — só na tela", demo="res_perfil")
    j.ac_ver_malha.setCheckable(True)
    j.ac_ver_malha.toggled.connect(lambda on: _ver_malha(j, on))
    grupo = QWidget()
    v = QVBoxLayout(grupo)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(1)
    v.addWidget(j.cb_modelo)
    bt = p._botao(j.ac_ver_malha, False)                # botão pequeno da faixa (compacta como os outros)
    bt.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
    v.addWidget(bt, 0, Qt.AlignLeft)
    p.widget(grupo, "Modelo")                           # "Modelo de análise" (curto: a faixa cabe em 1280 px)
    j.col_cfg_casca = p.grande(j.ac_cfg_casca)          # 29/dez: grande e com o nome ("não tem o botão para
    #                                                     configurar a casca" — compactado, era só um ícone pequeno)
    _habilitar(j)


def _ver_malha(j, on):
    from interface.janela.casca_vista import alternar
    alternar(j, on)


def _habilitar(j) -> None:
    cb = getattr(j, "cb_modelo", None)
    if cb is not None and hasattr(j, "ac_cfg_casca"):
        em = cb.currentData() in ("cascas", "inteligente")
        j.ac_cfg_casca.setEnabled(em)
        cb.setToolTip(DICAS.get(cb.currentData(), ""))
        col = getattr(j, "col_cfg_casca", None)
        if col is not None and col.isVisibleTo(col.parentWidget()) != em:
            col.setVisible(em)
            _recompactar(col)
        from interface.janela.casca_face import mostrar
        if mostrar(j, em):                              # casca-4: Face da casca na aba 7, só em Cascas
            _recompactar(j.col_face_casca)


def _recompactar(w) -> None:
    """A largura da aba mudou (coluna mostrada/escondida): a rolagem da faixa refaz o "só ícone" (command_manager)."""
    from interface.command_manager import _Rolagem
    while w is not None and not isinstance(w, _Rolagem):
        w = w.parentWidget()
    if w is not None:
        w._livre = None
        w.compactar()


def filtrar(j) -> None:
    """Refaz Análise e Motor com o que o modelo de análise aceita (mantém a escolha quando ainda vale)."""
    from nucleo.projeto import ANALISES, motores_instalados
    modelo = j.cb_modelo.currentData() if hasattr(j, "cb_modelo") else "barras"
    for cb, itens in ((j.cb_analise, CC.analises(modelo, ANALISES)), (j.cb_motor, CC.motores(modelo,
                                                                                           motores_instalados()))):
        atual = cb.currentData()
        cb.blockSignals(True)
        cb.clear()
        for k, v in itens.items():
            cb.addItem(v, k)
        cb.setCurrentIndex(max(0, cb.findData(atual)))
        cb.blockSignals(False)
    from interface.dicas_analise import aplicar
    aplicar(j.cb_analise)
    aplicar(j.cb_motor, motor=True)
    _habilitar(j)


def mudar(j) -> None:
    """Troca do combo: grava no modelo e na janela, refaz as listas e descarta as análises velhas."""
    modelo = j.cb_modelo.currentData()
    j.cfg.setValue("analise/modelo", modelo)
    filtrar(j)
    if not getattr(j, "proj", None) or CC.modelo(j.proj.sap) == modelo:
        return
    if hasattr(j, "marco"):
        j.marco()                                       # r49: Ctrl+Z volta ao modelo de análise de antes
    CC.definir_modelo(j.proj.sap, modelo)
    j.proj.atualizar()
    j.modificado = True
    j.log(f"Modelo de análise: {CC.MODELOS[modelo]}" + (" — as barras viram cascas pelas superfícies médias do "
                                                        "perfil; motor: solver interno" if modelo == "cascas" else
                                                        " — barras no vão, ligações em casca; motor: solver interno"
                                                        if modelo == "inteligente" else ""))
    j.desenhar()


def sincronizar(j) -> None:
    """Projeto carregado: o combo mostra o do arquivo; modelo novo (sem arquivo) começa com o da janela."""
    if not hasattr(j, "cb_modelo") or not getattr(j, "proj", None):
        return
    m = j.proj.sap
    if CC.K_MODELO not in (m.verificacao or {}) and not j.proj.arquivo.exists() and not m.barras:
        if str(j.cfg.value("analise/modelo", "barras")) == "cascas":
            CC.definir_modelo(m, "cascas")
    j.cb_modelo.blockSignals(True)
    j.cb_modelo.setCurrentIndex(max(0, j.cb_modelo.findData(CC.modelo(m))))
    j.cb_modelo.blockSignals(False)
    filtrar(j)
    d = getattr(j, "dlg_cascas", None)                # casca-4: desfazer/reabrir com o painel aberto
    if d is not None and d.isVisible():
        d.recarregar()


def refletir(j) -> None:
    """Modelo trocado por fora do combo (desfazer/refazer): o combo e as listas mostram o do modelo (r49: depois do
    Ctrl+Z o combo ficava em Cascas com o modelo em Barras, e a Análise só com as de casca)."""
    d = getattr(j, "dlg_cascas", None)
    if d is not None and d.isVisible() and getattr(j, "proj", None):
        d.recarregar()                                  # Configurar cascas… aberto: mostra os ajustes desfeitos
    cb = getattr(j, "cb_modelo", None)
    if cb is None or not getattr(j, "proj", None) or cb.currentData() == CC.modelo(j.proj.sap):
        return
    cb.blockSignals(True)
    cb.setCurrentIndex(max(0, cb.findData(CC.modelo(j.proj.sap))))
    cb.blockSignals(False)
    filtrar(j)


def abrir_config(j, exec_: bool = False):
    """Configurar cascas… (painel não modal)."""
    if not getattr(j, "proj", None):
        return None
    from interface.casca_config_ui import DialogoCascas
    d = getattr(j, "dlg_cascas", None)
    if d is None:
        d = j.dlg_cascas = DialogoCascas(j)
    d.recarregar()
    if exec_:
        d.exec()
    else:
        d.show()
        d.raise_()
    return d
