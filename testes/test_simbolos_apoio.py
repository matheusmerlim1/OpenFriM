"""Símbolos de apoio ("pezinho") embaixo do nó."""
import pytest

pv = pytest.importorskip("pyvista")

from interface import simbolos_apoio as SA  # noqa: E402
from nucleo.modelador import APOIOS  # noqa: E402


@pytest.mark.parametrize("nome", ["Engaste", "Rótula (fixo)", "Rolete Z", "Garfo (U1 U2 U3 R1)"])
def test_cada_tipo_tem_simbolo_embaixo_do_no(nome):
    assert SA.tipo_apoio(APOIOS[nome]) == nome
    sup, lin = SA.simbolo(APOIOS[nome], (100, 200, 300), 50)
    b = sup.bounds
    assert b[5] <= 300 + 0.5 * 50                  # não sobe muito acima do nó (só as orelhas do garfo)
    assert b[4] < 300 - 0.5 * 50                   # o "pé" fica embaixo
    assert b[0] < 100 < b[1] and b[2] < 200 < b[3]
    if nome in ("Engaste", "Rótula (fixo)", "Garfo (U1 U2 U3 R1)"):
        assert lin is not None and lin.n_lines > 10            # base hachurada


def test_rolete_tem_roletes_e_rotula_nao():
    rol, _ = SA.simbolo(APOIOS["Rolete Z"], (0, 0, 0), 10)
    rot, _ = SA.simbolo(APOIOS["Rótula (fixo)"], (0, 0, 0), 10)
    assert rol.n_points > rot.n_points + 50                   # cilindros


def test_livre_nao_desenha_e_personalizado_tem_setas():
    assert SA.simbolo(APOIOS["Livre"], (0, 0, 0), 10) == (None, None)
    r = (True, True, False, False, False, True)
    assert SA.tipo_apoio(r) == "Personalizado"
    sup, lin = SA.simbolo(r, (0, 0, 0), 10)
    assert sup is not None and lin is None
    so_x, _ = SA.simbolo((True, False, False, False, False, False), (0, 0, 0), 10)
    assert sup.n_points > so_x.n_points


def test_desenhar_junta_em_dois_atores():
    pl = pv.Plotter(off_screen=True)
    n = SA.desenhar(pl, [(APOIOS["Engaste"], (0, 0, 0)), (APOIOS["Rolete Z"], (1000, 0, 0)),
                         (APOIOS["Livre"], (2000, 0, 0))], 100, nome="apoios")
    assert n == 2 and {"apoios", "apoios_hachura"} <= set(pl.renderer.actors)
    pl.close()


# ---- estilo SAP2000 (09/dez: "fica mais simples pode deixar assim") ------------------------------------------------
@pytest.mark.parametrize("nome", ["Engaste", "Rótula (fixo)", "Rolete Z", "Garfo (U1 U2 U3 R1)"])
def test_estilo_sap_so_linhas_embaixo_do_no(nome):
    lin = SA.simbolo_linhas(APOIOS[nome], (100, 200, 300), 50)
    assert lin.n_lines > 0 and lin.n_cells == lin.n_lines          # só linhas, nenhuma superfície
    b = lin.bounds
    assert b[4] < 300 - 0.5 * 50 and b[0] < 100 < b[1]
    assert b[5] <= 300 + (0.5 * 50 if nome.startswith("Garfo") else 1e-6)


def test_estilo_sap_rotula_e_piramide_com_ponta_no_no():
    lin = SA.simbolo_linhas(APOIOS["Rótula (fixo)"], (0, 0, 0), 10)
    pts = lin.points
    assert any(abs(p).max() < 1e-9 for p in pts) and lin.n_lines >= 9   # ponta no nó; base + 8 arestas
    assert pts[:, 2].min() == pytest.approx(-10)


def test_estilo_sap_livre_e_personalizado():
    assert SA.simbolo_linhas(APOIOS["Livre"], (0, 0, 0), 10) is None
    so_x = SA.simbolo_linhas((True, False, False, False, False, False), (0, 0, 0), 10)
    xr = SA.simbolo_linhas((True, False, False, True, False, False), (0, 0, 0), 10)
    assert xr.n_points > so_x.n_points


def test_desenhar_sap_um_ator_verde():
    pl = pv.Plotter(off_screen=True)
    n = SA.desenhar_sap(pl, [(APOIOS["Engaste"], (0, 0, 0)), (APOIOS["Rolete Z"], (1000, 0, 0)),
                             (APOIOS["Livre"], (2000, 0, 0))], 100, nome="apoios")
    assert n == 2 and set(pl.renderer.actors) >= {"apoios"} and "apoios_hachura" not in pl.renderer.actors
    pl.close()
