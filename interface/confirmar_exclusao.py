"""Diálogo "Confirmar exclusão" (o "Confirm Delete" do SOLIDWORKS): o item a excluir, a lista "E todos os itens
dependentes" (nome + tipo) e as opções "Excluir também os dependentes" / "Quebrar as referências"; sem nenhuma das
duas, os dependentes ficam com ERRO na árvore (como no SOLIDWORKS) até serem corrigidos. Botões Sim / Sim para todos
(vários itens marcados) / Não / Cancelar. Item sem dependente segue o fluxo de antes (sem diálogo extra).

``excluir_com_dependencias(j, chave)`` é chamado pela janela no Del / Excluir da árvore; devolve True se tratou."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout)

from nucleo import dependencias as D

# tipos que já se excluíam pela árvore antes (sem dependente: mesmo fluxo, mesmas perguntas)
ANTIGOS = ("plano", "esboco", "chapa", "trelica", "membro", "membros", "acessorio", "pontual", "carga_area", "canto",
           "recurso_chapa", "aparo", "fixacao", "link", "nodal", "dist", "peso_proprio", "padrao", "combo", "sapata")
EFEITO = {"dependentes": "O item e todos os dependentes acima serão excluídos.",
          "quebrar": "Só o item sai. Os dependentes ficam válidos e independentes (a referência é quebrada).",
          "erro": "Só o item sai. Os dependentes ficam com ERRO (ícone vermelho na árvore) até você abrir cada um "
                  "e ajustar — a árvore mostra onde está o erro."}


class DialogoConfirmarExclusao(QDialog):
    """resposta: "sim" | "todos" | "nao" | "cancelar"; modo(): "dependentes" | "quebrar" | "erro"."""

    def __init__(self, parent, m, item, deps, varios: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Confirmar exclusão")
        self.resposta = "cancelar"
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Excluir o item a seguir?"))
        self.lb_item = QLabel(D.rotulo(m, item))
        f = QFont(self.lb_item.font())
        f.setBold(True)
        self.lb_item.setFont(f)
        v.addWidget(self.lb_item)
        v.addWidget(QLabel("E todos os itens dependentes:"))
        self.lista = QListWidget()
        cinza = QColor("#888888")
        for d in deps:
            txt = "    " * (d.get("nivel", 1) - 1) + D.rotulo(m, d["item"]) + (" — sai junto" if d["absorvido"] else "")
            it = QListWidgetItem(txt)
            it.setToolTip(d["vinculo"])
            it.setData(Qt.UserRole, d["item"])
            if d["absorvido"]:
                it.setForeground(cinza)
            self.lista.addItem(it)
        fm = QFontMetrics(self.lista.font())
        largura = max([fm.horizontalAdvance(self.lista.item(k).text()) for k in range(self.lista.count())] + [260])
        self.lista.setMinimumWidth(min(largura + 40, 900))
        self.lista.setMinimumHeight(min(22 * max(self.lista.count(), 3), 300))
        v.addWidget(self.lista)
        self.cb_dep = QCheckBox(D.MODOS["dependentes"])
        self.cb_quebrar = QCheckBox(D.MODOS["quebrar"])
        self.cb_dep.toggled.connect(lambda s: s and self.cb_quebrar.setChecked(False))
        self.cb_quebrar.toggled.connect(lambda s: s and self.cb_dep.setChecked(False))
        v.addWidget(self.cb_dep)
        v.addWidget(self.cb_quebrar)
        self.lb_efeito = QLabel()
        self.lb_efeito.setWordWrap(True)
        v.addWidget(self.lb_efeito)
        for cb in (self.cb_dep, self.cb_quebrar):
            cb.toggled.connect(self._efeito)
        self._efeito()
        h = QHBoxLayout()
        h.addStretch(1)
        self.botoes = {}
        for chave, texto in (("sim", "Sim"), ("todos", "Sim para todos"), ("nao", "Não"), ("cancelar", "Cancelar")):
            if chave == "todos" and not varios:
                continue
            b = QPushButton(texto)
            b.clicked.connect(lambda _=False, c=chave: self.responder(c))
            h.addWidget(b)
            self.botoes[chave] = b
        self.botoes["sim"].setDefault(True)
        v.addLayout(h)
        self.adjustSize()

    def _efeito(self, *_):
        self.lb_efeito.setText(EFEITO[self.modo()])

    def modo(self) -> str:
        return "dependentes" if self.cb_dep.isChecked() else "quebrar" if self.cb_quebrar.isChecked() else "erro"

    def responder(self, chave: str):
        self.resposta = chave
        (self.accept if chave in ("sim", "todos") else self.reject)()

    def perguntar(self) -> str:
        self.exec()
        return self.resposta


def _itens(ch) -> list[tuple]:
    if ch[0] == "membros":
        return [tuple(c) for c in ch[1]]
    if ch[0] == "varios":
        return [tuple(c) for c in ch[1]]
    return [tuple(ch)]


TEXTO_MODO = {"dependentes": "excluído(s) junto", "quebrar": "com a referência quebrada (sem erro)",
              "erro": "com ERRO — duplo clique no item vermelho da árvore para corrigir"}


def excluir_com_dependencias(j, ch) -> bool:
    """Del / Excluir na árvore: com dependentes, o diálogo; sem, o fluxo de antes (False) ou, nos tipos novos
    (material, área, linha…), exclui direto (Ctrl+Z desfaz). True = tratado aqui."""
    if not getattr(j, "proj", None):
        return False
    m = j.proj.sap
    itens = _itens(ch)
    deps = {it: D.dependentes(m, it) for it in itens}
    com = [it for it in itens if D.mostra_dialogo(deps[it])]
    if not com and ch[0] != "varios" and all(it[0] in ANTIGOS for it in itens):
        return False
    if getattr(j.esb, "ativo", False):
        j.esb.sair(True)
    marcou, msgs, modo_todos = False, [], None
    for it in itens:
        modo = "erro"
        if it in com:
            if modo_todos is None:
                dlg = DialogoConfirmarExclusao(j, m, it, deps[it], varios=len(com) > 1)
                r = dlg.perguntar()
                if r == "cancelar":
                    break
                if r == "nao":
                    continue
                modo = dlg.modo()
                if r == "todos":
                    modo_todos = modo
            else:
                modo = modo_todos
        if not marcou:
            j.marco()                                    # um marco só: Ctrl+Z desfaz o conjunto
            marcou = True
        rot = D.rotulo(m, it)
        D.excluir(m, it, modo)
        n = sum(1 for d in deps[it] if not d["absorvido"])
        msgs.append(f"{rot} excluído" + (f"; {n} dependente(s) {TEXTO_MODO[modo]}" if n else "") + " (Ctrl+Z desfaz).")
    if marcou:
        _depois(j, msgs)
    return True


def _depois(j, msgs):
    for x in msgs:
        j.log(x)
    j.destaque = None
    if hasattr(j, "barra_sel"):
        j.barra_sel = None
    j.modificado = True
    j.arvore.carregar(j.proj.sap)
    j.editor.recarregar()
    j._modelo_mudou()
