"""Razões AISC 360-16 (ASD) do OpenFriM iguais às do SAP2000 26 (r24; valores gravados em razoes_sap_valores.json,
o SAP2000 não é preciso para rodar) — modelos de testes/bateria_sap_razoes.py:

- perfil fora da biblioteca AISC do SAP2000 (Gerdau): dimensionado com as propriedades recalculadas pelas dimensões
  (props_sap.de_projeto) — antes a razão saía até 7 % ABAIXO da do SAP2000 (contra a segurança);
- perfil AISC (biblioteca): propriedades tabeladas;
- Cb com Mmax nas pontas e nos quartos; H1.2 na tração (Cb × √(1 + 1,5·Pr/Pey)); H1.3 a/b na compressão
  (nucleo.normas.aisc_h1)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_razoes as BR
from testes import bateria_sap_util as BU

SAP = json.loads(Path(__file__).with_name("razoes_sap_valores.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("nome", list(BR.CASOS))
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    of = BU.razoes_of(BR.CASOS[nome](), tmp_path)
    ref = SAP[nome]["razoes"]
    assert of.keys() == ref.keys()
    for k, r in ref.items():
        assert of[k] == pytest.approx(r, rel=1e-3, abs=1e-5), (nome, k, of[k], r)


def test_cb_e_equacao_como_o_sap2000(tmp_path):
    """Cb e a equação que governa nas vigas (tração → H1.2 com Cb maior; compressão leve → H1.3b)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    for nome in ("pp", "pp_t", "q_t60", "q_c5", "qm_c20"):
        pj = Projeto.abrir(escrever_s2k(BR.CASOS[nome](), tmp_path / f"{nome}.$2k"), tmp_path / nome)
        r = pj.verificar_aisc("1a", motor="interno", combos=["C1"])[1]
        assert r["detalhes"]["Cb"] == pytest.approx(SAP[nome]["cb"]["1"], rel=1e-5), nome
        eq = {"q_c5": "H1.3b", "qm_c20": "H1.3a"}.get(nome, "H1-1b")
        assert eq in r["eq"] and eq in SAP[nome]["eq"]["1"], (nome, r["eq"], SAP[nome]["eq"]["1"])


def test_gerdau_dimensiona_pelas_dimensoes():
    from nucleo.edicao.secoes import secao_catalogo
    from nucleo.sap.props_sap import de_projeto
    g, a = secao_catalogo("W200X26.6-GERDAU", "A36"), secao_catalogo("W200X26.6", "A36")
    dg, da = de_projeto(g, "W200X26.6-GERDAU"), de_projeto(a, "W200X26.6")
    assert da == a                                     # AISC: biblioteca do SAP2000 (tabeladas)
    assert dg["Z33"] < g["Z33"] and dg["TorsConst"] < g["TorsConst"]      # sem raio de concordância


def test_detalhes_somam_o_total_nas_equacoes_novas(tmp_path):
    """H1.3a, H1.3b (H1-2) e H2-1 (cantoneira): as parcelas do detalhe somam a razão."""
    from nucleo.detalhes_verificacao import parcelas_norma
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_modelos as BM
    vistos = set()
    for nome, m in (("q_c5", BR.CASOS["q_c5"]()), ("qm_c20", BR.CASOS["qm_c20"]()), ("tl", BM.trelica_l(10))):
        pj = Projeto.abrir(escrever_s2k(m, tmp_path / f"{nome}.$2k"), tmp_path / nome)
        for r in pj.verificar_aisc("1a", motor="interno", combos=["C1"]).values():
            p = parcelas_norma(r)
            assert sum(t["valor"] for t in p["termos"]) == pytest.approx(r["razao"], rel=1e-9), (nome, r["eq"])
            vistos.add(r["eq"].split(",")[0])
    assert {"H1.3a", "H1.3b", "H2-1"} <= vistos
