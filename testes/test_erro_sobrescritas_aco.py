"""Erros-28 (1): sobrescritas do dimensionamento de aço do SAP2000 (OVERWRITES - STEEL DESIGN - AISC 360-16) eram
ignoradas SEM AVISO ao abrir o .$2k — razões diferentes das do SAP2000 sem alerta. Agora a leitura guarda e avisa, o
.$2k grava de volta e a verificação aplica XLMajor/XLMinor/XLLTB, K2Major/K2Minor, KLTB e Cb (nucleo/normas/
sobrescritas). Valores do SAP2000 26 (sobrescritas pela OAPI) em erros28_sap.json."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros28 as B

SAP = json.loads((Path(__file__).parent / "erros28_sap.json").read_text(encoding="utf-8"))
COD = "AISC 360-16"
CAMPOS = {18: "XLMajor", 19: "XLMinor", 20: "XLLTB", 21: "K1Major", 22: "K1Minor", 23: "K2Major", 24: "K2Minor",
          25: "KLTB", 26: "CmMajor", 27: "CmMinor", 28: "Cb"}


def _com_sobrescritas(nome: str, ow) -> object:
    m = B.modelo(nome)
    por: dict = {}
    for f, it, v in ow:
        por.setdefault(f, {})[CAMPOS[it]] = v
    m.sobrescritas_aco = {COD: por}
    return m


def _verificar(m, pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(m, Path(pasta) / "m.$2k"), Path(pasta) / "t")
    res = pj.verificar_aisc("1a", motor="interno", combos=["C1"])
    return pj, {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("caso,nome,ow", [("360-16", "portico", B.OW_360), ("360-16_vigas", "vigas", B.OW_VIGAS),
                                          ("360-16_sem", "portico", [])])
def test_razoes_iguais_ao_sap(tmp_path, caso, nome, ow):
    _, res = _verificar(_com_sobrescritas(nome, ow), tmp_path)
    for f, s in SAP[caso].items():
        r = res[f]
        assert r["razao"] == pytest.approx(s["TotalRatio"], abs=6e-6), f     # pilar 1: E4 (test_pc_com_k2_e_xl)
        if r["detalhes"].get("Cb") is not None:
            assert r["detalhes"]["Cb"] == pytest.approx(s["Cb"], abs=2e-6), f
        Mcx = r["detalhes"].get("Mcx")
        assert Mcx == pytest.approx(s["McMajor"], rel=1e-6), f


def test_pc_com_k2_e_xl(tmp_path):
    """Pilar 1: XLMajor 0,7 × K2Major 1,4 e XLMinor 0,6 × K2Minor 1,2 → Pc 543,56 kN (sem: 456,84 kN). Com os
    comprimentos de flexão curtos governa a torção (E4, Lz = L): o programa dá 543,36 kN (−0,04 %) — o Fe da torção
    do SAP2000 sai como Lz = 0,9983·L (diferença de propriedade de torção do perfil, não da sobrescrita)."""
    _, res = _verificar(_com_sobrescritas("portico", B.OW_360), tmp_path)
    d = res["1"]["detalhes"]
    assert d["compressao"]["modo"] == "E4 (torção)"
    assert abs(d["Pc"]) == pytest.approx(SAP["360-16"]["1"]["PcComp"], rel=5e-4)


def test_aviso_e_regravacao(tmp_path):
    """Leitura avisa (aplicadas + não aplicadas) e o .$2k grava a tabela de volta com os mesmos valores."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.sap.leitura import ler_sap
    m = _com_sobrescritas("portico", B.OW_360)
    m.sobrescritas_aco[COD][2] = {"Fy": 300.0, "DCLimit": 0.9}
    p = escrever_s2k(m, tmp_path / "m.$2k")
    T = ler_tabelas(p)
    linhas = T["OVERWRITES - STEEL DESIGN - " + COD]
    assert {int(r["Frame"]) for r in linhas} == {1, 2, 3, 5, 6}
    m2 = ler_sap(p)
    assert m2.sobrescritas_aco[COD][1] == {"XLMajor": 0.7, "XLMinor": 0.6, "K2Major": 1.4, "K2Minor": 1.2}
    av = " | ".join(m2.avisos)
    assert "não aplicadas pelo programa" in av and "DCLimit (1)" in av and "Fy (1)" in av
    assert "aplicadas na verificação" in av


def test_tabela_do_sap_lida():
    """A linha como o SAP2000 26 a grava (todos os campos, zeros = padrão) dá só os campos preenchidos."""
    from nucleo.normas.sobrescritas import ler
    from nucleo.sap.modelo_sap import _Rotulos

    class M:
        pass
    m, av = M(), []
    ler(m, {"OVERWRITES - STEEL DESIGN - " + COD: SAP["tabela_360_16"]}, _Rotulos([1.0]), av.append)
    assert m.sobrescritas_aco == {COD: {1: {"XLMajor": 0.7, "XLMinor": 0.6, "K2Major": 1.4, "K2Minor": 1.2}}}
    assert av and "não aplicadas" not in av[0]


def test_sem_tabela_sem_aviso(tmp_path):
    """Modelo sem sobrescritas (o galpão do usuário não tem a tabela): nada muda, nenhum aviso novo."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    m2 = ler_sap(escrever_s2k(B.modelo(), tmp_path / "m.$2k"))
    assert m2.sobrescritas_aco == {}
    assert not any("sobrescritas" in a for a in m2.avisos)
