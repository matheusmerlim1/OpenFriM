"""Andaime na interface (15/dez): botão Andaime (retângulo → grade de vãos e níveis, tubo Ø48,3 × 3,2 ajustável),
clicar num tubo abre a feature inteira, Ajustar tubo (3 tubos juntos viram 2 ou 5), Remover tubo, Incluir tubo entre
dois nós e Treliça com 5 tubos — tudo pelo PropertyManager, ✓ e Ctrl+Z."""
from nucleo import esboco as S
from testes.test_chapas import app, j  # noqa: F401

RET = [(0, 0, 0), (7500, 0, 0), (7500, 1200, 0), (0, 1200, 0)]


def _cliques(j, monkeypatch, linhas=(), ents=()):
    """A vista devolve, clique a clique, as linhas do esboço e as barras/nós dados."""
    fl, fe = list(linhas), list(ents)
    monkeypatch.setattr(j.esb, "linha_na_tela", lambda x, y, tol_px=10.0: fl.pop(0) if fl else None)
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: fe.pop(0) if fe else None)


def _barra(m, a, b):
    return next(f for f, x in m.barras.items() if {tuple(m.juntas[x["i"]]), tuple(m.juntas[x["j"]])} ==
                {tuple(map(float, a)), tuple(map(float, b))})


def _no(m, p):
    return next(n for n, c in m.juntas.items() if tuple(c) == tuple(map(float, p)))


def _andaime(j, monkeypatch):
    e = S.esboco_do_modelo(j.proj.sap)
    for k in range(4):
        S.nova_linha(e, RET[k], RET[(k + 1) % 4])
    j.ac_andaime.trigger()
    assert j.esb.ferr_solda == "andaime" and j.esb.pfs.valores()["diametro"] == 48.3
    _cliques(j, monkeypatch, [2])
    assert j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("altura", 4000.0)
    assert len(j.esb.segmentos_previa()) == 62                                 # prévia = o que vai ser criado
    j.canto._ok()
    (t,) = e["trelicas"]
    return t


def test_andaime_criar_e_clicar_num_tubo_abre_tudo(j, monkeypatch):
    m = j.proj.sap
    t = _andaime(j, monkeypatch)
    assert t["tipo"] == "andaime" and len(t["barras"]) == 62 and len(m.restricoes) == 8
    j.ac_trelica.trigger()                                                    # outro botão, clique num tubo do andaime
    _cliques(j, monkeypatch, [], [t["barras"][5]])
    assert j.esb.clique_trelica(0, 0)
    assert j.esb.ferr_solda == "andaime" and j.esb._fs["editar"] == "Andaime-1"   # o conjunto todo, como um só
    j.esb.pfs.definir("diametro", 60.3)
    j.esb.pfs.definir("parede", 3.9)
    j.esb.aplicar_solda()
    assert {m.barras[f]["secao"] for f in t["barras"]} == {"TUBO 60.3x3.9"} and len(t["barras"]) == 62
    j.desfazer()
    assert {j.proj.sap.barras[f]["secao"] for f in S.esboco_do_modelo(j.proj.sap)["trelicas"][0]["barras"]} == \
           {"TUBO 48.3x3.2"}


def test_ajustar_remover_incluir_tubo(j, monkeypatch):
    m = j.proj.sap
    t = _andaime(j, monkeypatch)
    f = _barra(m, (0, 0, 0), (0, 0, 2000))
    j.ac_tubo.trigger()
    _cliques(j, monkeypatch, [], [f])
    assert j.esb.clique_tubo(0, 0)
    assert j.esb.pfs.valores()["tubos"] == 1 and j.esb.pfs.valores()["parede"] == 3.2   # mostra o tubo clicado
    j.esb.pfs.definir("tubos", 3)
    j.esb.aplicar_solda()
    f = _barra(m, (0, 0, 0), (0, 0, 2000))
    assert m.barras[f]["secao"] == "TUBO 48.3x3.2 x3" and j.esb.ferr_solda is None
    j.ac_tubo.trigger()                                                       # 3 tubos → 5, sem redesenhar
    _cliques(j, monkeypatch, [], [f])
    j.esb.clique_tubo(0, 0)
    assert j.esb.pfs.valores()["tubos"] == 3
    j.esb.pfs.definir("tubos", 5)
    j.esb.aplicar_solda()
    assert m.barras[_barra(m, (0, 0, 0), (0, 0, 2000))]["secao"] == "TUBO 48.3x3.2 x5"
    j.ac_remover_tubo.trigger()
    _cliques(j, monkeypatch, [], [_barra(m, (0, 0, 2000), (2500, 0, 2000)), _barra(m, (0, 0, 4000), (0, 1200, 4000))])
    j.esb.clique_tubo(0, 0)
    j.esb.clique_tubo(0, 0)
    j.esb.aplicar_solda()
    assert len(t["barras"]) == 60 and len(t["removidos"]) == 2
    j.ac_incluir_tubo.trigger()
    _cliques(j, monkeypatch, [], [_no(m, (0, 0, 2000)), _no(m, (2500, 1200, 2000))])
    assert j.esb.aplicar_solda() is False                                     # sem os dois nós: não faz nada
    j.esb.clique_tubo(0, 0)
    j.esb.clique_tubo(0, 0)
    j.esb.pfs.definir("papel", "planta")
    j.esb.aplicar_solda()
    assert len(t["barras"]) == 61 and t["extras"][0][1] == "planta"
    j.ac_andaime.trigger()                                                    # refazer: o que foi mexido fica
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("nivel", 2000.0)
    j.esb.aplicar_solda()
    assert len(t["barras"]) == 61
    assert m.barras[_barra(m, (0, 0, 0), (0, 0, 2000))]["secao"] == "TUBO 48.3x3.2 x5"
    j.desfazer()
    j.desfazer()
    assert len(S.esboco_do_modelo(j.proj.sap)["trelicas"][0]["barras"]) == 60


def test_trelica_com_5_tubos_pela_interface(j, monkeypatch):
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (6000, 0, 0))
    j.ac_trelica.trigger()
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("tubos", 5)
    j.esb.pfs.definir("b0", 800.0)
    j.esb.pfs.definir("h0", 800.0)
    j.esb.aplicar_solda()
    (t,) = e["trelicas"]
    assert t["tubos"] == 5 and isinstance(t["tubos"], int) and len(t["barras"]) == 30 + 35 + 60 + 10
