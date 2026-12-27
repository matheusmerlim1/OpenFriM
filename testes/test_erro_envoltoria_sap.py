"""Erros-23: combinações com fatores negativos e envoltória (Envelope) marcada para o aço × SAP2000 26.

Pórtico testes/bateria_sap_erros23.envoltoria(): C1 = G + Q + W, C2 = G − W, C3 = 0,6·G − W, C4 = −Q (fatores
negativos: reações, deslocamentos e esforços iguais ao SAP2000), C5 = 3·Q fora da envoltória e sem aço, ENV =
envoltória de C1..C4, a única marcada para o aço. Antes o programa ignorava a envoltória e verificava TODAS as
combinações (a C5 governava: 2,87 na viga, SAP2000 1,17). Agora a envoltória entra pelos passos Max/Min do SAP2000
(nucleo/normas/envoltoria_aco): esforços não concomitantes em cada estação e Cb do diagrama do passo — pilar 0,8319
(a pior combinação isolada dá 0,7356, também igual ao SAP2000 com C1..C4 marcadas uma a uma)."""
import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros23_sap.json").read_text(encoding="utf-8"))["envoltoria"]


@pytest.fixture(scope="module")
def proj(tmp_path_factory):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros23 import envoltoria
    p = tmp_path_factory.mktemp("env")
    return Projeto.abrir(escrever_s2k(envoltoria(), p / "m.$2k", limpo=True), p / "p")


def _of(pj, c):
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    r = pj.rodar(c, "1a", "interno")
    mp, res, nj = pj.mapa(c), r.final, pj.sap.nome_junta
    out = {"reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                       for x in tabela_reacoes(pj.sap, mp, res, c)},
           "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                      for x in tabela_deslocamentos(pj.sap, mp, res, c)}, "pontas": {}}
    for x in tabela_esforcos(pj.sap, mp, res, c):
        v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e = out["pontas"].setdefault(pj.sap.nome_barra(x["Frame"]), [v, v])
        e[1] = v
    return out


@pytest.mark.parametrize("c", ["C1", "C2", "C3", "C4", "C5"])
def test_fatores_negativos_iguais_ao_sap(proj, c):
    d = diferencas(_of(proj, c), SAP[c])
    rot = {k: v for k, v in d.items() if k.startswith("desloc.R")}
    resto = {k: v for k, v in d.items() if k not in rot}
    assert max(v for v, _ in resto.values()) < 1e-5, resto
    assert max((v for v, _ in rot.values()), default=0.0) < 3e-4, rot


def test_envoltoria_das_reacoes(proj):
    """Passos Max/Min das reações = maior/menor de cada componente entre C1..C4 (não concomitantes)."""
    R = [_of(proj, c)["reacoes"] for c in ("C1", "C2", "C3", "C4")]
    for passo, red in (("Max", np.max), ("Min", np.min)):
        for no, v in SAP["ENV"]["reacoes"][passo].items():
            assert red([r[no] for r in R], axis=0) == pytest.approx(v, abs=1e-4), (passo, no)


def test_combos_aco_pela_envoltoria(proj):
    assert proj.combos_aco() == ["C1", "C2", "C3", "C4"]


def test_razoes_da_envoltoria_iguais_ao_sap(proj):
    rz = proj.verificar_aisc("1a", motor="interno")
    nb = proj.sap.nome_barra
    assert {nb(f): float(r["razao"]) for f, r in rz.items()} == pytest.approx(SAP["ENV"]["razoes"], rel=1e-5)
    assert {nb(f): r["detalhes"].get("Cb") for f, r in rz.items()} == pytest.approx(SAP["ENV"]["cb"], rel=1e-5)
    assert all(r["combo"].startswith("ENV ") for r in rz.values())


def test_combinacoes_isoladas_iguais_ao_sap(proj):
    rz = proj.verificar_aisc("1a", motor="interno", combos=["C1", "C2", "C3", "C4"])
    nb = proj.sap.nome_barra
    assert {nb(f): float(r["razao"]) for f, r in rz.items()} == pytest.approx(SAP["isoladas"]["razoes"], rel=1e-5)
    assert {nb(f): r["combo"] for f, r in rz.items()} == SAP["isoladas"]["combo"]


def test_marcadas_recursivo_e_sem_membros():
    from types import SimpleNamespace
    from nucleo.normas.envoltoria_aco import marcadas
    m = SimpleNamespace(combos={
        "A": {"tipo": "Linear Add", "aco": None, "casos": [("G", 1.0)]},
        "B": {"tipo": "Linear Add", "aco": "Strength", "casos": [("G", 2.0)]},
        "E1": {"tipo": "Envelope", "aco": None, "casos": [("A", 1.0)]},
        "E2": {"tipo": "Envelope", "aco": "Strength", "casos": [("E1", 1.0), ("B", 1.0), ("E2", 1.0)]},
        "E3": {"tipo": "Envelope", "aco": "Strength", "casos": [("X", 1.0)]}})
    assert marcadas(m, ["A", "B"]) == (["B"], {"E2": ["A", "B"]})
