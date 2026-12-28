"""Erros-39: pressão de superfície nas áreas (AREA LOADS - SURFACE PRESSURE do SAP2000), com e sem padrão de nós
(Joint Pattern). Antes a tabela não era lida (aviso "tabela de carga não lida"): a placa ficava SEM carga (reações e
deslocamentos nulos × SAP2000 U3 0,893 mm em "pr_base"). Agora (nucleo/sap/pressao_area) face Bottom empurra em +3,
Top em −3, borda k no plano para dentro (× espessura), o padrão de nós multiplica a pressão em cada canto (bilinear
na área, linear no lado, forças consistentes) — × SAP2000 26 (testes/bateria_sap_erros39: placa 3 × 3 horizontal e
inclinada, padrão positivo e negativo): reações e translações a 1e-4; giros fora do plano a 1e-3 (o SAP2000 grava
6 casas). Nas bordas (carga no plano) o giro "drilling" é da formulação, não da carga: fora da comparação. Shell-Thick:
só a resultante (a flexão espessa é outra pendência). O .$2k gravado pelo programa leva SURFACE PRESSURE e JOINT
PATTERN e o SAP2000 dá o mesmo resultado (casos "s2k_*").

Junto (AreaObj.SetLoadUniform, casos "ul*"): AREA LOADS - UNIFORM nos eixos LOCAIS da área (Dir 1/2/3) era ignorada —
o leitor dá "Dir=3" como 3.0 e a comparação era com "3" (em .$2k de terceiros, com aviso; nos gravados pelo programa
nem isso, nem a projetada): placa sem carga × SAP2000. Agora (areas_terceiros.direcao, nos dois caminhos) = SAP2000."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_util import diferencas
from testes.test_erro_momento_barra_sap import _of

SAP = json.loads(Path(__file__).with_name("erros39_sap.json").read_text(encoding="utf-8"))
FACES = ["pr_base", "pr_topo", "pr_jp", "pr_jp_neg", "pr_incl"]
BORDAS = ["pr_borda", "pr_borda_jp", "pr_borda_incl", "ul1_incl"]      # carga no plano: giro "drilling" fora
UNIF = ["ul3", "ul_gproj_incl"]


def s2k(pasta, nome: str) -> Path:
    """.$2k do programa com a placa do caso e as tabelas de pressão/padrão de nós como o SAP2000 as gravou."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    from testes.bateria_sap_erros39 import placa
    tb = {k: v for k, v in SAP[nome]["tabelas"].items() if k != "LOAD PATTERN DEFINITIONS"}
    return _trocar_tabelas(escrever_s2k(placa(nome)[0], Path(pasta) / f"{nome}.$2k", limpo=True), tb)


def _sap(nome):
    s = SAP[nome]
    return {k: {j: v for j, v in s[k].items() if not j.startswith("~")} for k in ("reacoes", "desloc")}


def _comparar(nome, of):
    assert not of["avisos"], of["avisos"]
    d = diferencas(of, _sap(nome))
    assert d
    for k, (v, onde) in d.items():
        giro = k.startswith("desloc.R")
        if giro and nome in BORDAS:
            continue
        assert v < (1e-3 if giro else 1e-4), (k, v, onde)


@pytest.mark.parametrize("nome", FACES + BORDAS + UNIF)
def test_igual_ao_sap(nome):
    with tempfile.TemporaryDirectory() as t:
        _comparar(nome, _of(s2k(t, nome), t))


def test_shell_thick_resultante():
    with tempfile.TemporaryDirectory() as t:
        of = _of(s2k(t, "pr_jp_grossa"), t)
    a = np.sum(list(of["reacoes"].values()), axis=0)[:3]
    b = np.sum(list(SAP["pr_jp_grossa"]["reacoes"].values()), axis=0)[:3]
    assert abs(b[2]) > 10 and np.abs(a - b).max() < 1e-4 * abs(b[2])


@pytest.mark.parametrize("nome", ["pr_jp", "pr_borda_incl"])
def test_grava_e_rele_igual_e_o_sap2000_tambem(nome):
    """O .$2k gravado pelo programa: SAP2000 (s2k_<caso>, sem OAPI) = o do caso; o programa relido = o mesmo."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.sap.leitura import ler_sap
    a, b = SAP[nome], SAP["s2k_" + nome]
    for k in ("desloc", "reacoes"):
        assert all(np.allclose(a[k][j], b[k][j], atol=1e-9) for j in a[k])
    with tempfile.TemporaryDirectory() as t:
        arq = escrever_s2k(ler_sap(s2k(t, nome)), Path(t) / "de_novo.$2k", limpo=True)
        T = ler_tabelas(arq)
        assert len(T["AREA LOADS - SURFACE PRESSURE"]) == len(a["tabelas"]["AREA LOADS - SURFACE PRESSURE"])
        assert not T.get("AREA LOADS - UNIFORM")
        _comparar(nome, _of(arq, t))


def test_malha_fina_e_varias_combinacoes():
    """Malha automática de 100 mm (o padrão de nós interpolado nos nós internos da área) dá a mesma resultante e a
    combinação 2 × DEAD (malha reaproveitada: nucleo/sap/malha_leve_casca) o dobro."""
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_reacoes
    with tempfile.TemporaryDirectory() as t:
        arq = s2k(t, "pr_jp_neg")
        txt = arq.read_text(encoding="utf-8").replace("Max1=1000000   Max2=1000000", "Max1=100   Max2=100")
        arq.write_text(txt, encoding="utf-8")
        pj = Projeto.abrir(str(arq), Path(t) / "of")
        pj.sap.combos["C2"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("DEAD", 2.0)]}
        pj.rodar_varias(["C1", "C2"], "1a", "interno")
        soma = {c: np.sum([[float(x[k]) for k in ("F1", "F2", "F3")] for x in tabela_reacoes(
            pj.sap, pj.mapa(c), pj.rodadas[(c, "1a")].final, c)], axis=0) for c in ("C1", "C2")}
        assert max(len(v) for v in pj.mapa("C1")["cascas"].values()) == 12
    b = np.sum(list(SAP["pr_jp_neg"]["reacoes"].values()), axis=0)[:3]
    assert np.abs(soma["C1"] - b).max() < 1e-4 * np.abs(b).max()
    assert np.abs(soma["C2"] - 2 * soma["C1"]).max() < 1e-9 * np.abs(b).max()


def test_carga_variavel_consistente():
    """CargaVariavel: campo bilinear integrado exato (Gauss 2 × 2) — resultante e momento iguais aos analíticos."""
    from nucleo import areas as AR
    from nucleo.sap.pressao_area import CargaVariavel
    P = np.array([[0.0, 0, 0], [1000, 100, 0], [900, 800, 0], [-50, 700, 0]])
    q = np.outer([1.0, 2.0, -1.0, 0.5], [0, 0, -0.01])
    cv = np.zeros(3) + CargaVariavel(P, q) + np.array([0, 0, 0.001])
    pts, elem = AR.malha(P, 1000.0)
    pf, ef = AR.malha(P, 97.0)
    F1, F2 = AR.nodais_uniforme(pts, elem, cv), AR.nodais_uniforme(pf, ef, cv)
    assert np.allclose(F1.sum(axis=0), F2.sum(axis=0), rtol=1e-9)
    assert np.allclose((pts[:, 0] * F1[:, 2]).sum(), (pf[:, 0] * F2[:, 2]).sum(), rtol=1e-9)


def test_direcao_local_numerica():
    from nucleo.sap.areas_terceiros import direcao
    P = [np.array(x, float) for x in ([0, 0, 0], [1000, 0, 0], [1000, 500, 0], [0, 500, 0])]
    for d, v in (("3", [0, 0, 1]), (3.0, [0, 0, 1]), ("3.0", [0, 0, 1]), (1, [1, 0, 0]), ("Z", [0, 0, 1])):
        assert np.allclose(direcao(str(d), P)[0], v), d
    assert direcao("Outra", P) is None
