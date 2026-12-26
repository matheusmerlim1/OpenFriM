"""Mola rotacional na ponta da barra (ligação semirrígida, Partial Fixity do SAP2000) — regressão de 18/dez: no
OpenSees a ponta com k finito virava ligação RÍGIDA (o -release só via k = 0)."""
import numpy as np
import pytest

from nucleo import opensees as O
from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao
from nucleo.sap.geometria import _ligacao

E, I, L, W = 200000.0, 16999044.0, 4000.0, 2.0          # N/mm², mm⁴, mm, N/mm


def _viga(lig_i: Ligacao) -> Modelo:
    """Viga de um vão: nó 1 engastado (a ligação da barra decide), nó 2 apoiado; carga uniforme em y'."""
    mod = Modelo(titulo="viga com mola", unidades="N, mm")
    mod.nos = [No(1, 0, 0, 0, restricao=(True,) * 6), No(2, L, 0, 0, restricao=(True, True, True, True, False, False))]
    mod.secoes = [Secao(1, "W", 3759.0, I, 5554760.0, 91767.0, 0.0, 250000.0, 120000.0)]
    mod.materiais = [Material(1, "A36", E, 0.3, 250.0)]
    mod.barras = [Barra(1, 1, 2, 1, 1, lig_i=lig_i, carga_unif=(0.0, -W, 0.0))]
    return mod


def _momento_analitico(k: float) -> float:
    """Momento na ponta com mola: θ0 (bi-apoiada) = M·L/3EI + M/k."""
    th0 = W * L ** 3 / (24 * E * I)
    return th0 / (L / (3 * E * I) + (1.0 / k if k else np.inf))


@pytest.mark.skipif(not O.OPENSEES.exists(), reason="OpenSees.exe não instalado")
@pytest.mark.parametrize("analise", ["1a", "2a"])
def test_mola_finita_entre_rigida_e_rotulada(tmp_path, analise):
    k = 3 * E * I / L                                     # mola = rigidez da própria viga → metade do engaste
    res = {}
    for nome, lig in (("rigida", Ligacao()), ("mola", Ligacao(kz=k)), ("rotula", Ligacao(kz=0.0))):
        r = O.rodar(_viga(lig), analise, tmp_path / nome)[-1]
        res[nome] = (abs(r.reacoes[0, 5]), abs(r.desloc[1, 5]))
    M_rig, M_mola, M_rot = (res[n][0] for n in ("rigida", "mola", "rotula"))
    assert M_rig == pytest.approx(W * L ** 2 / 8, rel=1e-4)
    assert M_rot == pytest.approx(0.0, abs=1e-6 * M_rig)
    assert M_rot < M_mola < M_rig                         # antes: M_mola = M_rig (mola virava rígida)
    assert M_mola == pytest.approx(_momento_analitico(k), rel=1e-4)
    th_b = W * L ** 3 / (24 * E * I) - M_mola * L / (6 * E * I)   # giro no apoio da outra ponta
    assert res["mola"][1] == pytest.approx(th_b, rel=1e-4)


def test_script_tem_zerolength_com_a_rigidez():
    txt = O.tcl(_viga(Ligacao(kz=1.5e9)), "1a", "x.out")
    assert "element zeroLength" in txt and "uniaxialMaterial Elastic" in txt and "1500000000.0" in txt
    assert "-releasez" not in txt                         # mola não é rótula


def test_ligacao_com_mola_do_sap():
    assert _ligacao(("M3I",), {"M3I": 5e8}).kz == 5e8
    assert _ligacao(("M3I", "M2I"), {"M3I": 5e8}).ky == 0.0       # liberada sem mola = rótula
    assert _ligacao(("M3J",), {"M3I": 5e8}).kz == 0.0             # mola da outra ponta não vale aqui
    assert np.isinf(_ligacao((), {"M3I": 5e8}).kz)                # mola sem liberação: o SAP2000 ignora


def test_motores_sem_mola_avisam_em_vez_de_rigida():
    """Code_Aster não tem a mola: erro claro, nunca a ligação rígida calculada em silêncio."""
    from nucleo import motor_code_aster as CA
    with pytest.raises(ValueError, match="semirrígidas"):
        CA.comandos(_viga(Ligacao(kz=1e9)), "1a")


@pytest.mark.parametrize("ordem", ["1a", "2a"])
def test_solver_interno_tem_a_mola(ordem):
    """erros-16: o solver interno condensa a mola (nucleo/solver_molas_ponta) — antes recusava (NotImplementedError)."""
    from nucleo.solver import resolver_1a_ordem, resolver_2a_ordem
    k = 3 * E * I / L
    r = (resolver_1a_ordem if ordem == "1a" else resolver_2a_ordem)(_viga(Ligacao(kz=k)))
    assert abs(r.reacoes[0, 5]) == pytest.approx(_momento_analitico(k), rel=1e-6)
    assert abs(r.esforcos[0, 5]) == pytest.approx(_momento_analitico(k), rel=1e-6)   # o momento que passa na mola
    th_b = W * L ** 3 / (24 * E * I) - _momento_analitico(k) * L / (6 * E * I)
    assert abs(r.desloc[1, 5]) == pytest.approx(th_b, rel=1e-6)
