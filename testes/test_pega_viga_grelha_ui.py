"""Grelha trava-viga no painel do Pega viga (pedido de 17/dez): campos novos habilitam conforme a escolha (montantes,
fileira de dentro, longarinas), o texto conta os montantes, ✓ cria com os feixes, os montantes e "Outras peças", e
nenhum texto do painel fica cortado nos temas claro e escuro (o tema do usuário volta ao que era)."""
from nucleo import ligar_tubos as LT
from nucleo import pega_viga as PV
from testes.test_chapas import app, j  # noqa: F401
from testes.test_pega_viga_ui import _escolher, _ok, _viga


def test_campos_da_grelha_habilitam_e_criam(j, monkeypatch):
    f = _viga(j)
    _escolher(j, monkeypatch, f)
    e = j.esb
    cs = e.pfs.campos
    assert not any(cs[k].isEnabled() for k in ("pv_n_mont", "pv_mont_L", "pv_mont_ext", "pv_mont_y", "pv_mont_dx"))
    assert "montantes" not in e.pfs.lb_sel.text()
    e.pfs.definir("pv_mont_lado", "ambos")
    assert all(cs[k].isEnabled() for k in ("pv_n_mont", "pv_mont_L", "pv_mont_ext", "pv_mont_y", "pv_mont_dx"))
    assert "9 transversais · 2 longarinas · 6 montantes · 6 grampos" in e.pfs.lb_sel.text()
    e.pfs.definir("pv_modo", "passa")
    assert not cs["pv_proj_dentro"].isEnabled() and not cs["pv_n_dentro"].isEnabled()
    e.pfs.definir("pv_modo", "alma")
    assert cs["pv_proj_dentro"].isEnabled() and cs["pv_n_dentro"].isEnabled()
    e.pfs.definir("pv_long_n", 0)
    assert not cs["pv_long_pos"].isEnabled() and not cs["pv_n_long"].isEnabled()
    e.pfs.definir("pv_long_n", 1)
    e.pfs.definir("pv_n", 0)                                   # encher o trecho a 1000 mm: 7 estações em 6 m
    assert "21 transversais" in e.pfs.lb_sel.text()
    e.pfs.definir("pv_n_fora", 3)
    e.pfs.definir("lig_ext", "sim")
    t = _ok(j)
    m = j.proj.sap
    assert t["pv_n_fora"] == 3 and isinstance(t["pv_n_fora"], int) and t["lig_ext"] == "sim"
    assert PV.resumo(t)["montante"] == 14
    assert any(m.barras[g]["secao"] == "TUBO 48.3x3.2 x3" for g in t["barras"])
    assert sum(LT.eh_ligacao(m, g) for g in t["barras"]) == 14 * 2 + 2 * 7


def test_painel_da_grelha_sem_texto_cortado(j, monkeypatch):
    """Com os montantes ligados (todos os campos habilitados) e o aviso mais comprido, nos temas claro e escuro."""
    from PySide6.QtWidgets import QApplication, QLabel
    antes = j.tema
    j.resize(1366, 768)
    j.show()
    f = _viga(j)
    try:
        for tema in ("claro", "escuro"):
            j.definir_tema(tema)
            _escolher(j, monkeypatch, f)
            j.esb.pfs.definir("pv_mont_lado", "ambos")
            j.esb.pfs.definir("pv_proj", 50.0)
            QApplication.processEvents()
            pfs = j.esb.pfs
            assert "montantes" in pfs.lb_sel.text()
            for lb in pfs.findChildren(QLabel):
                if lb.isVisible() and lb.text():
                    assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
            for w in pfs.campos.values():
                assert w.width() >= min(w.minimumSizeHint().width(), 60) - 1
            j.esb.fechar_solda()
    finally:
        j.definir_tema(antes)                                  # o tema fica salvo: volta ao do usuário
