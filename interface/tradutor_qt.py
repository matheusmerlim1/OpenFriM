"""Botões e menus padrão do Qt (OK/Cancel/Close, menu de contexto das caixas de texto) no idioma da interface.

O PySide6 do pip não traz a pasta translations (qtbase_pt_BR.qm) e o QTranslator.load falhava calado: "Cancel" e
"Close" apareciam em inglês ao lado de "Aplicar" em todos os diálogos (UX A03, 25/dez). Agora um QTranslator
próprio responde os textos padrão do Qt (contextos QPlatformTheme, QMessageBox, QLineEdit, QWidgetTextControl,
QAbstractSpinBox) com o texto em português ou espanhol (tabela TEXTOS). Se houver um qtbase_<idioma>.qm (pasta do Qt ou interface/recursos/traducoes), ele também é
instalado e cobre o que a tabela não tem; sem ele fica um aviso no log (a tabela já cobre os botões)."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QTranslator


PASTA_QM = Path(__file__).resolve().parent / "recursos" / "traducoes"
CONTEXTOS = ("QPlatformTheme", "QDialogButtonBox", "QMessageBox", "QLineEdit", "QWidgetTextControl",
             "QAbstractSpinBox", "QWizard", "QColorDialog", "QInputDialog")
# texto-fonte do Qt (inglês) → (português, espanhol): a tabela já é a tradução (idioma_ignorar: por_arquivo)
TEXTOS = {
    "OK": ("OK", "Aceptar"), "Cancel": ("Cancelar", "Cancelar"), "Close": ("Fechar", "Cerrar"),
    "Apply": ("Aplicar", "Aplicar"), "Save": ("Salvar", "Guardar"), "Save All": ("Salvar tudo", "Guardar todo"),
    "Open": ("Abrir", "Abrir"), "&Yes": ("&Sim", "&Sí"), "Yes to &All": ("Sim para &todos", "Sí a &todo"),
    "&No": ("&Não", "&No"), "N&o to All": ("Nã&o para todos", "N&o a todo"), "Abort": ("Anular", "Anular"),
    "Retry": ("Repetir", "Reintentar"), "Ignore": ("Ignorar", "Ignorar"), "Discard": ("Descartar", "Descartar"),
    "Help": ("Ajuda", "Ayuda"), "Reset": ("Redefinir", "Restablecer"),
    "Restore Defaults": ("Restaurar padrões", "Restaurar valores predeterminados"),
    "Show Details...": ("Mostrar detalhes…", "Mostrar detalles…"),
    "Hide Details...": ("Ocultar detalhes…", "Ocultar detalles…"),
    "&Undo": ("&Desfazer", "&Deshacer"), "&Redo": ("&Refazer", "&Rehacer"), "Cu&t": ("&Recortar", "Cor&tar"),
    "&Copy": ("&Copiar", "&Copiar"), "&Paste": ("Co&lar", "&Pegar"), "Delete": ("Excluir", "Eliminar"),
    "Select All": ("Selecionar tudo", "Seleccionar todo"), "&Select All": ("&Selecionar tudo", "&Seleccionar todo"),
    "&Step up": ("&Aumentar", "&Aumentar"), "Step &down": ("&Diminuir", "&Disminuir"),
    "< &Back": ("< &Voltar", "< &Atrás"), "&Next >": ("&Avançar >", "&Siguiente >"),
    "&Finish": ("&Concluir", "&Finalizar"), "&Help": ("A&juda", "A&yuda"),
}
COLUNA = {"pt": 0, "es": 1}
_avisado: set = set()


class TradutorQt(QTranslator):
    """Responde só os textos padrão do Qt da tabela TEXTOS; o resto (None) segue para o próximo tradutor."""

    def __init__(self, cod: str, parent=None):
        super().__init__(parent)
        self.cod = cod

    def isEmpty(self) -> bool:  # noqa: N802 — nome do Qt
        return False

    def translate(self, contexto, fonte, desambiguacao=None, n=-1):  # noqa: ARG002 — assinatura do Qt
        if contexto not in CONTEXTOS:
            return None
        par = TEXTOS.get(fonte)
        return None if par is None else par[COLUNA.get(self.cod, 0)]


def _qm(app, cod: str):
    """qtbase_<cod>.qm da pasta do Qt ou dos recursos, se existir (None sem ele)."""
    nomes = ("qtbase_pt_BR", "qtbase_pt") if cod == "pt" else (f"qtbase_{cod}",)
    for pasta in (QLibraryInfo.path(QLibraryInfo.TranslationsPath), str(PASTA_QM)):
        for nome in nomes:
            tr = QTranslator(app)
            if tr.load(nome, pasta):
                return tr
    if cod not in _avisado:
        _avisado.add(cod)
        logging.getLogger(__name__).info("qtbase_%s.qm não encontrado; botões padrão pela tabela própria", cod)
    return None


def instalar(app, cod: str) -> None:
    """Troca os tradutores do Qt pelo idioma 'cod' (inglês = nenhum: os textos do Qt já são em inglês)."""
    if app is None:
        return
    for attr in ("_tradutor", "_tradutor_proprio"):
        velho = getattr(app, attr, None)
        if velho is not None:
            app.removeTranslator(velho)
        setattr(app, attr, None)
    if cod not in COLUNA:                      # inglês: os textos do Qt já são em inglês
        return
    qm = _qm(app, cod)
    if qm is not None:                         # instalado antes: a tabela própria (instalada depois) responde 1º
        app.installTranslator(qm)
        app._tradutor = qm
    proprio = TradutorQt(cod, app)
    app.installTranslator(proprio)
    app._tradutor_proprio = proprio
