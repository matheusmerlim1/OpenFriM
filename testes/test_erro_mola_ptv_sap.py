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


@pytest.mark.xfail(reason="divergência em aberto (erros-22): mola de cortante V3 macia — SAP2000 λ1 = 44,36, "
                          "programa 91,9 (90,9 com a condensação exata em λ); 1ª ordem igual. Erros-23: o SAP2000 "
                          "não é monótono em k (k = 0: 21,0; 10: 1,69; 1e3: 44,4; 1e5: 92,2 — erros23_sap.json "
                          "mola_v3_varredura) e bate com K_G SEM condensação (corda entre os nós, a mola ignorada): "
                          "1,41 / 40,4 / 92,17 sem malha; aguarda decisão", strict=False)
def test_flambagem_com_mola_v3_igual_ao_sap():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros22 import molas_ptv
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(molas_ptv([2]), Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        lam = float(pj.rodar("C1", "flamb", "interno").modos[0][0])
    assert lam == pytest.approx(SAP["molas_ptv_lambda_por_caso"]["2"][0], rel=1e-3)
