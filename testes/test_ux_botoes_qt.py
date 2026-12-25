"""UX A03 (25/dez): botões padrão do Qt (Cancel/Close/OK…) e menu de contexto das caixas de texto no idioma da
interface — o PySide6 do pip não traz qtbase_pt_BR.qm e "Cancel"/"Close" saíam em inglês em todo diálogo."""
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLineEdit

from interface import tradutor_qt
from nucleo import idioma as I

B = QDialogButtonBox.StandardButton


def _textos():
    app = QApplication.instance() or QApplication([])
    caixa = QDialogButtonBox(B.Ok | B.Cancel | B.Close | B.Apply | B.Yes | B.No | B.Save | B.Discard | B.Help)
    caixa_texto = QLineEdit()
    menu = caixa_texto.createStandardContextMenu()
    return app, {b.text().replace("&", "") for b in caixa.buttons()}, [a.text().split("\t")[0] for a in menu.actions()]


def test_portugues():
    app = QApplication.instance() or QApplication([])
    tradutor_qt.instalar(app, "pt")
    _, botoes, menu = _textos()
    assert {"Cancelar", "Fechar", "Aplicar", "Salvar", "Descartar", "Sim", "Não", "Ajuda"} <= botoes, botoes
    assert not botoes & {"Cancel", "Close", "Apply", "Save", "Yes", "No"}
    assert "&Copiar" in menu and "Selecionar tudo" in menu


def test_espanhol_e_ingles():
    app = QApplication.instance() or QApplication([])
    try:
        I.definir("es")
        tradutor_qt.instalar(app, "es")
        _, botoes, _ = _textos()
        assert {"Cancelar", "Cerrar", "Aplicar", "Guardar"} <= botoes, botoes
        assert "Fechar" not in botoes and "Salvar" not in botoes
        I.definir("en")
        tradutor_qt.instalar(app, "en")
        _, botoes, _ = _textos()
        assert {"Cancel", "Close", "Apply"} <= botoes
    finally:
        I.definir("pt")
        tradutor_qt.instalar(app, "pt")


def test_tabela_completa():
    """Cada texto padrão tem português e espanhol, e nenhum espanhol ficou igual a um português diferente dele."""
    for fonte, (pt, es) in tradutor_qt.TEXTOS.items():
        assert pt and es, fonte
    pt = {p for p, _ in tradutor_qt.TEXTOS.values()}
    assert not ({e for _, e in tradutor_qt.TEXTOS.values()} & {"Fechar", "Salvar", "Excluir", "Ajuda", "Colar"} & pt)
