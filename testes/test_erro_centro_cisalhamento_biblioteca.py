"""Erros-18 (26/dez): centro de cisalhamento do U da BIBLIOTECA AISC16M do SAP2000 (FromFile) como a análise do
SAP2000 26 o usa (pendência das erros-8/10). O programa tirava e (centroide → centro de cisalhamento) das dimensões
(sap.geometria.centro_cisalhamento_u); para os perfis da biblioteca o SAP2000 usa outro valor, que o AISC16M.xml não
traz e que nenhuma fórmula das dimensões reproduz (−2,0 a +0,34 % nos 72 U; C150X12.2 29,893 × 29,596 mm). Medido
perfil a perfil (balanço de 3 m, giro sob V2 = V·e·L/(G·J)) e guardado em nucleo/dados/centro_cisalhamento_aisc16m.json.
Antes: giro e deslocamento sob torção do balanço C150X12.2 1,0 % acima; escada de marinheiro com suportes C100X6.7
(bateria erros-10) com reações/deslocamentos/torção 1,6–1,9 % fora — agora ≤ 0,04 %.
Valores do SAP2000 26 em erro_centro_cisalhamento_biblioteca_sap.json (12 balanços de U da biblioteca)."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import secao_catalogo
from nucleo.sap.geometria import _tabela_e_biblioteca, centro_cisalhamento_u
from testes import bateria_sap_util as BU
from testes.bateria_sap_modelos import FIXO, _base, _combo, _sec

SAP = json.loads(Path(__file__).with_name("erro_centro_cisalhamento_biblioteca_sap.json").read_text(
    encoding="utf-8"))["perfis"]


def modelo(perfis):
    """Um balanço vertical de 3 m por perfil (a cada 2 m em X), 1 kN em X na ponta, sem peso próprio."""
    m = _base(0.0)
    p = Padrao("P", 0.0)
    for k, nome in enumerate(perfis):
        _sec(m, nome, nome)
        a, b = NB.adicionar_no(m, k * 2000.0, 0, 0), NB.adicionar_no(m, k * 2000.0, 0, 3000)
        NB.adicionar_barra(m, a, b, nome)
        m.restricoes[a] = FIXO
        p.nos.append((b, np.array([1000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def test_balancos_de_u_da_biblioteca_iguais_ao_sap(tmp_path):
    perfis = list(SAP)
    d = BU.resultados_of(modelo(perfis), tmp_path)["desloc"]
    for k, nome in enumerate(perfis):
        ponta = d[str(2 * k + 2)]
        assert ponta[5] == pytest.approx(SAP[nome]["R3"], rel=2e-5), nome          # antes até 2 % (C100X6.7)
        assert ponta[0] == pytest.approx(SAP[nome]["U1"], rel=1.5e-4), nome      # C380X74: 1e-4 (flexão)


def test_tabela_cobre_os_u_da_biblioteca_e_o_resto_fica_pelas_dimensoes():
    tab = _tabela_e_biblioteca()
    assert len(tab) == 72 and tab["C150X12.2"] == pytest.approx(29.5957)
    s = dict(secao_catalogo("C150X12.2", "A36"), SectionName="C150X12.2")
    assert centro_cisalhamento_u(s) == pytest.approx(29.5957)
    fora = dict(s, SectionName="U1")                 # mesmas dimensões, fora da biblioteca: a fórmula
    fora.pop("FromFile", None)
    fora.pop("Perfil", None)
    assert centro_cisalhamento_u(fora) == pytest.approx(29.8933, abs=1e-3)
