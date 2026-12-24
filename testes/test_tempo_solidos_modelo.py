"""Rodada 19 de tempo: fora do lote, o sólido dos perfis (Modelo (seções), Cargas) é guardado pelo conteúdo do
modelo (interface/janela/solidos_modelo): trocar de combinação não refaz a malha; mudar a geometria, a seção, o
cardinal, o ângulo, o joint offset, o contorno do catálogo ou as barras pedidas refaz. O guardado é igual bit a bit ao
feito de novo."""
import numpy as np
import pytest

pytest.importorskip("pyvista")

from interface import perfil_ui as PU  # noqa: E402
from interface.janela import solidos_modelo as SM  # noqa: E402
from interface.janela.selecao import SelecaoMixin  # noqa: E402
from testes.modelos_grandes import andaime_grande  # noqa: E402


class _J:
    _solido = SelecaoMixin._solido
    _base_solidos = SelecaoMixin._base_solidos
    _plotters_lote = None


def _contar(monkeypatch):
    n = []
    orig = PU.malha_modelo

    def contar(m, barras=None):
        n.append(1)
        return orig(m, barras)
    monkeypatch.setattr(PU, "malha_modelo", contar)
    return n


def _iguais(a, b):
    assert (a is None) == (b is None)
    for x, y in zip(a or (), b or ()):
        assert x.n_points == y.n_points and x.n_cells == y.n_cells
        assert np.array_equal(np.asarray(x.points), np.asarray(y.points))
        assert np.array_equal(np.asarray(x.faces if x.faces.size else x.lines),
                              np.asarray(y.faces if y.faces.size else y.lines))
        for k in x.point_data:
            assert np.array_equal(x.point_data[k], y.point_data[k])
        for k in x.cell_data:
            assert np.array_equal(x.cell_data[k], y.cell_data[k])


def _pedir(j, m, fs):
    return j._solido(m, fs, j._base_solidos(m))


def test_guardado_igual_ao_novo_e_sem_refazer(monkeypatch):
    m = andaime_grande(2, 1, 2, n_combos=3)
    fs = list(m.barras)
    novo = PU.solido_pronto(PU.malha_modelo(m, fs))
    n = _contar(monkeypatch)
    j = _J()
    a = _pedir(j, m, fs)
    assert _pedir(j, m, fs) is a and len(n) == 1          # mesmo modelo (troca de combinação): não refaz
    _iguais(novo, a)
    _pedir(j, m, fs[:4])
    assert len(n) == 2                                     # outras barras: outro sólido
    _pedir(j, m, fs[::-1])
    assert len(n) == 3                                     # ordem conta


@pytest.mark.parametrize("mudar", ["junta", "secao", "cardinal", "ang", "jt_off", "t3", "oculto", "nova_barra"])
def test_qualquer_mudanca_refaz_igual_ao_novo(monkeypatch, mudar):
    m = andaime_grande(2, 1, 2, n_combos=1)
    fs = list(m.barras)
    j = _J()
    _pedir(j, m, fs)
    b = m.barras[fs[0]]
    if mudar == "junta":
        m.juntas[b["j"]][2] += 1.0                         # no lugar (mesmo array)
    elif mudar == "secao":
        m.secoes["OUTRA"] = dict(m.secoes[b["secao"]], t3=200.0, t2=200.0, Shape="Box/Tube")
        b["secao"] = "OUTRA"
    elif mudar == "cardinal":
        b["cardinal"] = 8
    elif mudar == "ang":
        b["ang"] = 30.0
    elif mudar == "jt_off":
        b["jt_off"] = {"sis": "Global", "i": [0.0, 0.0, 50.0], "j": [0.0, 0.0, 0.0]}
    elif mudar == "t3":
        m.secoes[b["secao"]]["t3"] = float(m.secoes[b["secao"]].get("t3", 0) or 0) + 10.0
    elif mudar == "oculto":
        m.ocultos_vista = {"barras": [fs[0]]}
    else:
        m.barras[max(fs) + 1] = dict(b)
    n = _contar(monkeypatch)
    a = _pedir(j, m, fs)
    assert len(n) == 1
    _iguais(PU.solido_pronto(PU.malha_modelo(m, fs)), a)


def test_contorno_do_catalogo_entra_na_chave(monkeypatch):
    from nucleo import perfil_3d as P3
    m = andaime_grande(1, 1, 1, n_combos=1)
    b1 = SM.chave_base(m)
    orig = P3._contorno_catalogo
    monkeypatch.setattr(P3, "_contorno_catalogo",
                        lambda s: [np.array([[-30.0, -30], [30, -30], [30, 30], [-30, 30]])])
    b2 = SM.chave_base(m)
    monkeypatch.setattr(P3, "_contorno_catalogo", orig)
    assert b1 != b2 and SM.chave_base(m) == b1


def test_sem_hash_sempre_de_novo_e_limite(monkeypatch):
    m = andaime_grande(1, 1, 1, n_combos=1)
    fs = list(m.barras)
    n = _contar(monkeypatch)
    j = _J()
    j._solido(m, fs, None)
    j._solido(m, fs, None)
    assert len(n) == 2
    monkeypatch.setattr(SM, "MAX_ITENS", 3)
    base = SM.chave_base(m)
    for k in range(1, 6):
        j._solido(m, fs[:k], base)
    assert len(j._solidos_modelo) == 3
    monkeypatch.setattr(SM, "MAX_BYTES", 1)
    j._solido(m, fs[:6], base)
    assert len(j._solidos_modelo) == 1                     # fica só o último


def test_troca_de_combinacao_na_janela_nao_refaz(tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto(tmp_path / "m.$2k", tmp_path / "t", andaime_grande(2, 1, 2, n_combos=4)))
        j.cb_combo.setCurrentIndex(1)
        app.processEvents()
        antes = {k: a.mapper.dataset for k, a in j.vista.actors.items() if k.startswith("perfil_")}
        assert antes
        n = _contar(monkeypatch)
        j.cb_combo.setCurrentIndex(2)
        app.processEvents()
        assert not n
        depois = {k: a.mapper.dataset for k, a in j.vista.actors.items() if k.startswith("perfil_")}
        assert set(antes) == set(depois)
        _iguais([antes[k] for k in sorted(antes)], [depois[k] for k in sorted(depois)])
        m = j.proj.sap
        novo = PU.solido_pronto(PU.malha_modelo(m, list(m.barras)))
        if set(depois) == {"perfil_0", "perfil_0_arestas"}:
            _iguais([novo[1], novo[2]], [depois["perfil_0"], depois["perfil_0_arestas"]])
    finally:
        j.modificado = False
        j.close()
