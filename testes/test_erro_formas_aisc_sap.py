"""Erros-33 (27/dez): o SAP2000 26 dimensiona pela AISC 360 o perfil T (Tee), a barra retangular maciça
(Rectangular), a barra redonda maciça (Circle) e a dupla U costas com costas (Double Channel), e o programa só
avisava "barras analisadas mas SEM verificação de norma" — razão nenhuma nessas barras.

Agora (como o SAP2000 26, testes/bateria_sap_formas33, valores em erros33_formas_sap.json):
- T: nucleo/normas/aisc_tee (E3/E4/E7, F9 com a alma tracionada ou comprimida, F6 da mesa no eixo menor; H2-1 nos
  pontos da seção na 360-16, H1-1 com a alma tracionada na 360-22);
- barra retangular: E3 e F11 (Lb·d/t², com Cb), H1.2/H1.3 como o I;
- barra redonda: o tubo de parede d/2 (F11-1, Mn = 1,6·My; SRSS de M2 e M3);
- dupla U: E3/E4 (torção com o Cw da seção)/E7, F2/F3 com c = 1 e a mesa de UMA U, F6, H1.2/H1.3.
56 barras (balanços de 2 e 6 m com força para baixo, para cima, lateral, compressão e tração com flexão; pilar de
3 m), ASD, 360-16 e 360-22: todas as razões iguais às do SAP2000 (< 0,01 %). Antes: nenhuma razão."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_formas33 as B

SAP = json.loads(Path(__file__).with_name("erros33_formas_sap.json").read_text(encoding="utf-8"))
_CACHE: dict = {}


def _of(cod, tmp_path_factory):
    if cod not in _CACHE:
        _CACHE[cod] = B.razoes(cod, tmp_path_factory.mktemp(cod[-2:]), SAP)
    return _CACHE[cod]


@pytest.mark.parametrize("cod", ["AISC 360-16", "AISC 360-22"])
def test_razoes_iguais_ao_sap2000(cod, tmp_path_factory):
    of = _of(cod, tmp_path_factory)
    sap = SAP[cod]
    assert set(of) == set(sap), "todas as barras com razão"
    for b, s in sap.items():
        assert of[b]["razao"] == pytest.approx(s["razao"], rel=2e-4), (b, of[b]["eq"], s["eq"])


@pytest.mark.parametrize("cod", ["AISC 360-16", "AISC 360-22"])
def test_capacidades_iguais_ao_sap2000(cod, tmp_path_factory):
    """Mc no eixo menor de todas as barras; Pc das comprimidas; Mc no eixo maior das fletidas em x."""
    of = _of(cod, tmp_path_factory)
    for b, s in SAP[cod].items():
        d = of[b]["detalhes"]
        assert d["Mcy"] == pytest.approx(s["Mc2"], rel=2e-4), b
        if d["Pr"] < 0:
            assert -d["Pc"] == pytest.approx(s["Pc"], rel=2e-4), b
        if d["Mrx"] > 0:
            assert d["Mcx"] == pytest.approx(s["Mc3"], rel=2e-4), b


def test_props_do_programa_iguais_as_do_sap2000():
    """As seções da bateria montadas pelo programa (bateria_sap_formas33) têm as propriedades da GetSectProps."""
    for nome, fn in B.SECOES.items():
        if nome == "D1":
            continue
        s, p = fn(), SAP["PROPS_SECAO"][nome]
        for k in ("Area", "I33", "I22", "Z33", "Z22"):
            assert s[k] == pytest.approx(p[k], rel=1e-6), (nome, k)


def test_abracadeira_fora_da_aisc(tmp_path):
    """A abraçadeira do andaime (Circle "ABRACADEIRA …", verificada pela EN 12811) continua fora da AISC 360."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    m = B.modelo_sap(SAP["SECAO_TAB"])
    m.secoes["ABRACADEIRA C1"] = dict(m.secoes["C1"], SectionName="ABRACADEIRA C1")
    alvo = sorted(f for f, b in m.barras.items() if b["secao"] == "C1")
    m.barras[alvo[0]]["secao"] = "ABRACADEIRA C1"
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
    assert alvo[0] not in res and alvo[1] in res
    assert not any("SEM verificação" in a for a in pj.sap.avisos)


def test_passo_a_passo_com_os_numeros_da_verificacao(tmp_path):
    from nucleo import passo_a_passo as PP
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(B.modelo_sap(SAP["SECAO_TAB"]), tmp_path / "m.$2k"), tmp_path / "t")
    res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])

    class Doc:
        def par(self, *a, **k):
            pass

        def eq(self, *a, **k):
            pass

        def tabela(self, *a, **k):
            pass
    for f in (2, 25, 49):                            # T (alma tracionada), barra retangular, dupla U
        out = PP.flambagem(Doc(), pj, f, res[f])
        d = res[f]["detalhes"]
        assert out["Mcx"] == pytest.approx(d["Mcx"], rel=1e-9) and out["Mcy"] == pytest.approx(d["Mcy"], rel=1e-9)
