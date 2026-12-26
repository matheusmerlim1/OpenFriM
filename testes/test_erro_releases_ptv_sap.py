"""Erros-21: liberação de P, V2, V3 ou T na ponta da barra × SAP2000 26.

O SAP2000 libera qualquer um dos 6 esforços de cada ponta; o programa só sabia M2/M3 — com TI/TJ (comum em viga
rotulada nas duas pontas, a torção solta numa delas) ou V2, a análise parava com "liberação {'TJ'} não suportada pelo
MASTAN2". Agora a ponta leva os GDL soltos (Ligacao.soltos: 0 = P, 1 = V2, 2 = V3, 3 = T) e a condensação estática
do solver interno (barra a barra e em lote, flambagem, carga linear, temperatura, mola na ponta) os trata como os
giros. OpenSees/PyNite/Code_Aster não os representam: rodam no solver interno, com aviso.
Modelo: testes/bateria_sap_erros21.releases_parciais (TJ, TI, V2J, M3I só, M2J só, M2I só, mola M3J)."""
import json
import tempfile
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros21_sap.json").read_text(encoding="utf-8"))


def _of(m):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        return resultados_of(escrever_s2k(m, Path(t) / "m.$2k", limpo=True), t, so=["C1"])


def test_releases_parciais_iguais_ao_sap():
    from testes.bateria_sap_erros21 import releases_parciais
    d = diferencas(_of(releases_parciais()), SAP["releases_parciais"])
    assert d and max(v for v, _ in d.values()) < 1e-3, d          # antes: NotImplementedError ('TJ')


def test_flambagem_com_releases_parciais_igual_ao_sap():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros21 import releases_parciais
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(releases_parciais(), Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        lam = [float(x) for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    assert lam == pytest.approx(SAP["releases_parciais"]["lambda"], rel=1e-3)     # 24,79 / 88,4 / 108,9


def test_ligacao_com_gdl_soltos():
    from nucleo.sap.geometria import _ligacao
    lg = _ligacao(("PJ", "TJ", "M3J"))
    assert lg.soltos == (0, 3) and lg.kz == 0 and lg.ky == float("inf")
    assert lg.zerados() == [5, 0, 3]
    assert _ligacao(("V2I", "V3I")).soltos == (1, 2)
    lg = _ligacao(("TI",), {"TI": 1e6})                            # mola em T (erros-22: era NotImplementedError)
    assert lg.soltos == () and lg.molas_ptv == ((3, 1e6),)


def test_outro_motor_roda_no_interno_com_aviso():
    from nucleo.modelo import Barra, Ligacao, Modelo
    from nucleo.opensees_cisalhamento import motor_para
    mod = Modelo(barras=[Barra(1, 1, 2, 1, 1, lig_j=Ligacao(soltos=(3,)))])
    motor, av = motor_para(mod, "opensees")
    assert motor == "interno" and "P, V2, V3, T" in av[0]
    mod.barras[0].lig_j = Ligacao()
    assert motor_para(mod, "opensees") == ("opensees", [])
