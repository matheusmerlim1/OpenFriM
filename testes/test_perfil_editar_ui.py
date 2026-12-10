"""Diálogo Editar perfil: dimensões, desenho cotado e tabela original × editado recalculada."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from nucleo import modelador as M  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _dlg(nome="W250X32.7"):
    from interface.perfil_editar_ui import editar_perfil
    return editar_perfil(None, M.secao_catalogo(nome, "A36"), nome, "A36", M.catalogo()[nome], exec_=False)


def test_abre_com_as_dimensoes_do_perfil(app):
    d = _dlg()
    c = M.catalogo()["W250X32.7"]
    assert d.forma() == "I" and d.sp["d"].value() == pytest.approx(c["d"]) and d.sp["r"].value() > 0
    assert d.ed_nome.text() == "W250X32.7-ED"
    assert d.tab.item(0, 2).text() in ("+0.0 %", "-0.0 %")                    # sem mudança: área igual


def test_mudar_altura_recalcula_a_tabela(app):
    d = _dlg()
    i33 = d.nova["I33"]
    d.definir(d=300)
    assert d.nova["I33"] > i33 and d.nova["t3"] == 300
    linha = [k for k, *_ in __import__("nucleo.perfil_editavel", fromlist=["PROPS"]).PROPS].index("I33")
    assert d.tab.item(linha, 2).text().startswith("+")
    d.grab()                                                                  # desenho cotado pinta sem erro


def test_dimensao_invalida_bloqueia_ok(app):
    from PySide6.QtWidgets import QDialogButtonBox
    d = _dlg()
    d.definir(tw=500)
    assert d.nova is None and "inválidas" in d.lb_erro.text()
    assert not d.bts.button(QDialogButtonBox.Ok).isEnabled()
    d.grab()
    d.definir(tw=6)
    assert d.bts.button(QDialogButtonBox.Ok).isEnabled()


def test_trocar_forma_mostra_so_as_dimensoes_dela(app):
    d = _dlg()
    d.cb_forma.setCurrentIndex(list(__import__("nucleo.perfil_editavel", fromlist=["FORMAS"]).FORMAS).index("Pipe"))
    assert not d.sp["bf"].isVisibleTo(d) and d.sp["tw"].isVisibleTo(d)
    assert d.form.labelForField(d.sp["d"]).text() == "Diâmetro externo D"
    assert d.nova["Shape"] == "Pipe"
    d.grab()


def test_ok_devolve_nome_e_secao(app):
    d = _dlg()
    d.ed_nome.setText("VIGA-ESPECIAL")
    d.definir(bf=160)
    d._ok()
    nome, s = d.resultado
    assert nome == "VIGA-ESPECIAL" and s["SectionName"] == nome and s["t2"] == 160 and s["Material"] == "A36"


def test_nome_livre():
    from interface.perfil_editar_ui import nome_livre
    m = M.novo_modelo()
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1000, 0, 0)
    m.secoes["P"] = M.secao_catalogo("W250X32.7", "A36")
    f = M.adicionar_barra(m, a, b, "P")
    assert nome_livre(m, "Q") == "Q"
    assert nome_livre(m, "P") == "P-2"                     # usada por outra barra: não sobrescreve
    assert nome_livre(m, "P", [f]) == "P-2"                # 10/dez: editado é SEMPRE perfil novo (nunca sobrescreve)


def test_editar_nao_aceita_nome_existente(tmp_path, monkeypatch):
    """10/dez: "ao editar um perfil ele tem que ser salvo como um novo perfil, não alterar o existente"."""
    import pytest
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "c.ini"))
    from interface.perfil_editar_ui import DialogoEditarPerfil

    class Pai(QtWidgets.QWidget):
        pass
    pai = Pai()
    m = M.novo_modelo()
    m.secoes["W250X32.7-ED"] = M.secao_catalogo("W250X32.7", "A36")
    pai._m = m
    d = DialogoEditarPerfil(pai, M.secao_catalogo("W250X32.7", "A36"), "W250X32.7", "A36")
    assert d.ed_nome.text() == "W250X32.7-ED-2"                    # o sugerido já é livre
    for ruim in ("W250X32.7", "W250X32.7-ED", "W310X38.7"):       # original, do modelo, do catálogo
        d.ed_nome.setText(ruim)
        d._ok()
        assert d.resultado is None and "NOVO" in d.lb_erro.text()
    d.ed_nome.setText("MEU-W")
    d._ok()
    assert d.resultado and d.resultado[0] == "MEU-W"
