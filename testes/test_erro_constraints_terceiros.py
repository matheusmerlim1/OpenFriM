"""Erros-31 (1): constraints Body/Diaphragm de terceiros (JOINT CONSTRAINT ASSIGNMENTS de um .$2k que não veio das
áreas do programa) eram ignorados com aviso — o modelo rodava solto (andares sem diafragma). Agora nucleo/sap/
constraints_sap: lidos em m.constraints (Body com GDL parciais, Diaphragm com eixo Auto/X/Y/Z e MultiLevel), gravados
de volta e na análise como equações (eqs. 5-1/5-2 do CSI Analysis Reference; giro omitido sai das translações; plano
Auto pelo menor segundo momento). × SAP2000 26 (constraints criados pela OAPI no prédio de 2 andares da bateria_sap_
erros31; valores em erros31_sap.json): 1ª ordem, P-Delta e flambagem iguais.

Achado no caminho: com o diafragma Auto de um andar com degrau (normal inclinada 0,04/0,05) a penalidade das áreas
(fator × o maior dᵢ/cᵢ²) ia a 1e10 × a diagonal e a solução perdia os dígitos (1,9 % fora do SAP2000) — os
constraints de terceiros usam a mesma regra com teto Rayleigh (constraints_sap._kp)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_erros31 import VARIANTES, modelo
from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros31_sap.json").read_text(encoding="utf-8"))


def _of(m, pasta, analise="1a"):
    from testes.test_erro_link_pdelta_2a import _of as of
    return of(m, pasta, analise)


def _confere(of, sap, rot=4e-4, resto=5e-5):
    """Rotações com 6 casas no SAP2000 (resto relativo ao maior valor da grandeza)."""
    d = diferencas(of, sap)
    r = [v for k, (v, _) in d.items() if k.startswith("desloc.R")]
    o = [v for k, (v, _) in d.items() if not k.startswith("desloc.R")]
    assert o and max(o) < resto and max(r) < rot, sorted(d.items(), key=lambda kv: -kv[1][0])[:3]


@pytest.mark.parametrize("nome", list(VARIANTES))
def test_primeira_ordem_igual_ao_sap(tmp_path, nome):
    _confere(_of(modelo(nome), tmp_path), SAP[nome])


@pytest.mark.parametrize("nome", ["diaf", "corpo", "corpo_parcial", "diaf_degrau_auto", "diaf_parede_y",
                                  "corpo_trans"])
def test_pdelta_e_flambagem_iguais_ao_sap(tmp_path, nome):
    sap = SAP[nome + "+pd"]
    _confere(_of(modelo(nome), tmp_path / "s", "2a"), sap)
    lam = _of(modelo(nome), tmp_path / "f", "flamb")
    assert lam == pytest.approx(sap["lambda_sap"][:3], rel=3e-5)


def test_sem_constraint_e_diferente(tmp_path):
    """O prédio sem os constraints (o que o programa fazia) fica longe do SAP2000 com eles."""
    d = diferencas(_of(modelo("diaf", com=False), tmp_path), SAP["diaf"])
    assert max(v for v, _ in d.values()) > 0.05


def _s2k_com_tabelas_do_sap(nome, pasta) -> Path:
    """.$2k do prédio sem constraints + as tabelas de constraints COMO O SAP2000 AS GRAVA (RESTR_TAB da OAPI)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    p = Path(escrever_s2k(modelo(nome, com=False), Path(pasta) / "m.$2k", limpo=True))
    txt, fim = p.read_text(encoding="utf-8"), []
    for tab, linhas in SAP[nome]["tabelas"].items():
        fim.append(f'TABLE:  "{tab}"')
        for r in linhas:
            fim.append("   " + "   ".join(f"{k}={int(v) if isinstance(v, float) else v}" for k, v in r.items()))
        fim.append("")
    i = txt.rindex("END TABLE DATA")
    p.write_text(txt[:i] + "\n".join(fim) + "\n" + txt[i:], encoding="utf-8")
    return p


@pytest.mark.parametrize("nome", ["diaf", "corpo_parcial", "diaf_parede_y"])
def test_le_as_tabelas_do_sap_e_grava_de_volta(tmp_path, nome):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    m = ler_sap(_s2k_com_tabelas_do_sap(nome, tmp_path))
    assert not m.avisos
    esperado = {k: dict(v, nos=sorted(v["nos"])) for k, v in modelo(nome).constraints.items()}
    assert {k: dict(v, nos=sorted(v["nos"])) for k, v in m.constraints.items()} == esperado
    m2 = ler_sap(escrever_s2k(m, tmp_path / "volta.$2k"))
    assert m2.constraints == m.constraints


def test_constraint_das_areas_nao_duplica(tmp_path):
    """Diafragma de área do programa (gravado como DIAPH<área>) continua só na área."""
    from nucleo import modelador as MD
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    from testes.test_areas import _portico_duplo
    m, _, topo = _portico_duplo()
    MD.definir_secao_area(m, "LAJE", "diafragma")
    MD.adicionar_area(m, topo, "LAJE")
    m2 = ler_sap(escrever_s2k(m, tmp_path / "a.$2k"))
    assert m2.constraints == {} and len(m2.areas) == 1


def test_outros_tipos_e_sistema_proprio_avisam(tmp_path):
    from nucleo.sap.constraints_sap import ler
    avisos = []
    T = {"JOINT CONSTRAINT ASSIGNMENTS": [{"Joint": 1, "Constraint": "P1", "Type": "Plate"},
                                          {"Joint": 2, "Constraint": "B", "Type": "Body"},
                                          {"Joint": 3, "Constraint": "B", "Type": "Body"},
                                          {"Joint": 2, "Constraint": "X", "Type": "Body"}],
         "CONSTRAINT DEFINITIONS - BODY": [{"Name": "B", "CoordSys": "CSA", "UX": "Yes"}]}
    out = ler(T, int, avisos.append)
    assert out == {"X": {"tipo": "corpo", "gdl": [True] * 6, "nos": [2]}}
    assert len(avisos) == 3 and "Plate" in avisos[0] and " B " in avisos[1] and " X " in avisos[2]


def test_multinivel_igual_a_um_diafragma_por_andar(tmp_path):
    """MultiLevel = Yes: um diafragma em cada cota (a OAPI do SAP2000 26 não cria; conferido pela lógica)."""
    from testes.bateria_sap_erros31 import _nos, predio
    m, andares = predio()
    m.constraints["DM"] = {"tipo": "diafragma", "eixo": "Auto", "multinivel": True, "nos": _nos(andares, (1, 2))}
    a = _of(m, tmp_path / "m")
    b = _of(modelo("diaf"), tmp_path / "d")
    assert max(v for v, _ in diferencas(a, b).values()) < 1e-9


def test_equacoes_corpo_parcial_tira_o_giro_omitido():
    """Giro omitido sai das translações (5.2.3): só UX e RZ → u1j = u1i − r3i·Δy."""
    from nucleo.sap.constraints_sap import equacoes
    P = np.array([[0.0, 0, 0], [10.0, 20.0, 30.0]])
    eqs = equacoes(P, np.eye(3), (True, False, False, False, False, True))
    assert len(eqs) == 2
    assert sorted(eqs[0]) == sorted([(1, 0, 1.0), (0, 0, -1.0), (0, 5, 20.0)])
    assert sorted(eqs[1]) == sorted([(1, 5, 1.0), (0, 5, -1.0)])


def test_remover_no_tira_do_constraint():
    from nucleo.edicao.nos_barras import remover_no
    m = modelo("diaf")
    j = m.constraints["D1"]["nos"][0]
    remover_no(m, j)
    assert j not in m.constraints["D1"]["nos"]
