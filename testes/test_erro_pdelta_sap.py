"""Erros-23: 2ª ordem (P-Delta) do programa × SAP2000 26 — caso estático não linear P-Delta criado pela OAPI
(testes/sap_rodar_norma, pdelta: sem nada no .$2k), combinação OF_PD_C dimensionada pela AISC 360-16 ASD.

Pórtico plano e espacial (testes/bateria_sap_erros23.pd_plano/pd_espacial) com carga gravitacional grande e lateral:
deslocamentos, esforços nas pontas e reações iguais (< 1e-5 do maior valor; rotações < 3e-4, malha). O SAP2000
dimensiona a 2ª ordem com B1 = B2 = 1 (análise de 2ª ordem geral, padrão da análise direta) e não reduz a rigidez
na análise (a tabela de decisão mostra EA/EI × 0,8, mas os deslocamentos são os da rigidez cheia) — como o programa.
Razões iguais depois da correção do limiar da H1.3 (test_erro_h13_limiar_sap): as vigas do espacial têm Mry/Mcy
≈ 0,02 e o programa usava a H1.3 (até 0,05), o SAP2000 a H1-1b (0,3475 → 0,3769 e 0,4703 → 0,5117)."""
import json
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros23_sap.json").read_text(encoding="utf-8"))


def _of(m, pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(escrever_s2k(m, Path(pasta) / "m.$2k", limpo=True), Path(pasta) / "p")
    r = pj.rodar("C1", "2a", "interno")
    mp, res, nj = pj.mapa("C1"), r.final, pj.sap.nome_junta
    out = {"reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                       for x in tabela_reacoes(pj.sap, mp, res, "C1")},
           "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                      for x in tabela_deslocamentos(pj.sap, mp, res, "C1")}, "pontas": {}}
    for x in tabela_esforcos(pj.sap, mp, res, "C1"):
        v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e = out["pontas"].setdefault(pj.sap.nome_barra(x["Frame"]), [v, v])
        e[1] = v
    rz = pj.verificar_aisc("2a", motor="interno", combos=["C1"])
    out["razoes"] = {pj.sap.nome_barra(f): float(v["razao"]) for f, v in rz.items() if v.get("razao") is not None}
    return out


@pytest.mark.parametrize("nome", ["pd_plano", "pd_espacial"])
def test_pdelta_igual_ao_sap(tmp_path, nome):
    from testes import bateria_sap_erros23 as B
    of = _of(getattr(B, nome)(), tmp_path)
    d = diferencas(of, SAP[nome])
    rot = {k: v for k, v in d.items() if k.startswith("desloc.R")}
    resto = {k: v for k, v in d.items() if k not in rot}
    assert max(v for v, _ in resto.values()) < 1e-5, resto
    assert max((v for v, _ in rot.values()), default=0.0) < 3e-4, rot
    assert of["razoes"] == pytest.approx(SAP[nome]["razoes"], rel=1e-5)


def test_amplificacao_de_segunda_ordem_e_relevante(tmp_path):
    """A comparação vale alguma coisa: no pórtico plano a 2ª ordem aumenta o deslocamento lateral em > 10 %."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros23 import pd_plano
    pj = Projeto.abrir(escrever_s2k(pd_plano(), tmp_path / "m.$2k", limpo=True), tmp_path / "p")
    u1, u2 = (float(pj.rodar("C1", a, "interno").final.desloc[:, 0].max()) for a in ("1a", "2a"))
    assert u2 / u1 > 1.1
    assert max(v[0] for v in SAP["pd_plano"]["desloc"].values()) == pytest.approx(u2, rel=1e-5)   # malha inclusa


def test_runner_cria_o_caso_pdelta_pela_oapi():
    """Nada de P-Delta no .$2k (log de importação = janela modal): o caso nasce pela OAPI no modelo aberto."""
    import inspect
    from testes import sap_rodar_norma as R
    fonte = inspect.getsource(R._caso_pdelta)
    assert "SetGeometricNonlinearity" in fonte and "StaticNonlinear" in fonte
    assert R.ABERTURA_S <= 60
