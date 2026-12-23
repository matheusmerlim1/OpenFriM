"""Biblioteca de materiais (própria + SOLIDWORKS .sldmat) e troca de material das barras."""
import os

import pytest

from nucleo import materiais as MT
from nucleo import modelador as M

SLDMAT = """<?xml version="1.0" encoding="utf-16"?>
<mstns:materials xmlns:mstns="http://www.solidworks.com/sldmaterials" version="2008.03">
  <classification name="Steel">
    <material name="ASTM A36 Steel" matid="1" description="teste">
      <physicalproperties>
        <EX displayname="Elastic modulus" value="200000000000.0" />
        <NUXY displayname="Poisson's ratio" value="0.26" />
        <DENS displayname="Mass density" value="7850.0" />
        <SIGXT displayname="Tensile strength" value="400000000.0" />
        <SIGYLD displayname="Yield strength" value="250000000.0" />
      </physicalproperties>
    </material>
    <material name="Sem escoamento">
      <physicalproperties><EX value="1e11" /><NUXY value="0.3" /></physicalproperties>
    </material>
  </classification>
</mstns:materials>
"""


def test_nomes_no_modelo_sem_espaco():
    assert MT.nome_modelo("ASTM A572 Gr 50 (teste)") == "A572Gr50teste"
    assert all(" " not in x.nome_modelo for x in MT.PROPRIOS)
    assert len({x.nome_modelo for x in MT.PROPRIOS}) == len(MT.PROPRIOS)                     # sem repetidos
    a36 = MT.procurar("A36")
    assert a36.Fy == pytest.approx(248.2113) and a36.Fu == pytest.approx(399.896) and a36.estrutural   # SAP
    for k, d in M.MATERIAIS_PADRAO.items():                                                    # os antigos batem
        mt = MT.procurar(k)
        assert mt is not None and (mt.Fy, mt.Fu) == (d["Fy"], d["Fu"]), k


def test_le_sldmat_em_utf16_e_converte_unidades(tmp_path, monkeypatch):
    arq = tmp_path / "teste.sldmat"
    arq.write_text(SLDMAT, encoding="utf-16")
    mats = MT.ler_sldmat(str(arq))
    a36, sem = mats
    assert a36.biblioteca == "SOLIDWORKS — teste" and a36.classe == "Steel"
    assert a36.E == pytest.approx(200000) and a36.Fy == pytest.approx(250) and a36.Fu == pytest.approx(400)
    assert a36.gama == pytest.approx(7850 * 9.80665 / 1e9) and a36.estrutural
    assert not sem.estrutural
    monkeypatch.setenv("OPENFRIM_SLDMAT", str(tmp_path))
    monkeypatch.setattr(MT, "PASTAS_SW", [])
    MT.bibliotecas.cache_clear()
    try:
        b = MT.bibliotecas()
        assert list(b)[0] == MT.PROPRIA and "SOLIDWORKS — teste" in b
    finally:
        MT.bibliotecas.cache_clear()


def test_aplicar_material_cria_secao_e_exporta_como_aisc():
    m = M.novo_modelo()
    n = [M.adicionar_no(m, *p) for p in ((0, 0, 0), (0, 0, 3000), (4000, 0, 3000))]
    sec = M.secao_para(m, "W250X32.7")
    f1, f2 = M.adicionar_barra(m, n[0], n[1], sec), M.adicionar_barra(m, n[1], n[2], sec)
    a572 = MT.procurar("A572Gr50")
    novas = M.aplicar_material(m, [f2], a572.nome_modelo, a572.props())
    assert novas == {f2: "W250X32.7-A572Gr50"} and m.barras[f1]["secao"] == "W250X32.7"
    assert M.perfil_base(m, "W250X32.7-A572Gr50") == "W250X32.7"
    linha = M.secao_para_sap("W250X32.7-A572Gr50", m.secoes["W250X32.7-A572Gr50"])
    assert "Perfil" not in linha and linha.get("SectInFile") == "W250X32.7"         # continua perfil da AISC
    # depois de reabrir o .$2k (sem a chave Perfil), o sufixo do material ainda dá o perfil
    del m.secoes["W250X32.7-A572Gr50"]["Perfil"]
    assert M.perfil_base(m, "W250X32.7-A572Gr50") == "W250X32.7"
    M.aplicar_material(m, [f2], "A36")                                              # volta ao A36: seção original
    assert m.barras[f2]["secao"] == "W250X32.7"
