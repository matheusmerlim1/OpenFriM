"""Erros-33 (27/dez, autorizado pelo usuário): no modelo em BARRAS o giro normal (drilling) das áreas de casca e de
membrana tinha uma mola PRESA AO CHÃO (DRILL·E·t·A em cada nó) e a membrana ainda w, θx, θy ao chão (DRILL·E·t·…):
a área segurava a estrutura sozinha. Agora, como na análise em CASCAS, o giro normal é relativo entre os nós do
elemento (casca_config.aplicar → casca_formulacao._giro_relativo) e a mola de w/θ da membrana é só contra a matriz
singular (areas_elemento.FORA = 1e-8 · E·t). × SAP2000 26 (|OF − SAP| / maior valor do SAP2000):
- balanço/biapoiada de perfil em cascas com aranha rígida (o .$2k da casca2 lido em BARRAS; casca2_sap.json): flecha
  antes 1,6–17,5 % (tubo em balanço: −14 % no momento de engaste), agora ≤ 0,26 %, M2 do engaste exato;
- chapa de membrana do modelo real (test_sap2000): o peso que faltava nas reações (2,9 N de 13,7 kN) → 0,0003 N;
- laje 6 × 4 m sobre vigas com gravidade horizontal (erros33_sap.json): "gravh" (1 elemento) V3 das vigas
  4,5 % → 0,16 %; "gravhm" (a mesma área em 12 × 8 no SAP2000 e no programa) reações F1 0,024 → 0,009 %, V3 10,6 →
  7,0 %, M2 10,3 → 8,0 %; lajes com carga vertical: iguais a antes. Erros-34: o resto era a formulação do giro do
  elemento — com a membrana do SAP2000 (nucleo/casca_giro, test_erro_giro_sap) gravh e gravhm ficam < 5e-4."""
import json
import re
from pathlib import Path

import numpy as np
import pytest

SAP33 = json.loads(Path(__file__).with_name("erros33_sap.json").read_text(encoding="utf-8"))
SAPC2 = json.loads(Path(__file__).with_name("casca2_sap.json").read_text(encoding="utf-8"))


def _rotacao_rigida(xyz):
    """Deslocamento de corpo rígido: giro θ = 1e-3 em torno da normal do elemento (pelo centro)."""
    from nucleo import areas_elemento as AE
    _, R = AE._local(xyz)
    n = R[2]
    c = xyz.mean(axis=0)
    d = np.zeros(24)
    for k, p in enumerate(xyz):
        d[6 * k:6 * k + 3] = 1e-3 * np.cross(n, p - c)
        d[6 * k + 3:6 * k + 6] = 1e-3 * n
    return d


@pytest.mark.parametrize("tipo", ["casca", "membrana"])
def test_giro_rigido_nao_tem_rigidez_em_barras(tipo):
    """Em BARRAS o elemento recebe "giro" (relativo): girar a área inteira no próprio plano não custa nada."""
    from nucleo import casca_config as CC
    from nucleo.casca_formulacao import k_elemento
    from nucleo.edicao import nos_barras as NB

    class Mod:
        cascas = [{"tipo": tipo, "E": 200000.0, "nu": 0.3, "t": 10.0, "nos": [1, 2, 3, 4], "area": 1}]
    m = NB.novo_modelo()
    CC.aplicar(m, Mod)
    assert Mod.cascas[0]["giro"]
    xyz = np.array([[0, 0, 0], [500.0, 0, 100], [520.0, 400, 120], [-10, 380, 10]])
    d = _rotacao_rigida(xyz)
    f = k_elemento(xyz, Mod.cascas[0]) @ d
    from nucleo import areas_elemento as AE
    f0 = AE.k_casca(xyz, 200000.0, 0.3, 10.0, tipo) @ d          # antes: a mola ao chão resistia
    assert np.abs(f).max() < 1e-6 * np.abs(f0).max()


@pytest.mark.parametrize("caso", ["w_bal", "u_bal", "box_bal", "tubo_bal", "tubo_bi"])
def test_perfil_em_cascas_com_aranha_lido_em_barras_igual_ao_sap(tmp_path, caso):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_reacoes
    from testes import bateria_sap_casca2 as C2
    _, mc, medida, _ = C2.modelo(caso)
    pj = Projeto.abrir(str(escrever_s2k(mc, tmp_path / "s.$2k", limpo=True)), tmp_path / "t")
    r = pj.rodar("DEAD", "1a", "interno")
    mp, nj = pj.mapa("DEAD"), pj.sap.nome_junta
    u = {str(nj(x["Joint"])): float(x["U3"]) for x in tabela_deslocamentos(pj.sap, mp, r.final, "DEAD")}
    R = {str(nj(x["Joint"])): float(x["M2"]) * 1e6 for x in tabela_reacoes(pj.sap, mp, r.final, "DEAD")}
    s = SAPC2[caso]
    U = float(np.mean([u[str(j)] for j in medida]))
    assert U == pytest.approx(s["U3"], rel=0.004)                 # antes: 1,6 a 17,5 % mais rígido
    esc = max(abs(v[1]) for v in s["R"].values()) or 1.0
    for j, v in s["R"].items():
        assert abs(R[j] - v[1]) <= 1e-4 * esc, j                    # antes: −14 % no engaste do tubo


def _gravh(caso, pasta):
    from testes.bateria_sap_erros33 import s2k
    from testes.test_erro_cargas_extra_sap import _tabelas_txt
    from testes.test_erro_casca_terceiros import _abrir
    s = SAP33[caso]
    tabs = dict(s["grav_tab"])
    if caso == "gravhm":                                           # a malha 12 × 8 como o SAP2000 a grava
        tabs["AREA AUTO MESH ASSIGNMENTS"] = s["malha_tab"]
    arq = s2k(caso, pasta)
    txt = re.sub(r'TABLE:  "AREA AUTO MESH ASSIGNMENTS"\n(   .*\n)+\n', "", arq.read_text(encoding="utf-8"))
    arq.write_text(txt.replace('TABLE:  "COMBINATION DEFINITIONS"', _tabelas_txt(tabs) + 'TABLE:  "COMBINATION '
                                                                                         'DEFINITIONS"'),
                   encoding="utf-8")
    return _abrir(arq, Path(pasta) / "p")


def test_gravidade_horizontal_na_laje_com_malha(tmp_path):
    from testes.bateria_sap_util import diferencas
    m, of = _gravh("gravhm", tmp_path)
    assert m.areas[1]["malha"] == pytest.approx(500.0)
    d = {k: v for k, (v, _) in diferencas(of, SAP33["gravhm"]).items()}
    assert d["reacoes.F1"] < 1e-4 and d["reacoes.F2"] < 1e-4 and d["pontas.P"] < 1e-4   # erros-33: 9e-5/2e-3/2e-3
    assert d["pontas.V3"] < 5e-4 and d["pontas.M2"] < 5e-4    # erros-34 (casca_giro); erros-33 0,07/0,08; antes 0,11/0,10


def test_gravidade_horizontal_num_elemento(tmp_path):
    from testes.bateria_sap_util import diferencas
    _, of = _gravh("gravh", tmp_path)
    d = {k: v for k, (v, _) in diferencas(of, SAP33["gravh"]).items()}
    assert d["pontas.V3"] < 1e-4 and d["pontas.M2"] < 1e-4           # erros-33 0,0016/0,17; antes 0,045/0,25
