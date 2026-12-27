"""Erros-22: mola de rigidez parcial (Partial Fixity) em P, V2, V3 ou T na ponta da barra × SAP2000 26.

O SAP2000 aceita mola em qualquer liberação; o programa só tinha em M2/M3 (erros-16) e parava com "mola de rigidez
parcial em PJ não suportada (só em M2/M3)". Agora Ligacao.molas_ptv entra na mesma condensação do solver interno
(nucleo/solver_molas_ponta: o GDL interno da ponta ligado ao do nó pela mola) — 1ª e 2ª ordem, flambagem, carga
linear e temperatura (dados_barra). OpenSees/PyNite/Code_Aster rodam no interno com aviso, como a liberação P/V/T.
Modelo: testes/bateria_sap_erros22.molas_ptv (PJ, V2J, V3I, TI e V2J + M3J); valores em erros22_sap.json."""
import json
import tempfile
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros22_sap.json").read_text(encoding="utf-8"))


def _s2k(t):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros22 import molas_ptv
    return escrever_s2k(molas_ptv(), Path(t) / "m.$2k", limpo=True)


def test_molas_ptv_iguais_ao_sap():
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        of = resultados_of(_s2k(t), t, so=["C1"])                  # antes: NotImplementedError (PJ)
    sap = {k: v for k, v in SAP["molas_ptv"].items() if k != "lambda"}     # λ: test_flambagem_* abaixo
    d = diferencas(of, sap)
    assert d and max(v for v, _ in d.values()) < 1e-3, d


def test_molas_ptv_segunda_ordem_e_outro_motor():
    from nucleo.projeto import Projeto
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(_s2k(t), Path(t) / "p")
        r1, r2 = pj.rodar("C1", "1a", "interno"), pj.rodar("C1", "2a", "interno")
        assert r2.final.desloc.shape == r1.final.desloc.shape
        ro = pj.rodar("C1", "1a", "opensees")
        assert any("P, V2, V3, T" in a for a in ro.avisos), ro.avisos     # rodado no interno
        assert ro.final.desloc == pytest.approx(r1.final.desloc, abs=1e-9)


def test_ligacao_com_mola_ptv():
    from nucleo.modelo import Barra
    from nucleo.sap.geometria import _ligacao
    from nucleo.solver_molas_ponta import molas
    lg = _ligacao(("PJ", "V2J", "M3J"), {"PJ": 5e4, "M3J": 1e9})
    assert lg.soltos == (1,) and lg.molas_ptv == ((0, 5e4),) and lg.kz == 1e9
    b = Barra(1, 1, 2, 1, 1, lig_j=lg)
    assert sorted(molas(b)) == [(6, 5e4), (11, 1e9)]


@pytest.mark.parametrize("caso", ["1", "3"])
def test_flambagem_com_mola_v2_e_t_igual_ao_sap(caso):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros22 import molas_ptv
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(molas_ptv([int(caso)]), Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        lam = float(pj.rodar("C1", "flamb", "interno").modos[0][0])
    assert lam == pytest.approx(SAP["molas_ptv_lambda_por_caso"][caso][0], rel=1e-4)      # 92,709


def _lam(k=None, g="V3I", rigida=False):
    """λ1 do caso 2 de molas_ptv com a mola g = k na ponta I (k None: só a liberação; rigida: sem liberação)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros22 import molas_ptv
    m = molas_ptv([2])
    f = max(m.barras)
    m.barras[f]["rel_i"] = () if rigida else (g,)
    m.barras[f].pop("mola", None)
    if k is not None and not rigida:
        m.barras[f]["mola"] = {g: k}
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(m, Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        return float(pj.rodar("C1", "flamb", "interno").modos[0][0])


def test_flambagem_com_mola_v3_coerente():
    """Mola de cortante V3: o λ1 cresce com k e tende ao da barra rígida (decisão do usuário de 27/dez: manter o
    cálculo físico do programa, NÃO copiar o SAP2000 — lá o λ não acompanha a rigidez da mola: k = 0 → 21,0;
    10 → 1,69; 1e3 → 44,4; 1e5 → 92,2, erros23_sap.json mola_v3_varredura; bate com a K_G sem condensação da mola,
    a corda entre os nós). Erros-24: a K_G condensada com a relação elástica (q = T·u) é uma restrição de
    Rayleigh–Ritz que só sobe o λ — com k = 1e4 saía 93,71 e com 1e5 93,02, ACIMA do rígido (92,709); agora os GDL
    internos da mola entram no problema de autovalores (nucleo/flambagem_molas) e o λ fica entre a liberação e o
    rígido. A 1ª ordem com a mola continua igual ao SAP2000 (test_molas_ptv_iguais_ao_sap)."""
    lib, rig = _lam(), _lam(rigida=True)
    lams = [_lam(k) for k in (1.0, 10.0, 1e3, 1e4, 1e5, 1e8)]
    assert rig == pytest.approx(SAP["molas_ptv_lambda_por_caso"]["1"][0], rel=1e-4)        # 92,709 = SAP2000
    assert lib < lams[0] and all(a < b for a, b in zip(lams, lams[1:])) and lams[-1] <= rig * (1 + 1e-9)
    assert lams[-1] == pytest.approx(rig, rel=1e-5)
    assert lams[2] == pytest.approx(90.898, rel=1e-4)            # k = 1e3 (era 91,888; SAP2000 44,36 — divergente)


def test_flambagem_com_mola_m2_coerente_e_sap_divergente():
    """Mola de giro M2 (Partial Fixity): mesmo caso da V3 no SAP2000 26 (λ = 41,73 com k = 1e7 N·mm/rad e 62,94 com
    1e8, erros24_sap.json; o programa com a K_G sem condensação daria 42,40 / 63,32): o programa fica com o cálculo
    físico (51,84 / 68,33; crescente com k, abaixo do rígido). Os GDL internos quase não mudam o λ da mola de
    giro (51,8398 → 51,8395)."""
    sap = json.loads(Path(__file__).with_name("erros24_sap.json").read_text(encoding="utf-8"))["mola_m2_lambda"]
    l7, l8, rig = _lam(1e7, "M2I"), _lam(1e8, "M2I"), _lam(rigida=True)
    assert l7 == pytest.approx(51.8395, rel=1e-4) and l8 == pytest.approx(68.3341, rel=1e-4)
    assert _lam(None, "M2I") < l7 < l8 < rig
    assert sap["1e7"][0] == pytest.approx(41.734412) and sap["1e8"][0] == pytest.approx(62.943325)


def test_gdl_internos_condensados_devolvem_a_k():
    """K estendida (flambagem_molas) condensada nos GDL internos = a K da 1ª ordem; sem mola, nada muda."""
    import numpy as np
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.flambagem_esparsa import matrizes, normais
    from nucleo.projeto import Projeto
    from nucleo.solver import resolver_1a_ordem
    from testes.bateria_sap_erros22 import molas_ptv
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(molas_ptv([2]), Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        mod = pj.malha_geo("C1")
    N = normais(resolver_1a_ordem(mod, lote=False).esforcos)
    K, KG, livre = matrizes(mod, N, False)
    K2, KG2, livre2, dono = matrizes(mod, N, False, internos=True)
    n = K.shape[0]
    assert K2.shape[0] > n and len(dono) == K2.shape[0] - n and livre2[n:].all()
    Kc = K2[:n, :n] - K2[:n, n:] @ np.linalg.solve(K2[n:, n:], K2[n:, :n])
    assert np.allclose(Kc, K, atol=1e-6 * np.abs(K).max())
    for b in mod.barras:
        b.lig_i.molas_ptv = b.lig_j.molas_ptv = ()
    from nucleo.flambagem_molas import estender
    assert estender(mod, K, KG, livre, [], N)[0] is K


def test_partes_com_gdl_internos():
    """Cinco partes independentes (molas_ptv), cada uma com mola: λ de cada parte com os GDL internos dela; o λ do
    modelo é o menor deles e os modos voltam só com os GDL dos nós."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.flambagem_partes import flambagem_e_1a
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros22 import molas_ptv
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(molas_ptv(), Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        mod = pj.malha_geo("C1")
    lam, vec, partes, _r1 = flambagem_e_1a(mod, 5, lote=False)
    assert vec.shape[0] == 6 * len(mod.nos)
    assert len(partes["lambdas"]) == 5 and min(partes["lambdas"]) == pytest.approx(lam[0], rel=1e-9)
    assert partes["lambdas"][2] == pytest.approx(_lam(1e3), rel=1e-6)
