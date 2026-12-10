"""Campo de perfil do "Novo" (pedido de 10/dez): escolher o perfil numa lista do catálogo por família, não só digitar."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

CAT = {"W150X13": {"familia": "W (AISC)", "d": 148, "bf": 100, "A": 1630},
       "W250X32.7": {"familia": "W (AISC)", "d": 258, "bf": 146, "A": 4180},
       "C100X6.7": {"familia": "C (AISC)", "d": 102, "bf": 40, "A": 849},
       "W200X15": {"familia": "W (Gerdau)", "d": 200, "bf": 100, "A": 1940}}


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_familias_ordenadas_e_perfis_por_altura():
    from interface.campo_perfil import familias
    g = familias(CAT)
    assert list(g) == ["C (AISC)", "W (AISC)", "W (Gerdau)"]                  # AISC antes de Gerdau
    assert g["W (AISC)"] == ["W150X13", "W250X32.7"]


def test_escolher_na_lista_e_digitar(app):
    from interface.campo_perfil import CampoPerfil
    w = CampoPerfil("w250x32.7", cat=CAT)                     # minúsculas → nome do catálogo, família certa
    assert w.text() == "W250X32.7" and w.cb_familia.currentText() == "W (AISC)"
    assert w.perfis_da_lista() == ["W150X13", "W250X32.7"]
    vistos = []
    w.textChanged.connect(vistos.append)
    w.cb_familia.setCurrentText("C (AISC)")                    # troca a família: lista muda e pega o 1º perfil
    assert w.perfis_da_lista() == ["C100X6.7"] and w.text() == "C100X6.7" and vistos[-1] == "C100X6.7"
    assert "d = 102" in w.cb_perfil.toolTip()
    w.setText("W200X15")
    assert w.cb_familia.currentText() == "W (Gerdau)" and w.text() == "W200X15"
    w.cb_perfil.setEditText("QUALQUER")                        # digitar continua possível
    assert w.text() == "QUALQUER"


def test_novo_modelo_usa_a_lista_do_catalogo(app):
    from interface.campo_perfil import CampoPerfil
    from interface.novo_modelo_ui import DialogoNovo
    d = DialogoNovo(None, "escada")
    perfis = [w for w in d.campos.values() if isinstance(w, CampoPerfil)]
    assert len(perfis) >= 2                                    # longarinas, degraus, pilares do patamar
    w = perfis[0]
    assert w.perfis_da_lista() and w.text() in w.perfis_da_lista()
    outro = next(n for n in w.perfis_da_lista() if n != w.text())
    w.cb_perfil.setCurrentText(outro)
    chave = next(k for k, v in d.campos.items() if v is w)
    assert d.valores()[chave] == outro and d.bt_ok.isEnabled()
