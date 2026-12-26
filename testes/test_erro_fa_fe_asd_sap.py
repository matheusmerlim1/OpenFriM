"""Erros 15 (1): barra instável na H1-1 da AISC ASD 1989 / API RP 2A-WSD (fa ≥ F'e) como o SAP2000 26.

Na treliça de U paramétrico (testes/bateria_sap_modelos.trelica_u_param), barras 3 e 18, o SAP2000 (instância própria
oculta, malha 500 mm, AISC-ASD89; a API RP2A-WSD2014 faz o mesmo — bateria_sap_erros11.json) não dá razão:
Status "See ErrMsg", ErrMsg "fa > Fe  (ASD H1); Design can not proceed". O programa mostrava a razão 9,99, como se
calculada. Agora: a barra continua NÃO atende (vermelha, no topo), leva "erro" com a mensagem, e onde a razão é
escrita sai "fa ≥ F'e" (registro, tabela de resultados, tabela no padrão do SAP2000, detalhes, diagnóstico,
memória). fa, Fa, F'e = SAP2000. Valores do SAP2000 em erro_fa_fe_asd_sap.json."""
import json
from pathlib import Path

import pytest

from nucleo.normas import instavel as IV

SAP = json.loads(Path(__file__).with_name("erro_fa_fe_asd_sap.json").read_text(encoding="utf-8"))["AISC-ASD89"]
INSTAVEIS = sorted(f for f, v in SAP.items() if v["Ratio"] is None)


@pytest.fixture(scope="module")
def proj(tmp_path_factory):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_modelos import trelica_u_param
    p = tmp_path_factory.mktemp("fafe")
    return Projeto.abrir(escrever_s2k(trelica_u_param(), p / "m.$2k"), p / "t")


def _res(pj, norma):
    res = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo=None, combos=["C1"])
    return {pj.sap.nome_barra(f): r for f, r in res.items()}, res


def test_sap_recusa_as_barras_3_e_18():
    assert INSTAVEIS == ["18", "3"]
    for f in INSTAVEIS:
        assert SAP[f]["ErrMsg"] == IV.STATUS_SAP and SAP[f]["ffa"] > SAP[f]["FeMinor"]


@pytest.mark.parametrize("norma", ["AISC ASD 1989", "API RP 2A-WSD"])
def test_barra_instavel_marcada_como_o_sap(proj, norma):
    por_nome, _ = _res(proj, norma)
    for f, v in SAP.items():
        r = por_nome[f]
        if v["Ratio"] is None:
            assert r.get("erro") == IV.MSG and r["razao"] > 1 and IV.texto(r) == IV.ROTULO
            d = r["detalhes"]
            assert abs(d["fa"]) == pytest.approx(v["ffa"], rel=1e-4)
            assert d["Fa"] == pytest.approx(v["Fa"], rel=1e-4)
            assert d["Fey"] == pytest.approx(v["FeMinor"], rel=1e-4)
            assert d["Fex"] == pytest.approx(v["FeMajor"], rel=1e-4)
        else:
            assert "erro" not in r and IV.texto(r) != IV.ROTULO
            if norma == "AISC ASD 1989":
                assert r["razao"] == pytest.approx(v["Ratio"], abs=1e-3), f       # ÷ máx. 1,35: ≤ 0,08 %


def test_saidas_sem_o_numero_9_99(proj):
    from nucleo import detalhes_verificacao as DV
    from nucleo import tabelas_sap
    from nucleo.diagnostico_texto import _raz
    from nucleo.memoria_calculo.resumo import _por_secao
    por_nome, res = _res(proj, "AISC ASD 1989")
    linha = {str(x[0]): x for x in tabelas_sap.aco_resumo(proj, res)[2]}
    f3 = next(f for f in res if proj.sap.nome_barra(f) == "3")
    assert linha[str(f3)][3] == IV.STATUS_SAP and linha[str(f3)][6] == ""
    assert all(isinstance(x[6], float) for k, x in linha.items() if proj.sap.nome_barra(int(k)) not in INSTAVEIS)
    r3 = por_nome["3"]
    pc = DV.parcelas_norma(r3)
    assert pc["instavel"] and IV.MSG in pc["notas"] and all(t["valor"] < 9 for t in pc["termos"])
    assert _raz({"tipo": "barra", "razao": r3["razao"], "erro": r3["erro"]}) == IV.ROTULO
    assert _raz({"tipo": "barra", "razao": 1.5, "erro": ""}) != IV.ROTULO
    assert _por_secao(res)[0][1] == IV.ROTULO                # a seção AL: pior barra instável
    txt = IV.resumo(res)
    assert txt.startswith("Atenção: 2 barra(s)") and "Design can not proceed" in txt


def test_aisc_360_nao_marca(proj):
    _, res = _res(proj, "AISC 360-16")
    assert not any(r.get("erro") for r in res.values()) and IV.resumo(res) == ""
