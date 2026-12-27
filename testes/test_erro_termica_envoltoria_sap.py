"""Erros-25: carga térmica com envoltória × SAP2000 26 — pórtico testes/bateria_sap_erros25.termica_env (ΔT na viga,
gradientes 2 e 3 nos pilares, combinações com T de sinais trocados, ENV marcada para o aço). Dois erros:
1. atalho do pórtico plano com gradiente fora do plano: travava RX/RY e o gradiente 3 do pilar no plano virava
   momento constante sem cortante, com reação M1 no topo onde R1 é livre (SAP2000: M2 5,34 kN·m na base, ~0 no
   topo, V3 1,33 kN) — nucleo/solver_lote_plano.gradiente_fora_do_plano desliga o atalho;
2. envoltória: o SAP2000 também cruza P do passo Min com os momentos (e Cb) do passo Max e vice-versa (passos
   MaxPmin/MinPmax de nucleo/normas/envoltoria_aco) — pilar 0,8951 → 0,9619 e viga 1,0112 → 1,0389 = SAP2000.
Valores em erros25_sap.json "termica_env"."""
import json
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros25_sap.json").read_text(encoding="utf-8"))["termica_env"]


@pytest.fixture(scope="module")
def proj(tmp_path_factory):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros25 import termica_env
    p = tmp_path_factory.mktemp("term")
    return Projeto.abrir(escrever_s2k(termica_env(), p / "m.$2k", limpo=True), p / "p")


@pytest.mark.parametrize("c", ["C1", "C2", "C3", "C4"])
def test_combinacoes_termicas_iguais_ao_sap(proj, c):
    from testes.test_erro_envoltoria_sap import _of
    d = diferencas(_of(proj, c), SAP[c])
    assert max(v for v, _ in d.values()) < 1e-3, d


def test_gradiente_fora_do_plano_desliga_o_atalho():
    from nucleo.sap.mastan import montar_mastan
    from nucleo.solver_lote import plano
    from testes.bateria_sap_erros25 import termica_env
    m = termica_env()
    assert not plano(montar_mastan(m, "C1")[0])
    for p in m.padroes.values():
        p.curvaturas = [c for c in p.curvaturas if not c[2]]          # só o gradiente no plano: atalho vale
    assert plano(montar_mastan(m, "C1")[0])


def test_envoltoria_termica_igual_ao_sap(proj):
    rz = proj.verificar_aisc("1a", motor="interno")
    nb = proj.sap.nome_barra
    assert {nb(f): float(r["razao"]) for f, r in rz.items()} == pytest.approx(SAP["ENV"]["razoes"], rel=1e-5)
    assert {nb(f): float(r["detalhes"]["Cb"]) for f, r in rz.items()} == pytest.approx(SAP["ENV"]["cb"], rel=1e-5)
    assert {nb(f): float(r["detalhes"]["Pr"]) for f, r in rz.items()} == pytest.approx(SAP["ENV"]["pr"], rel=1e-5)
    assert {r["combo"] for f, r in rz.items() if nb(f) != "1"} == {"ENV MaxPmin"}


def test_texto_do_passo_cruzado_traduzido():
    from nucleo import idioma as I
    from nucleo.normas import envoltoria_aco as EA
    from testes.bateria_sap_erros25 import termica_env
    m = termica_env()
    t = EA.texto_passo(m, "ENV MaxPmin")
    assert "passo Min" in t and "passo Max" in t and EA.do_passo(m, "ENV MinPmax")[1] == "MinPmax"
    try:
        for cod, marca in (("en", "crossed step"), ("es", "paso cruzado")):
            I.definir(cod)
            assert marca in I.texto(t)
    finally:
        I.definir("pt")
