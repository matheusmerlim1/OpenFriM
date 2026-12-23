"""Caixa de aviso que não trava a janela (importação do SAP2000, documento de origem mudou) — uma por vez.

Rodada 8 de tempo (23/dez): a caixa tinha a janela como pai e só a referência Python era trocada a cada modelo
aberto; o objeto do Qt ficava vivo como filho da janela até o programa fechar (um QMessageBox a mais por abertura
com avisos). Agora a caixa anterior é fechada e apagada, e a caixa se apaga sozinha ao clicar OK."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox


def fechar(cx) -> None:
    """Fecha e apaga uma caixa anterior (já apagada pelo Qt: nada a fazer)."""
    if cx is None:
        return
    try:
        cx.close()
        cx.deleteLater()
    except RuntimeError:                               # o Qt já apagou (WA_DeleteOnClose depois do OK)
        pass


def mostrar(pai, atributo: str, titulo: str, texto: str) -> QMessageBox:
    """QMessageBox não modal guardado em pai.<atributo>; a caixa anterior do mesmo atributo sai antes."""
    fechar(getattr(pai, atributo, None))
    cx = QMessageBox(QMessageBox.Information, titulo, texto, QMessageBox.Ok, pai)
    cx.setModal(False)
    cx.setAttribute(Qt.WA_DeleteOnClose)
    cx.show()
    setattr(pai, atributo, cx)
    return cx
