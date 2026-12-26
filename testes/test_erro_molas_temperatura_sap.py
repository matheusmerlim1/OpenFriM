"""Erros 15 (2): molas de nó (JOINT SPRING ASSIGNMENTS 1 - UNCOUPLED) e carga de temperatura (FRAME LOADS -
TEMPERATURE) do .$2k do SAP2000 — antes a leitura ignorava as molas ("mola(s) de nó ignorada(s)": o nó ficava sem o
apoio elástico — no pórtico abaixo, um mecanismo) e a temperatura nem era avisada (o modelo abria sem ela).

Pórtico 6 × 4 m (W200X35.9/W200X26.6), combinações C1 = cargas (8 kN/m na viga + 15 kN lateral), C2 = recalque de
10 mm no apoio 2, C3 = temperatura. Valores do SAP2000 26 (instância própria oculta, barras inteiras) em
erro_molas_temperatura_sap.json:
- mola_apoio: apoio 2 com U3 = 5 000 N/mm e R2 = 5·10⁹ N·mm/rad (GDL soltos + mola) — reações (com a força da mola)
  e deslocamentos = SAP2000 em ≤ 10⁻⁴ (relativo ao máximo);
- temperatura: ΔT = 40 °C uniforme na viga (α = 1,17·10⁻⁵ do A36) — = SAP2000 em ≤ 0,1 %;
- mola_ext: mola de extremidade (Partial Fixity M3J = 2·10⁹ N·mm/rad) e recalque de apoio (já lidos; conferidos aqui
  com o OpenSees; o solver interno tem a mola desde a erros-16)."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest

from testes import bateria_sap_modelos as M
from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erro_molas_temperatura_sap.json").read_text(encoding="utf-8"))


def portico():
    from nucleo.conversor_sap import Padrao
    from nucleo.edicao import nos_barras as NB
    m = M._base(0.0)
    M._sec(m, "P", "W200X35.9")
    M._sec(m, "V", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 6000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 4000), NB.adicionar_no(m, 6000, 0, 4000)
    NB.adicionar_barra(m, a, c, "P")
    NB.adicionar_barra(m, b, d, "P")
    v = NB.adicionar_barra(m, c, d, "V")
    m.restricoes[a] = m.restricoes[b] = M.FIXO
    for n in (c, d):
        m.restricoes[n] = (False, True, False, True, False, True)
    p = Padrao("P", 0.0)
    p.barras.append(M._dist(v, 8.0, L=6000.0))
    p.nos.append((c, np.array([15000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    r = Padrao("REC", 0.0)
    r.recalques.append((b, np.array([0.0, 0.0, -10.0, 0, 0, 0])))
    m.padroes["REC"] = r
    m.padroes["TEMP"] = Padrao("TEMP", 0.0)
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    m.combos["C2"] = {"tipo": "Linear Add", "casos": [("REC", 1.0)]}
    m.combos["C3"] = {"tipo": "Linear Add", "casos": [("TEMP", 1.0)]}
    return m, b, v


def _arquivo(nome, pasta) -> Path:
    """O .$2k como o SAP2000 o gravaria (molas e temperatura nas tabelas dele)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, b, v = portico()
    if nome == "mola_apoio":
        m.restricoes[b] = (True, True, False, True, False, True)
        m.molas_no[b] = [0.0, 0.0, 5000.0, 0.0, 5e9, 0.0]
        m.padroes["REC"].recalques.clear()          # recalque pela mola: ainda não (pendente)
    elif nome == "mola_ext":
        m.barras[v]["rel_j"] = ["M3J"]
        m.barras[v]["mola"] = {"M3J": 2e9}
    arq = escrever_s2k(m, pasta / f"{nome}.$2k", limpo=True)
    if nome == "temperatura":
        tab = ('TABLE:  "FRAME LOADS - TEMPERATURE"\n   Frame=3   LoadPat=TEMP   Type=Temperature   Temp=40   '
               'JtPattern=None\n   Frame=3   LoadPat=TEMP   Type=Gradient2   TempGrad2=0   JtPattern=None\n\n')
        arq.write_text(arq.read_text(encoding="utf-8").replace("END TABLE DATA", tab + "END TABLE DATA"),
                       encoding="utf-8")
    return arq


def _of(arq, pasta, combo, motor="interno") -> dict:
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_reacoes
    pj = Projeto.abrir(str(arq), pasta)
    r = pj.rodar(combo, "1a", motor)
    mp, res, nj = pj.mapa(combo), r.final, pj.sap.nome_junta
    return {"reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                        for x in tabela_reacoes(pj.sap, mp, res, combo)},
            "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                       for x in tabela_deslocamentos(pj.sap, mp, res, combo)}, "avisos": pj.sap.avisos}


@pytest.mark.parametrize("nome,combo,motor,tol", [("mola_apoio", "C1", "interno", 1e-4),
                                                   ("temperatura", "C3", "interno", 2e-3)])
def test_igual_ao_sap(tmp_path, nome, combo, motor, tol):
    of = _of(_arquivo(nome, tmp_path), tmp_path / "t", combo, motor)
    sap = SAP[nome][combo]
    assert set(sap["reacoes"]) <= set(of["reacoes"])
    d = diferencas(of, sap)
    assert d and max(v[0] for v in d.values()) <= tol, d


def test_mola_extremidade_e_recalque_com_opensees(tmp_path):
    from nucleo import opensees as O
    if not O.OPENSEES.exists():
        pytest.skip("OpenSees.exe não instalado")
    arq = _arquivo("mola_ext", tmp_path)
    for combo in ("C1", "C2"):
        d = diferencas(_of(arq, tmp_path / combo, combo, "opensees"), SAP["mola_ext"][combo])
        assert max(v[0] for v in d.values()) <= 1e-3, (combo, d)


def test_mola_lida_reacao_e_volta_no_arquivo(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao import nos_barras as NB
    from nucleo.edicao.exportar_sap import escrever_s2k
    arq = _arquivo("mola_apoio", tmp_path)
    m = ler_sap(arq)
    assert m.molas_no == {2: [0.0, 0.0, 5000.0, 0.0, 5e9, 0.0]}
    assert not any("mola" in a for a in m.avisos)
    of = _of(arq, tmp_path / "t", "C1")
    u3 = SAP["mola_apoio"]["C1"]["desloc"]["2"][2]
    assert of["reacoes"]["2"][2] == pytest.approx(-5000.0 * u3 / 1e3, rel=1e-6)       # força da mola na reação
    m2 = ler_sap(escrever_s2k(copy.deepcopy(m), tmp_path / "de_novo.$2k"))           # o arquivo do programa
    assert m2.molas_no == m.molas_no
    NB.remover_no(m2, 2)
    assert m2.molas_no == {}


def test_temperatura_vira_deformacao_e_gradiente_lido(tmp_path):
    """Gradiente nulo (TempGrad2 = 0): lido sem aviso e sem curvatura (erros-16: o gradiente entra na análise —
    test_erro_temperatura_molas_sap)."""
    from nucleo.conversor_sap import ler_sap
    m = ler_sap(_arquivo("temperatura", tmp_path))
    assert m.padroes["TEMP"].deformacoes == [(3, pytest.approx(1.17e-5 * 40))]
    assert m.padroes["TEMP"].curvaturas == [] and not any("gradiente" in a for a in m.avisos)
