"""Verificar abraçadeiras (pedido de 17/dez): geometria do ponto de menor distância entre dois tubos, remover e
adicionar abraçadeira (barra curta ou o mesmo nó), análise com as editadas e salvar/abrir (nucleo.abracadeiras_editar)."""
import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import abracadeiras_editar as AE
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.test_ligar_tubos import _portico


# ---- geometria ----------------------------------------------------------------------------------------------------
def test_intersecao_de_eixos_que_se_cruzam():
    p1, p2, s, t, d = AE.menor_distancia((0, 0, 0), (0, 0, 3000), (-500, 0, 1000), (500, 0, 1000))
    assert d == pytest.approx(0) and np.allclose(p1, (0, 0, 1000)) and np.allclose(p2, p1)
    assert s == pytest.approx(1 / 3) and t == pytest.approx(0.5)


def test_perpendicular_comum_entre_reversas():
    p1, p2, _, _, d = AE.menor_distancia((0, 0, 0), (0, 0, 3000), (-500, 48.3, 2000), (500, 48.3, 2000))
    assert d == pytest.approx(48.3) and np.allclose(p1, (0, 0, 2000)) and np.allclose(p2, (0, 48.3, 2000))


def test_limitado_aos_trechos():
    """A perpendicular comum cai fora do trecho 2: vale a ponta mais perto, não a reta infinita."""
    p1, p2, _, t, d = AE.menor_distancia((0, 0, 0), (0, 0, 3000), (100, 0, 1000), (900, 0, 1000))
    assert t == pytest.approx(0) and np.allclose(p2, (100, 0, 1000)) and np.allclose(p1, (0, 0, 1000))
    assert d == pytest.approx(100)
    p1, p2, s, _, _ = AE.menor_distancia((0, 0, 0), (0, 0, 3000), (-500, 50, 4000), (500, 50, 4000))
    assert s == pytest.approx(1) and np.allclose(p1, (0, 0, 3000)) and np.allclose(p2, (0, 50, 4000))


def test_paralelos_meio_do_trecho_comum():
    p1, p2, _, _, d = AE.menor_distancia((0, 0, 0), (2000, 0, 0), (1000, 60, 0), (3000, 60, 0))
    assert d == pytest.approx(60) and np.allclose(p1, (1500, 0, 0)) and np.allclose(p2, (1500, 60, 0))


def test_trecho_nulo():
    with pytest.raises(ValueError):
        AE.menor_distancia((0, 0, 0), (0, 0, 0), (1, 0, 0), (2, 0, 0))


# ---- remover / adicionar ------------------------------------------------------------------------------------------
def _ligado(tmp_path, desloc=48.3):
    m, p = _portico(tmp_path, desloc)
    LT.ligar(m)
    return m, p


def test_lista_todas_editaveis(tmp_path):
    m, _ = _ligado(tmp_path)
    lst = AE.lista(m)
    assert len(lst) == 2 and all(x["editavel"] and x["ligacao"] is not None for x in lst)
    assert all(x["ponto"][1] == pytest.approx(48.3 / 2) and x["ponto"][2] == pytest.approx(2000) for x in lst)


def test_remover_e_adicionar_barra_curta(tmp_path):
    m, p = _ligado(tmp_path)
    ab = next(x for x in AE.lista(m) if x["ponto"][0] < 1000)            # a do montante x = 0
    AE.remover(m, ab)
    assert ab["ligacao"] not in m.barras and len(AE.lista(m)) == 1
    mont = next(f for f, b in m.barras.items() if np.allclose(m.juntas[b["i"]], (0, 0, 0)))
    trav = next(f for f, b in m.barras.items() if not LT.eh_ligacao(m, f) and m.juntas[b["i"]][1] > 1
                and m.juntas[b["i"]][0] < 0)
    r = AE.adicionar(m, mont, trav)
    assert r["d"] == pytest.approx(48.3) and not r["aviso"] and LT.eh_ligacao(m, r["ligacao"])
    b = m.barras[r["ligacao"]]
    assert np.allclose(m.juntas[b["i"]], (0, 0, 2000)) and np.allclose(m.juntas[b["j"]], (0, 48.3, 2000))  # i no montante
    assert len(AE.lista(m)) == 2 and {x["tipo"] for x in AB.abracadeiras(m)} == {"RA"}
    with pytest.raises(ValueError, match="já têm"):
        AE.adicionar(m, mont, trav)
    res = AB.verificar(p, ["L"])                     # a análise usa a abraçadeira nova (metade da carga em cada)
    assert len(res["abracadeiras"]) == 2
    assert all(x["Ed"]["Fs1"] == pytest.approx(1.5 * 4000 / 2e3, rel=1e-3) for x in res["abracadeiras"])


def test_cruzamento_no_mesmo_no_remover_e_adicionar(tmp_path):
    m, _ = _ligado(tmp_path, desloc=0.0)
    lst = AE.lista(m)
    assert len(lst) == 2 and all(x["ligacao"] is None for x in lst)
    ab = next(x for x in lst if x["ponto"][0] < 1000)
    AE.remover(m, ab)
    assert len(AE.lista(m)) == 1
    junto = [n for n, c in m.juntas.items() if np.allclose(c, (0, 0, 2000))]
    assert len(junto) == 2                            # cada tubo com o seu nó, no mesmo lugar
    mont = next(f for f, b in m.barras.items() if np.allclose(m.juntas[b["i"]], (0, 0, 0)))
    trav = next(f for f, b in m.barras.items() if m.juntas[b["i"]][0] < 0)
    r = AE.adicionar(m, mont, trav)
    assert "no" in r and len(AE.lista(m)) == 2
    assert len([n for n, c in m.juntas.items() if np.allclose(c, (0, 0, 2000))]) == 1
    with pytest.raises(ValueError, match="já estão ligados"):
        AE.adicionar(m, mont, trav)


def test_adicionar_parte_os_tubos_no_cruzamento(tmp_path):
    """Dois tubos sem nada entre eles: os dois são partidos no ponto e ficam no mesmo nó."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    f1 = M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000), "T48")
    f2 = M.adicionar_barra(m, M.adicionar_no(m, -1000, 0, 1200), M.adicionar_no(m, 1000, 0, 1200), "T48")
    r = AE.adicionar(m, f1, f2)
    assert np.allclose(m.juntas[r["no"]], (0, 0, 1200)) and len(m.barras) == 4
    assert len(AE.lista(m)) == 1


def test_erros_e_aviso_de_tubo_longe(tmp_path):
    m, _ = _ligado(tmp_path)
    f = next(iter(m.barras))
    with pytest.raises(ValueError, match="mesmo tubo"):
        AE.adicionar(m, f, f)
    lig = next(f for f in m.barras if LT.eh_ligacao(m, f))
    with pytest.raises(ValueError, match="tubos do andaime"):
        AE.adicionar(m, f, lig)
    longe = M.adicionar_barra(m, M.adicionar_no(m, 500, 800, 0), M.adicionar_no(m, 500, 800, 3000), "T48")
    trav = next(g for g, b in m.barras.items() if not LT.eh_ligacao(m, g) and m.juntas[b["i"]][1] > 1)
    r = AE.adicionar(m, longe, trav)
    assert "longa" in r["aviso"]


def test_salvar_e_abrir_preserva_as_edicoes(tmp_path):
    m, p = _ligado(tmp_path)
    AE.remover(m, AE.lista(m)[0])
    p.salvar(tmp_path / "e.$2k")
    q = Projeto.abrir(tmp_path / "e.$2k")
    lst = AE.lista(q.sap)
    assert len(lst) == 1 and lst[0]["ligacao"] is not None
