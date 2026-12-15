"""Botões de soldagem na interface (15/dez): cada ferramenta da aba 2 Perfil — clique na vista, PropertyManager, ✓
aplica (Ctrl+Z desfaz), ✗ cancela."""
import numpy as np
import pytest

from nucleo import acessorios as ACC
from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import modelador as MD
from testes.test_chapas import XY, _esboco_ret, app, j  # noqa: F401


def _cliques(j, monkeypatch, *ents):
    """A vista devolve, clique a clique, as entidades dadas (barra ou nó)."""
    fila = list(ents)
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: fila.pop(0))


def _portico(j):
    from nucleo.edicao.secoes import secao_para
    m = j.proj.sap
    sec = secao_para(m, "W200X26.6", "A36")
    a, b, c = (MD.adicionar_no(m, *p) for p in ((0, 0, 0), (2000, 0, 0), (2000, 0, 2000)))
    f1, f2 = MD.adicionar_barra(m, a, b, sec), MD.adicionar_barra(m, b, c, sec)
    j.editor.recarregar()
    j._modelo_mudou()
    return m, (a, b, c), (f1, f2), sec


def test_aparar_estender_por_dois_cliques_e_desfazer(j, monkeypatch):
    m, (a, b, c), (f1, f2), sec = _portico(j)
    g = MD.adicionar_barra(m, MD.adicionar_no(m, 1000, 0, 1000), MD.adicionar_no(m, 1500, 0, 1000), sec)
    j.ac_aparar.trigger()
    assert j.esb.ferr_solda == "aparar" and j.canto.modo == "soldagem"
    _cliques(j, monkeypatch, g, f2)
    j.esb.clique_solda(0, 0)
    j.esb.clique_solda(0, 0)
    assert np.allclose(m.juntas[m.barras[g]["j"]], [2000, 0, 1000])           # foi até o pilar
    j.desfazer()
    assert np.allclose(j.proj.sap.juntas[j.proj.sap.barras[g]["j"]], [1500, 0, 1000])
    j.esb.fechar_solda()
    assert j.esb.ferr_solda is None


def test_tampa_reforco_e_solda_pelo_painel(j, monkeypatch):
    m, (a, b, c), (f1, f2), _ = _portico(j)
    e = S.esboco_do_modelo(m)
    j.ac_tampa.trigger()
    monkeypatch.setattr(j.esb, "_tela", lambda p: np.asarray(p, float)[[0, 2]])  # tela = vista de frente (x, z)
    _cliques(j, monkeypatch, f2)
    j.esb.clique_solda(2000, 1900)                                              # perto da ponta de cima
    j.esb.pfs.definir("espessura", 10.0)
    j.canto._ok()
    (t,) = e["acessorios"]
    assert (t["tipo"], t["barras"], t["ponta"], t["espessura"]) == ("tampa", [f2], "j", 10.0)
    j.ac_reforco.trigger()
    _cliques(j, monkeypatch, b)
    j.esb.clique_solda(0, 0)
    j.esb.pfs.definir("d1", 200.0)
    j.esb.aplicar_solda()
    assert any(x.get("reforco") == "Reforço1" for x in m.areas.values())
    j.ac_solda.trigger()
    _cliques(j, monkeypatch, a)
    assert j.esb.clique_solda(0, 0) is False                                 # nó com uma barra só
    _cliques(j, monkeypatch, b)
    j.esb.clique_solda(0, 0)
    j.desenhar()                                                              # tampa, reforço e marca sem erro
    j.esb.aplicar_solda()
    assert [x["tipo"] for x in e["acessorios"]] == ["tampa", "reforco", "solda"]
    assert "Solda1" in j.esb.texto_lista_soldas() and "Total" in j.esb.texto_lista_soldas()
    j.ac_tampa.trigger()                                                      # ✗ não cria nada
    j.esb.fechar_solda()
    assert len(e["acessorios"]) == 3


def test_corte_furo_e_chanfro_na_chapa_clicada(j):
    m = j.proj.sap
    CH.nova(m.esboco, _esboco_ret(m, 1000, 600), 10.0, "A36")
    CH.reconstruir(m)
    corte = _esboco_ret(m, 900, 200)                                          # tira 900 × 200 do canto (0, 0): a chapa vira um L
    c = CH.lista(m.esboco)[0]
    raio = {"xy": (500.0, 300.0)}
    j.esb._raio = lambda x, y: [np.array([*raio["xy"], 900.0]), np.array([*raio["xy"], -900.0])]
    j.ac_corte.trigger()
    j.esb.clique_solda(0, 0)
    j.esb.pfs.definir("esboco", corte)
    j.esb.aplicar_solda()
    assert c["cortes"] == [corte]
    j.ac_furo.trigger()
    j.esb.pfs.definir("parafuso", "M16")
    assert j.esb.pfs.valores()["diametro"] == pytest.approx(17.5)               # ISO 273
    for xy in ((950.0, 300.0), (950.0, 500.0)):
        raio["xy"] = xy
        j.esb.clique_solda(0, 0)
    j.esb.aplicar_solda()
    assert [f[3] for f in c["furos_assist"]] == [17.5, 17.5]
    j.ac_chanfro.trigger()
    raio["xy"] = (5.0, 595.0)
    j.esb.clique_solda(0, 0)
    j.esb.pfs.definir("d", 30.0)
    j.esb.aplicar_solda()
    assert c["chanfros"] == [[0.0, 600.0, 0.0, 30.0]]
    k = next(k for k, a in m.areas.items() if a.get("chapa"))
    assert len(m.areas[k]["furos"]) == 2 and len(m.areas[k]["nos"]) == 7      # L (6 cantos) + 1 do chanfro
    j.desfazer()
    assert not CH.lista(j.proj.sap.esboco)[0].get("chanfros")
    assert isinstance(ACC.lista_soldas(j.proj.sap), list)
