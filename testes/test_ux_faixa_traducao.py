"""UX A02 (25/dez): em en/es ~30 rótulos da faixa saíam meio traduzidos ("Dimension inteligente", "Check lajes",
"Member estrutural", "Loads pré-estabelecidas"): o botão grande quebrava o texto em 2 linhas ANTES de traduzir e o
motor traduzia linha a linha. Agora a frase inteira é traduzida e só depois quebrada. O teste varre todos os rótulos
da faixa (abas, botões grandes e pequenos, menus dos botões) em en/es: cada um é a tradução da frase inteira do
dicionário e não tem palavra portuguesa."""
import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import idioma as I  # noqa: E402

PT_SO = {"en": {"de", "do", "da", "dos", "das", "nas", "nos", "na", "e", "com", "em", "pelo", "pela", "não",
                "lajes", "perfil", "perfis", "cargas", "estrutural", "inteligente", "otimizada", "abraçadeiras"},
         "es": {"do", "da", "dos", "das", "nas", "nos", "na", "com", "em", "pelo", "pela", "não", "lajes",
                "abraçadeiras", "otimizada", "pré-estabelecidas", "estrutural)"}}
ACENTO_PT = re.compile("[ãõçêâô]")


@pytest.fixture(scope="module", params=["en", "es"])
def lingua(request):
    from interface import idioma_qt
    velho = os.environ.get("OPENFRIM_IDIOMA")
    os.environ["OPENFRIM_IDIOMA"] = request.param
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    idioma_qt.iniciar()
    yield request.param
    os.environ.pop("OPENFRIM_IDIOMA", None)
    if velho:
        os.environ["OPENFRIM_IDIOMA"] = velho
    idioma_qt.desinstalar()


@pytest.fixture()
def janela(lingua):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    yield lingua, j
    j.modificado = False
    j.close()


def _rotulos(j):
    """(original em português, texto na tela) de cada rótulo da faixa."""
    from PySide6.QtWidgets import QToolButton
    from interface.idioma_qt import exibido
    r = [(j.cm.abas.tabText(i), exibido(j.cm.abas, "tabText", i)) for i in range(j.cm.abas.count())]
    for pag in j.cm.paginas.values():
        for b in pag.findChildren(QToolButton):
            if b.defaultAction() is not None:
                r.append((b.text(), exibido(b, "text")))
            if b.menu() is not None:
                r += [(a.text(), exibido(a, "text")) for a in b.menu().actions() if a.text()]
    return r


def test_faixa_toda_traduzida_pela_frase_inteira(janela):
    lingua, j = janela
    tr = I.carregar(lingua)
    erros = []
    for pt, tela in _rotulos(j):
        frase, mostrado = pt.replace("\n", " "), tela.replace("\n", " ")
        if frase in tr.exato and mostrado != tr.texto(frase):
            erros.append((pt, tela, tr.texto(frase)))
        palavras = set(re.findall(r"[\wÀ-ÿ\-)]+", mostrado.lower()))
        if frase != mostrado and (palavras & PT_SO[lingua] or (lingua == "en" and ACENTO_PT.search(mostrado))):
            erros.append((pt, tela))
    assert erros == [], erros[:10]


def test_rotulo_quebrado_depois_de_traduzir(janela):
    lingua, j = janela
    from interface.idioma_qt import exibido
    b = j.cm.paginas[next(k for k in j.cm.paginas if k.startswith("2 "))].botoes["Membro estrutural"]
    assert exibido(b, "text").replace("\n", " ") == I.texto("Membro estrutural")
    assert b.text() == "Membro\nestrutural"                                 # a lógica vê o português
