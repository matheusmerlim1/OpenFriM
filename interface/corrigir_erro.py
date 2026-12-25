"""Corrigir um item com erro de referência (duplo clique no item vermelho da árvore, como no SOLIDWORKS): mostra ONDE
está o erro (a mensagem de nucleo.dependencias.erros) e deixa escolher — trocar a referência (outro plano para o
esboço; outro esboço para a chapa/furo), quebrar a referência (o item fica válido e independente), abrir o editor do
item (canto, combinação, Aparar/Estender, membro…: ao confirmar com ✓, o erro some) ou excluir o item.
Ctrl+Z desfaz a correção. ``corrigir(j, chave)`` devolve True se tratou o duplo clique."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from nucleo import dependencias as D

EDITOR = ("canto", "combo", "aparo", "membro", "acessorio", "padrao", "fixacao", "link")


def erros_da_chave(m, ch) -> list[dict]:
    """Erros que aparecem no item da árvore ch (a seção aparece nos membros dela; a carga, na pasta)."""
    from interface.estudo_pm.arvore_dependencias import chaves_arvore
    ch = tuple(ch)
    return [x for x in D.erros(m) if ch in chaves_arvore(m, x["item"], {ch})]


class DialogoCorrigir(QDialog):
    """resposta: "trocar" | "quebrar" | "editor" | "excluir" | "cancelar"."""

    def __init__(self, parent, m, ch, errs, opcoes=(), editavel: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Corrigir erro de referência")
        self.resposta = "cancelar"
        self.botoes = {}
        v = QVBoxLayout(self)
        v.addWidget(QLabel(f"Erro em: {D.rotulo(m, ch)}"))
        self.lb_erro = QLabel("\n".join("⚠ " + x["msg"] for x in errs))
        self.lb_erro.setStyleSheet("color: #d32f2f; font-weight: bold;")
        self.lb_erro.setWordWrap(True)
        v.addWidget(self.lb_erro)
        self.cb = QComboBox()
        if opcoes:
            h = QHBoxLayout()
            h.addWidget(QLabel("Nova referência:"))
            self.cb.addItems(list(opcoes))
            h.addWidget(self.cb, 1)
            self._botao(h, "trocar", "Trocar referência")
            v.addLayout(h)
        h = QHBoxLayout()
        self._botao(h, "quebrar", "Quebrar a referência")
        if editavel:
            self._botao(h, "editor", "Abrir editor")
        self._botao(h, "excluir", "Excluir…")
        h.addStretch(1)
        self._botao(h, "cancelar", "Cancelar")
        v.addLayout(h)
        self.adjustSize()

    def _botao(self, h, chave, texto):
        b = QPushButton(texto)
        b.clicked.connect(lambda _=False, c=chave: self.responder(c))
        h.addWidget(b)
        self.botoes[chave] = b

    def responder(self, chave):
        self.resposta = chave
        (self.reject if chave == "cancelar" else self.accept)()

    def perguntar(self) -> str:
        self.exec()
        return self.resposta


def corrigir(j, ch) -> bool:
    if not getattr(j, "proj", None) or not ch:
        return False
    m = j.proj.sap
    errs = erros_da_chave(m, ch)
    if not errs:
        return False
    item = tuple(ch)
    dlg = DialogoCorrigir(j, m, item, errs, D.opcoes_troca(m, item) if any(x["item"] == item for x in errs) else (),
                          item[0] in EDITOR)
    r = dlg.perguntar()
    if r == "cancelar":
        return True
    onde = "; ".join(x["msg"] for x in errs)
    if r == "editor":
        j.log(f"Corrigir no editor — {onde}. Ao confirmar (✓), o erro some da árvore.")
        if item[0] == "combo":
            j._arvore_acao("nova_combo", item[1])
            return True
        return False                                    # segue para o editor de sempre
    from PySide6.QtCore import QTimer                   # a árvore é refeita depois do duplo clique (o item clicado
    if r == "excluir":                                  # ainda está em uso pelo Qt durante o sinal)
        QTimer.singleShot(0, j, lambda: j._arvore_excluir(item))
        return True
    j.marco()
    try:
        if r == "trocar":
            D.trocar_referencia(m, item, dlg.cb.currentText())
            j.log(f"{D.rotulo(m, item)}: referência trocada para {dlg.cb.currentText()} (Ctrl+Z desfaz).")
        else:
            for it in dict.fromkeys(x["item"] for x in errs):
                D.reparar(m, it)
            j.log(f"{D.rotulo(m, item)}: referência quebrada — {onde} (Ctrl+Z desfaz).")
    except (ValueError, KeyError, IndexError) as e:
        QMessageBox.warning(j, "Corrigir erro de referência", str(e))
    from interface.confirmar_exclusao import _depois
    QTimer.singleShot(0, j, lambda: _depois(j, []))
    return True
