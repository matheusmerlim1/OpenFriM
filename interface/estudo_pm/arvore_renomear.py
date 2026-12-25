"""Renomear na árvore, como no FeatureManager do SOLIDWORKS (pedido de 16/dez): plano criado, esboço, chapa, treliça
/ torre / andaime, acessório e furo por esboço; padrão de carga, combinação e membro estrutural (o perfil) — 16/dez.

- clique lento: clicar de novo num item já marcado, depois do tempo do duplo clique e até ``LENTO_MAX`` ms do 1º
  clique, abre a caixa de nome no próprio item (o duplo clique rápido continua abrindo o esboço / a feature);
- botão direito › Renomear, ou F2;
- Enter confirma, Esc cancela. Nome recusado (vazio, repetido, reservado): mensagem no registro e na dica, o nome
  antigo fica. Quem troca o nome no modelo é ``nucleo.renomear`` (atualiza todas as referências); a janela guarda o
  modelo antes (Ctrl+Z desfaz) — ``renomear_na_janela``. Padrão, combinação e perfil: os resultados já calculados
  passam para o nome novo (renomear não muda a análise)."""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtWidgets import QApplication, QLineEdit, QStyledItemDelegate, QToolTip

from nucleo import renomear as R
from interface.temporizador import depois

LENTO_MAX = 1500                       # ms entre o 1º clique e o 2º para ainda ser "clique lento"


class _Delegado(QStyledItemDelegate):
    """Caixa de edição com só o nome (o texto do item tem o resumo: "Esboço1  — Plano XY · 2 linha(s)")."""

    def __init__(self, ren):
        super().__init__(ren.arv)
        self.ren = ren

    def createEditor(self, pai, opcao, indice):
        if self.ren.editando is None:
            return None
        ed = QLineEdit(pai)
        ed.setObjectName("renomear")
        ed.setFrame(True)
        return ed

    def setEditorData(self, ed, indice):
        ed.setText(self.ren.editando[1])
        ed.selectAll()

    def updateEditorGeometry(self, ed, opcao, indice):
        """Larga o bastante para o nome inteiro (não corta), no mínimo a do item, até a largura visível."""
        r = opcao.rect
        larg = ed.fontMetrics().horizontalAdvance(ed.text() or "M" * 12) + 24
        vis = self.ren.arv.viewport().width() - r.left()
        ed.setGeometry(r.left(), r.top(), max(min(max(larg, 160), vis), r.width(), 60), max(r.height(), 20))

    def setModelData(self, ed, modelo, indice):
        """Enter / clique fora: aplica (não escreve no item — a árvore é recarregada pela janela)."""
        ch = self.ren.editando[0] if self.ren.editando else None
        self.ren.editando = None
        if ch is not None:
            txt = ed.text()                          # o editor é apagado logo depois deste método (destroyEditor)
            depois(0, self.ren, lambda: self.ren.confirmar(ch, txt))


class Renomeador(QObject):
    """Clique lento, F2 e a caixa de nome de uma ArvoreEstudo (sinais da árvore; F2 pelo keyPressEvent dela)."""

    def __init__(self, arv):
        super().__init__(arv)
        self.arv = arv
        self.editando: tuple | None = None     # (chave, nome antigo) com a caixa aberta
        self._ultimo: tuple | None = None      # (chave, ms) do último clique
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._lento)
        self._pendente = None
        self.delegado = _Delegado(self)
        arv.setItemDelegate(self.delegado)
        arv.setEditTriggers(arv.EditTrigger.NoEditTriggers)    # duplo clique é do esboço/feature, nunca editar texto
        arv.pressed.connect(self._pressionou)       # sinais, não filtro de eventos (o filtro em Python derrubava o
        arv.itemDoubleClicked.connect(self._cancelar_lento)              # Qt ao fechar a janela — código 139)
        self.delegado.closeEditor.connect(self._fechou)

    @staticmethod
    def agora() -> float:
        return time.monotonic() * 1000.0

    def tecla(self, ev) -> bool:
        """F2 no item marcado (chamado pelo keyPressEvent da árvore): abre a caixa de nome. True se tratou."""
        if ev.key() != Qt.Key_F2 or ev.modifiers() != Qt.NoModifier:
            return False
        it = self.arv.currentItem()
        if it is not None and self.caixa() is None:           # caixa já aberta: F2 não reabre
            self.editar(it)
        return True

    # ---- clique lento ---------------------------------------------------------------------------------------------
    def _pressionou(self, indice):
        """Botão apertado num item: o 2º clique simples no mesmo item, entre o tempo do duplo clique e LENTO_MAX ms
        depois do 1º, é o clique lento (o 1º clique marcou o item). Item sem nome próprio ou comando aberto (árvore
        flutuante, onde o clique escolhe referência): nada, sem aviso."""
        it = self.arv.itemFromIndex(indice)
        if it is None or QApplication.mouseButtons() != Qt.LeftButton or \
                QApplication.keyboardModifiers() != Qt.NoModifier:
            self._ultimo = None
            return
        ch, t = it.data(0, Qt.UserRole), self.agora()
        antes = self._ultimo
        self._ultimo = (ch, t)
        if antes and antes[0] == ch and it.isSelected() and \
                QApplication.doubleClickInterval() <= t - antes[1] <= LENTO_MAX and self.bloqueio(ch) is None:
            self._pendente = ch                # espera o tempo do duplo clique: se vier, é duplo (abre o esboço)
            self._timer.start(QApplication.doubleClickInterval())
            self._ultimo = None

    def _cancelar_lento(self, *_):
        self._timer.stop()
        self._pendente = None
        self._ultimo = None

    def _lento(self):
        ch, self._pendente = self._pendente, None
        it = self.arv.item_de(ch) if ch is not None else None
        if it is not None and it.isSelected():
            self.editar(it)

    # ---- edição ---------------------------------------------------------------------------------------------------
    def comando_aberto(self) -> bool:
        """Esboço em edição ou PropertyManager aberto (árvore flutuante): renomear espera o OK / Cancelar."""
        j = self.arv.window()
        esb = getattr(j, "esb", None)
        return bool((esb is not None and getattr(esb, "ativo", False)) or getattr(j, "pm_aberto", lambda: False)())

    def bloqueio(self, ch) -> str | None:
        """Motivo para não renomear agora (item sem nome próprio, plano da origem, comando aberto) ou None."""
        if self.arv.m is None:
            return "Abra um modelo."
        if self.comando_aberto():
            return "Feche o comando aberto (OK ou Cancelar) antes de renomear."
        return R.motivo_bloqueio(self.arv.m, ch)

    def editar(self, it) -> bool:
        """Abre a caixa de nome no item (False + aviso se não dá para renomear)."""
        ch = it.data(0, Qt.UserRole)
        motivo = self.bloqueio(ch)
        if motivo:
            self.avisar(it, motivo)
            return False
        self.editando = (ch, R.nome_de(self.arv.m, ch))
        self.arv.blockSignals(True)
        it.setFlags(it.flags() | Qt.ItemIsEditable)
        self.arv.blockSignals(False)
        self.arv.setCurrentItem(it)
        self.arv.editItem(it, 0)
        return True

    def _fechou(self, *_):
        """Caixa fechada (Enter já aplicou em setModelData; Esc: nada muda)."""
        self.editando = None

    def caixa(self) -> QLineEdit | None:
        """A caixa de nome aberta (testes)."""
        return self.arv.viewport().findChild(QLineEdit, "renomear")

    def confirmar(self, ch, texto: str):
        """Enter: manda para a janela (sinal renomear) se o nome é aceito; recusado → aviso, nome antigo fica."""
        try:
            novo = R.validar(self.arv.m, ch, texto)
        except ValueError as e:
            self.avisar(self.arv.item_de(ch), str(e))
            return
        if novo != R.nome_de(self.arv.m, ch):
            self.arv.renomear.emit(ch, novo)

    def avisar(self, it, txt: str):
        """Mensagem no registro da janela (se houver) e numa dica junto do item."""
        j = self.arv.window()
        if hasattr(j, "log") and j is not self.arv:
            j.log(f"Renomear: {txt}")
        self.ultimo_aviso = txt
        r = self.arv.visualItemRect(it) if it is not None else self.arv.viewport().rect()
        QToolTip.showText(self.arv.viewport().mapToGlobal(r.bottomLeft()), txt, self.arv.viewport())

    ultimo_aviso = ""


def menu(arv, mn, ch):
    """Botão direito › Renomear (F2) nos itens com nome próprio; plano da origem: entrada desligada com a dica."""
    if arv.m is None or not ch or ch[0] not in R.TIPOS or arv.renomeador.comando_aberto():
        return
    fixo = R.nome_fixo(arv.m, ch)
    if fixo:
        a = mn.addAction("Renomear (nome fixo)")
        a.setEnabled(False)
        a.setToolTip(fixo)
        mn.setToolTipsVisible(True)
        return
    if R.nome_de(arv.m, ch) is not None:
        mn.addAction("Renomear (F2)", lambda: arv.renomeador.editar(arv.item_de(ch)) if arv.item_de(ch) else None)


def renomear_na_janela(j, ch, novo: str) -> bool:
    """Aplica na janela: guarda o modelo (Ctrl+Z desfaz), renomeia no núcleo, atualiza ocultos e recarrega."""
    if not getattr(j, "proj", None):
        return False
    m = j.proj.sap
    try:
        R.validar(m, ch, novo)
    except ValueError as e:
        j.log(f"Renomear: {e}")
        return False
    j.marco()
    antigo = R.nome_de(m, ch)
    msg = R.renomear(m, ch, novo)
    nova = R.nova_chave(ch, novo.strip())
    guardados = _resultados_renomeados(j, ch, antigo, novo.strip())
    oc = getattr(j, "ocultos_vista", None)
    if isinstance(oc, set) and tuple(ch) in oc:            # esboço oculto continua oculto com o nome novo
        oc.discard(tuple(ch))
        oc.add(nova)
    aberto = bool(j.arvore.item_de(ch) and j.arvore.item_de(ch).isExpanded())
    if msg:
        j.log(msg + " (Ctrl+Z desfaz)")
    j.editor.recarregar()
    j._modelo_mudou()
    if guardados:
        _devolver_resultados(j, *guardados)
    it = j.arvore.item_de(nova)
    if it is not None:
        it.setExpanded(aberto)
        j.arvore.setCurrentItem(it)
    j.desenhar()
    return True


def _resultados_renomeados(j, ch, antigo, novo):
    """Padrão / combinação / perfil: guarda os resultados já com o nome novo (o _modelo_mudou os limparia) e leva o
    "padrão escondido" da árvore e a combinação escolhida para o nome novo. None nos demais itens."""
    from nucleo import renomear_cargas as RC
    if ch[0] not in RC.TIPOS or antigo is None or antigo == novo:
        return None
    if ch[0] == "padrao" and antigo in j.arvore.ocultos:
        j.arvore.ocultos.discard(antigo)
        j.arvore.ocultos.add(novo)
    aisc = dict(getattr(j, "aisc", None) or {})
    RC.renomear_resultados(j.proj, ch, antigo, novo, aisc)
    combo = j.cb_combo.currentText()
    return dict(j.proj.rodadas), aisc, (novo if combo == antigo else combo)


def _devolver_resultados(j, rodadas, aisc, combo):
    j.proj.rodadas.update(rodadas)
    j.aisc = aisc
    k = j.cb_combo.findText(combo)
    if k >= 0:
        j.cb_combo.setCurrentIndex(k)
    j._arvore_resultados()
    j._atualizar_painel_resultados()
    j._rodada_mudou()
