"""Regressão (24/dez): flambagem do solver interno com mecanismo SEM carga — pilar com a torção livre nas duas pontas
(caso "mistos" de testes/bateria_sap_box). A 1ª ordem já travava o mecanismo (nucleo/mecanismos), mas a flambagem
montava K e KG com o GDL do mecanismo livre (K e KG nulas nele) e o eigh denso parava em "leading minor … not
positive definite" (o eigsh esparso, em "Singular matrix"). Agora os GDL travados na 1ª ordem saem dos livres da
flambagem: o λ é o do modelo com esse GDL preso num apoio."""
import numpy as np
import pytest

from nucleo import solver as S
from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from testes import bateria_sap_box as B
from testes.bateria_sap_modelos import ROTULA, _base, _combo
from testes.bateria_sap_modelos_r25 import tubo_ret

TOPO_LIVRE = (True, True, False, True, False, False)        # torção (RZ) livre no topo e na base (rótula)
TOPO_PRESO = (True, True, False, True, False, True)


def _lams(tmp_path, m, nome):
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / f"{nome}.$2k"), tmp_path / nome)
    rod = pj.rodar("C1", "flamb", "interno")
    return [lam for lam, _ in rod.passos[-1].modos], rod.avisos


def _preso():
    m = B.mistos()
    topo = next(j for j, r in m.restricoes.items() if r == TOPO_LIVRE)
    m.restricoes[topo] = TOPO_PRESO
    return m


@pytest.mark.parametrize("esparsa", [False, True])
def test_flambagem_com_torcao_livre_igual_ao_modelo_preso(tmp_path, monkeypatch, esparsa):
    if esparsa:
        monkeypatch.setattr(S, "GDL_ESPARSO", 0)            # eigsh com a LU simétrica (modelos grandes)
    lam, avisos = _lams(tmp_path, B.mistos(), "livre")
    assert any(a.startswith("Mecanismo sem carga") and "RZ" in a for a in avisos)
    ref, avisos_ref = _lams(tmp_path, _preso(), "preso")
    assert not any(a.startswith("Mecanismo") for a in avisos_ref)
    assert len(lam) and np.all(np.isfinite(lam)) and lam[0] > 0
    assert lam[0] == pytest.approx(ref[0], rel=1e-6)


def _pilar_plano(topo):
    """Pilar birrotulado de 3 m (plano XZ) com 50 kN no topo: a 1ª ordem trava a torção pelo plano; a flambagem usa
    todos os GDL e a torção livre nas duas pontas é mecanismo só nela."""
    m = _base(0.0)
    m.secoes["T"] = tubo_ret("T", 150.0, 100.0, 5.0)
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 0, 0, 3000.0)
    NB.adicionar_barra(m, a, b, "T")
    m.restricoes[a], m.restricoes[b] = ROTULA, topo
    p = Padrao("P", 0.0)
    p.nos.append((b, np.array([0, 0, -50000.0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def test_mecanismo_so_na_flambagem_modelo_plano(tmp_path):
    lam, avisos = _lams(tmp_path, _pilar_plano((True, True, False, False, False, False)), "plano")
    ref, _ = _lams(tmp_path, _pilar_plano((True, True, False, False, False, True)), "plano_preso")
    assert any(a.startswith("Mecanismo sem carga") for a in avisos)
    assert lam[0] == pytest.approx(ref[0], rel=1e-9)
    assert lam[0] == pytest.approx(np.pi ** 2 * 200000.0 * tubo_ret("T", 150.0, 100.0, 5.0)["I22"] / 3000.0 ** 2
                                   / 50000.0, rel=2e-2)


def test_offset_curto_nao_e_mecanismo(tmp_path):
    """Joint offset de 1,2 mm (trecho rígido 30× a maior barra): pivô legítimo de ~8e-12 × a diagonal. Com a
    tolerância antiga (1e-11) virava mecanismo falso, com aviso na 1ª ordem, e a flambagem perdia o 1º modo."""
    from testes.test_flambagem_trecho_rigido_sap import CURTO, coluna
    pj = Projeto.abrir(escrever_s2k(coluna(CURTO), tmp_path / "c.$2k"), tmp_path / "c")
    rod = pj.rodar("C1", "1a", "interno")
    assert not any(a.startswith("Mecanismo") for a in rod.avisos)
    assert not getattr(rod.passos[-1], "travados", None)


def test_modelo_sem_mecanismo_igual(tmp_path):
    """Sem mecanismo nada muda: matrizes com travados vazio = sem travados (os mesmos livres)."""
    from nucleo.flambagem_esparsa import matrizes
    pj = Projeto.abrir(escrever_s2k(_preso(), tmp_path / "p.$2k"), tmp_path / "p")
    mod = pj.malha("C1")[0]
    N = -np.ones(len(mod.barras))
    _, _, l1 = matrizes(mod, N)
    _, _, l2 = matrizes(mod, N, travados=[])
    assert np.array_equal(l1, l2)


def test_parte_sem_compressao_no_caminho_esparso():
    """Parte do modelo acima de GDL_ESPARSO sem esforço normal (KG nula nela): o eigsh parava em "ARPACK error -9:
    Starting vector is zero"; agora a parte não tem λ (como no caminho denso)."""
    import scipy.sparse as sp
    from nucleo.flambagem_esparsa import autovalores
    n = 30
    K = sp.diags([2.0 * np.ones(n), -np.ones(n - 1), -np.ones(n - 1)], [0, 1, -1]).tocsr()
    lam, modos = autovalores(K, sp.csr_matrix((n, n)), np.ones(n, bool), 5, gdl_esparso=10, _local=True)
    assert lam.size == 0 and modos.shape == (n, 0)


def test_aviso_com_muitos_gdl_sem_portugues_no_meio():
    """Mais de 8 GDL: a lista terminava em " e mais N" (português dentro do {} do modelo traduzido)."""
    from nucleo import mecanismos as MC
    txt = MC.aviso(list(range(0, 6 * 12, 6)), lambda n: f"N{n}")[0]
    assert "e mais" not in txt and "… (+4)" in txt
