"""Apoio deslizante com atrito (Coulomb, só compressão): estados preso / desliza / levanta, iteração por fora do
motor (solver interno e OpenSees), gravação no .$2k e a opção na fixação da interface."""
import os
from pathlib import Path

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.projeto import Projeto, opensees_disponivel

GARFO = (True, True, True, True, False, False)            # torção presa: a viga não gira em torno do eixo


def _viga(tmp_path, Fx=0.0, Fy=0.0, Fz_meio=-10000.0, mu=0.2, esquerda=GARFO):
    """Viga de 6 m: apoio fixo à esquerda, apoio com atrito μ à direita; carga no meio e na ponta direita (N)."""
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    a, b, c = (M.adicionar_no(m, x, 0, 0) for x in (0, 3000, 6000))
    M.adicionar_barra(m, a, b, "W")
    M.adicionar_barra(m, b, c, "W")
    M.definir_apoio(m, a, esquerda)
    M.definir_apoio(m, c, GARFO)
    M.definir_atrito(m, c, mu)
    m.padroes["DEAD"].peso_proprio = 0.0
    M.carga_nodal(m, "DEAD", b, (0, 0, Fz_meio, 0, 0, 0))
    M.carga_nodal(m, "DEAD", c, (Fx, Fy, 0, 0, 0, 0))
    m.arquivo = str(tmp_path / "viga.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m), (a, b, c)


def _reacao(p, rod, j) -> dict:
    return next(d for d in p.reacoes(rod) if str(d["Joint"]) == str(j))


@pytest.mark.parametrize("motor", ["interno", pytest.param("opensees", marks=pytest.mark.skipif(
    not opensees_disponivel(), reason="OpenSees não instalado"))])
def test_preso_enquanto_cabe_no_atrito_e_desliza_acima(tmp_path, motor):
    """N = 5 kN no apoio com atrito, μ = 0,2 → μ·N = 1 kN. H = 0,5 kN: preso (leva tudo, é mais rígido que a viga).
    H = 3 kN: desliza — o atrito segura 1 kN e o apoio fixo leva os 2 kN restantes."""
    p, (a, _, c) = _viga(tmp_path, Fx=500.0)
    r = p.rodar(p.combos[0], "1a", motor)
    assert r.atrito[c][0] == "preso"
    assert _reacao(p, r, c)["F1"] == pytest.approx(-0.5, abs=1e-3)
    p, (a, _, c) = _viga(tmp_path, Fx=3000.0)
    r = p.rodar(p.combos[0], "1a", motor)
    est, mu, N, H = r.atrito[c]
    assert est == "desliza" and N == pytest.approx(5000.0, rel=1e-6) and H == pytest.approx(1000.0, rel=1e-6)
    assert _reacao(p, r, c)["F1"] == pytest.approx(-1.0, abs=1e-3)
    assert _reacao(p, r, a)["F1"] == pytest.approx(-2.0, abs=1e-3)
    assert "deslizou" in _reacao(p, r, c)["Contato"]
    assert any("deslizou: " + str(c) in t for t in r.avisos)


def test_desliza_na_direcao_da_forca_horizontal(tmp_path):
    """Força em Y (3D): o atrito age em Y, contra o movimento (esquerda engastada: senão a viga giraria em planta)."""
    p, (a, _, c) = _viga(tmp_path, Fy=3000.0, esquerda=(True,) * 6)
    r = p.rodar(p.combos[0], "1a", "interno")
    est, mu, N, H = r.atrito[c]
    assert est == "desliza" and N == pytest.approx(3125.0, rel=0.02)          # viga engastada-apoiada: 5P/16
    rc = _reacao(p, r, c)
    assert rc["F2"] == pytest.approx(-mu * N / 1e3, abs=1e-6) and abs(rc["F1"]) < 1e-6
    assert _reacao(p, r, a)["F2"] == pytest.approx(-(3.0 - mu * N / 1e3), abs=1e-6)


def test_apoio_tracionado_levanta(tmp_path):
    """Carga para cima com a esquerda engastada: o apoio com atrito ficaria tracionado → levanta, reação nula e a viga
    vira balanço (momento no engaste = 10 kN × 3 m)."""
    p, (a, _, c) = _viga(tmp_path, Fz_meio=10000.0, esquerda=(True,) * 6)
    r = p.rodar(p.combos[0], "1a", "interno")
    assert r.atrito[c][0] == "levanta"
    assert np.allclose([_reacao(p, r, c)[k] for k in ("F1", "F2", "F3")], 0.0)
    assert _reacao(p, r, a)["F3"] == pytest.approx(-10.0, abs=1e-3)
    assert abs(_reacao(p, r, a)["M2"]) == pytest.approx(30.0, rel=1e-3)


@pytest.mark.parametrize("E", [200000.0, 199947.9788])
def test_atrito_que_nao_segura_a_estrutura_da_erro_claro(tmp_path, E):
    """E = 199 947,98 MPa (A36 do SAP2000, 23/dez): a matriz do mecanismo não sai exatamente singular e o solver
    devolvia deslocamento de 1e12 mm em vez do erro (regressão)."""
    p, (a, _, c) = _viga(tmp_path, Fx=3000.0)
    p.sap.materiais["A36"]["E"] = E
    M.definir_atrito(p.sap, a, 0.2)                    # os dois apoios com atrito: 3 kN > μ·ΣN = 2 kN
    with pytest.raises(ValueError, match="não seguram a estrutura"):
        p.rodar(p.combos[0], "1a", "interno")


def test_segunda_ordem_e_flambagem_com_atrito(tmp_path):
    p, (a, _, c) = _viga(tmp_path, Fx=-3000.0)                 # empurra a viga contra o apoio fixo: comprime
    r2 = p.rodar(p.combos[0], "2a", "interno")
    assert r2.atrito[c][0] == "desliza"
    rf = p.rodar(p.combos[0], "flamb", "interno")
    assert rf.atrito[c][0] == "desliza" and any("flambagem" in t for t in rf.avisos)


def test_atrito_gravado_no_2k_e_fora_do_arquivo_so_do_sap(tmp_path):
    from nucleo.conversor_sap import ler_sap
    p, (a, _, c) = _viga(tmp_path)
    M.escrever_s2k(p.sap, tmp_path / "v.$2k")
    m2 = ler_sap(tmp_path / "v.$2k")
    assert m2.atrito == {c: 0.2} and m2.restricoes[c][:3] == (True, True, True)
    txt = M.exportar_sap(p.sap, tmp_path / "v.s2k").read_text(encoding="utf-8")
    assert "ATRITO" not in txt
    M.definir_apoio(p.sap, c, (False,) * 6)            # tirar a fixação tira o atrito
    assert c not in p.sap.atrito
    with pytest.raises(ValueError):
        M.definir_atrito(p.sap, a, 0.0)


def test_fixacao_com_atrito_na_interface(tmp_path):
    """18/dez: o apoio deslizante com atrito está no painel de cargas (tipo Apoio): μ só liga com o atrito, as
    translações ficam presas e o nó ganha o μ; editar pela árvore volta com o atrito marcado."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("pyvistaqt")
    from PySide6.QtWidgets import QApplication
    from interface.estudo_pm.textos import nome_apoio
    QApplication.instance() or QApplication([])
    from interface.app import Janela
    assert "atrito μ = 0,25" in nome_apoio((True,) * 3 + (False,) * 3, 0.25)
    p, _ = _viga(tmp_path, Fx=500.0)
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(p)
        a = next(iter(p.sap.juntas))
        j.abrir_carga_clique("apoio")
        j.cc_definir_selecao([a])
        j.pcc.definir("apoio", "Personalizado")
        j.pcc.definir("gdl", "R1 R2 R3")
        assert not j.pcc.campos["mu"].isEnabled()
        j.pcc.definir("atrito", "sim")
        assert j.pcc.campos["mu"].isEnabled()
        j.pcc.definir("mu", 0.25)
        assert j.cc_aplicar()
        assert p.sap.atrito[a] == pytest.approx(0.25) and p.sap.restricoes[a] == (True,) * 6
        j.abrir_carga_clique(editando=("fixacao", a))
        assert j.pcc.valores()["atrito"] == "sim" and j.pcc.valores()["mu"] == pytest.approx(0.25)
        j.pcc.definir("atrito", "")                                       # tirar o atrito pela edição
        assert j.cc_aplicar() and a not in p.sap.atrito
    finally:
        j.modificado = False
        j.close()


@pytest.mark.skipif(not opensees_disponivel(), reason="OpenSees não instalado")
def test_opensees_instavel_da_erro_em_vez_de_zeros(tmp_path):
    """14/dez: viga só com rótulas (torção livre) — o OpenSees falhava e o programa mostrava reações nulas."""
    p, _ = _viga(tmp_path, Fx=500.0, esquerda=(True, True, True, False, False, False))
    p.sap.atrito.clear()
    p.sap.restricoes = {j: (True, True, True, False, False, False) for j in p.sap.restricoes}
    with pytest.raises(RuntimeError, match="instável"):
        p.rodar(p.combos[0], "1a", "opensees")
