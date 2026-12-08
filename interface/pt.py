"""Textos dos botões padrão do Qt em português (o PySide6 instalado não traz as traduções do Qt)."""
from PySide6.QtWidgets import QDialogButtonBox, QMessageBox

TEXTOS = {"Ok": "OK", "Cancel": "Cancelar", "Save": "Salvar", "Discard": "Não salvar", "Yes": "Sim", "No": "Não",
          "Close": "Fechar", "Apply": "Aplicar"}


def botoes(caixa: QDialogButtonBox) -> QDialogButtonBox:
    for nome, txt in TEXTOS.items():
        b = caixa.button(getattr(QDialogButtonBox, nome))
        if b is not None:
            b.setText(txt)
    return caixa


def perguntar(pai, titulo: str, texto: str, botoes_=QMessageBox.Yes | QMessageBox.No, padrao=None):
    mb = QMessageBox(QMessageBox.Question, titulo, texto, botoes_, pai)
    for nome, txt in TEXTOS.items():
        b = mb.button(getattr(QMessageBox, nome))
        if b is not None:
            b.setText(txt)
    if padrao is not None:
        mb.setDefaultButton(padrao)
    mb.exec()
    return mb.standardButton(mb.clickedButton()) if mb.clickedButton() else QMessageBox.Cancel
