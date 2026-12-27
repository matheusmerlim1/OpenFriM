"""Erros-33: áreas de casca de um .$2k do SAP2000 SEM as tabelas próprias do programa (o de terceiros — e o próprio
arquivo "limpo" que o programa grava para o SAP2000, aberto de novo) entravam só como peso repartido às barras das
bordas: a rigidez da chapa sumia e a carga uniforme ia para as barras ou para os nós dos cantos. Placa 1 × 1 m em
8 × 8 áreas apoiada nas bordas (erros-15): flecha 0 contra −2,217 mm do SAP2000. Agora nucleo/sap/areas_terceiros
lê Shell-Thin/Thick, Plate-Thin/Thick e Membrane como áreas do programa (material, espessura, cargas uniformes
na casca, peso próprio γ·t pela análise; área sem malha no arquivo = 1 elemento, como no SAP2000).

SAP2000 26 (testes/bateria_sap_erros33, erros33_sap.json; o .$2k limpo é o que o SAP2000 rodou):
- laje1 (chapa de 6 × 4 m numa área só, vigas W200X35.9 nas bordas, q + peso próprio): reações e esforços das vigas
  iguais (< 3e-6; o SAP2000 também analisa a área como um elemento, ligado só nos cantos), rotações 0,34 %;
- laje12 (a chapa em 12 × 8 áreas): flecha 0,30 %, reações exatas; V2/M3 das vigas junto aos cantos até 66 %/10 %
  do maior — força de canto da placa (Mindlin MITC4 × Shell-Thick do SAP2000), a mesma do programa com o arquivo
  próprio (diferença de formulação registrada no erros-15, não de leitura);
- placa8 (Shell-Thin, só q): flecha 0,37 %, reações de borda 3,2 % do maior (o programa só tem a casca espessa);
- laje1m (a área única com malha automática 12 × 8 no SAP2000; a AREA AUTO MESH ASSIGNMENTS como o SAP2000 a grava,
  "Number of Elements" Number1/Number2, vira o tamanho de 500 mm): os mesmos números da laje12 (no SAP2000 e no
  programa); só a pior diferença relativa de M3 sobe (3,8 do maior) porque aqui as vigas são inteiras e o maior M3
  das pontas é o do canto (1,26 kN·m no SAP2000, 6,04 no programa) — a mesma força de canto da placa;
- utf1 (Uniform to Frame Two way na área de casca): o SAP2000 põe a carga nas vigas das bordas (trapézio, 40 kN na
  de 6 m), a casca só dá rigidez — igual (< 1e-7).
- laje1g (a área única com a malha de 500 mm do programa): o .$2k não dizia a malha e o SAP2000 analisava a chapa
  como UM elemento — flecha −0,875 mm (a da laje1) contra −545 mm do programa. Agora o exportador grava a AREA AUTO
  MESH ASSIGNMENTS (Maximum Size = malha da área) e o SAP2000 dá a laje1m (−545,48 mm), igual ao programa.
O teste segura: arquivo limpo = arquivo próprio (mesmos números) e essas diferenças com o SAP2000 (+ folga)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_erros33 import modelo, s2k
from testes.bateria_sap_util import diferencas, resultados_of

SAP = json.loads(Path(__file__).with_name("erros33_sap.json").read_text(encoding="utf-8"))
TOL = {"laje1": {"reacoes.F3": 1e-5, "desloc.R1": 4e-3, "desloc.R2": 1.5e-3, "pontas.V2": 1e-5, "pontas.M3": 1e-5},
       "laje12": {"reacoes.F3": 1e-6, "desloc.U3": 3.5e-3, "desloc.R1": 5.5e-3, "desloc.R2": 3.5e-3,
                  "pontas.V2": 0.66, "pontas.T": 6e-3, "pontas.M3": 0.1},
       # erros-35: Shell-Thin com a placa DKQ do SAP2000 (nucleo/casca_dkq) — antes MITC4: 3,2 % / 0,37 % / 0,87 %
       "placa8": {"reacoes.F3": 1e-4, "desloc.U3": 1e-5, "desloc.R1": 5e-4, "desloc.R2": 5e-4},
       "laje1m": {"reacoes.F3": 1e-6, "desloc.R1": 3e-3, "desloc.R2": 1e-3, "pontas.V2": 0.66, "pontas.T": 6e-3,
                  "pontas.M3": 3.9},
       "laje1g": {"reacoes.F3": 1e-6, "desloc.R1": 3e-3, "desloc.R2": 1e-3, "pontas.V2": 0.66, "pontas.T": 6e-3,
                  "pontas.M3": 3.9},
       "utf1": {"reacoes.F3": 1e-7, "desloc.R1": 1e-3, "desloc.R2": 1e-3, "pontas.V2": 1e-7, "pontas.M3": 1e-6}}


def _limpo(m, pasta):
    from testes.test_erro_link_pdelta_2a import _of
    return _of(m, pasta, "1a")


@pytest.mark.parametrize("caso", ["laje1", "laje12", "placa8", "laje1g"])
def test_arquivo_limpo_igual_ao_proprio_e_perto_do_sap(tmp_path, caso):
    a, b = _limpo(modelo(caso), tmp_path / "l"), resultados_of(modelo(caso), tmp_path / "p")
    for k in ("reacoes", "desloc"):
        for n, v in b[k].items():
            assert a[k][n] == pytest.approx(v, rel=1e-8, abs=1e-9), (k, n)
    d = diferencas(a, SAP[caso])
    assert set(d) == set(TOL[caso])
    for k, (v, onde) in d.items():
        assert v <= TOL[caso][k], (k, v, onde)


def _abrir(arq, pasta):
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(arq), pasta)
    r = pj.rodar("C1", "1a", "interno")
    mp, res, nj = pj.mapa("C1"), r.final, pj.sap.nome_junta
    out = {"reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                       for x in tabela_reacoes(pj.sap, mp, res, "C1")},
           "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                      for x in tabela_deslocamentos(pj.sap, mp, res, "C1")}, "pontas": {}}
    for x in tabela_esforcos(pj.sap, mp, res, "C1"):
        v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        out["pontas"].setdefault(pj.sap.nome_barra(x["Frame"]), [v, v])[1] = v
    return pj.sap, out


def test_malha_automatica_da_area_como_o_sap(tmp_path):
    arq = s2k("laje1m", tmp_path)
    def val(k, v):
        return "1" if k == "Area" else (f'"{v}"' if " " in str(v) else str(v))
    tab = "".join("   " + "   ".join(f"{k}={val(k, v)}" for k, v in r.items()) + "\n"
                  for r in SAP["laje1m"]["malha_tab"])
    cargas = 'TABLE:  "AREA LOADS - UNIFORM"'
    arq.write_text(arq.read_text(encoding="utf-8").replace(
        cargas, f'TABLE:  "AREA AUTO MESH ASSIGNMENTS"\n{tab}\n{cargas}'), encoding="utf-8")
    m, of = _abrir(arq, tmp_path / "p")
    assert m.areas[1]["malha"] == pytest.approx(500.0) and not m.avisos
    d = diferencas(of, SAP["laje1m"])
    assert {k: v for k, (v, _) in d.items() if v > TOL["laje1m"][k]} == {}


def test_exportador_grava_a_malha_da_area(tmp_path):
    from nucleo.leitor_s2k import ler_tabelas
    T = ler_tabelas(s2k("laje1g", tmp_path))
    assert [(r["Area"], r["MeshType"], r["Max1"], r["Max2"]) for r in T["AREA AUTO MESH ASSIGNMENTS"]] == \
        [(1, "Maximum Size", 500, 500)]


def test_uniform_to_frame_na_casca_vai_as_barras(tmp_path):
    m, of = _abrir(s2k("utf1", tmp_path), tmp_path / "p")
    assert m.secoes_area["CH"]["tipo"] == "casca" and not m.avisos
    d = diferencas(of, SAP["utf1"])
    assert {k: v for k, (v, _) in d.items() if v > TOL["utf1"][k]} == {}


def _tabelas(tipo="Shell-Thick", extra=None):
    T = {"JOINT COORDINATES": [{"Joint": str(i + 1), "XorR": x, "Y": y, "Z": 0.0}
                               for i, (x, y) in enumerate([(0, 0), (2000, 0), (2000, 1000), (0, 1000)])],
         "CONNECTIVITY - AREA": [{"Area": "A1", "NumJoints": 4, "Joint1": "1", "Joint2": "2", "Joint3": "3",
                                  "Joint4": "4"}],
         "AREA SECTION PROPERTIES": [{"Section": "S", "Material": "A36", "AreaType": "Shell", "Type": tipo,
                                      "Thickness": 12.0, "BendThick": 12.0, **(extra or {})}],
         "AREA SECTION ASSIGNMENTS": [{"Area": "A1", "Section": "S", "MatProp": "Default"}],
         "AREA LOADS - UNIFORM": [{"Area": "A1", "LoadPat": "DEAD", "CoordSys": "GLOBAL", "Dir": "Grav Proj",
                                   "UnifLoad": 0.002}]}
    return T


def _ler(T):
    from nucleo import modelador as MD
    from nucleo.sap.areas_sap import nos_das_areas
    from nucleo.sap.areas_terceiros import separar
    m, avisos = MD.novo_modelo(), []
    for r in T["JOINT COORDINATES"]:
        m.juntas[int(r["Joint"])] = np.array([r["XorR"], r["Y"], r["Z"]], float)
    resto = separar(m, T, nos_das_areas(T), lambda j: int(j), 1.0, 1.0, avisos.append)
    return m, resto, avisos


@pytest.mark.parametrize("tipo,esperado", [("Shell-Thin", "casca"), ("Shell-Thick", "casca"), ("Plate-Thin", "placa"),
                                           ("Plate-Thick", "placa"), ("Membrane", "membrana")])
def test_tipos_da_secao(tipo, esperado):
    m, resto, avisos = _ler(_tabelas(tipo))
    (k, a), = m.areas.items()
    s = m.secoes_area[a["secao"]]
    assert (s["tipo"], s["sap_tipo"], s["espessura"]) == (esperado, tipo, 12.0)
    assert a["malha"] > 2236.0                              # sem malha no arquivo: um elemento (diagonal 2 236 mm)
    (c,), = [m.padroes["DEAD"].areas]
    assert c.area == k and c.q == pytest.approx(0.002) and list(c.direcao) == [0, 0, -1]
    assert resto["AREA SECTION ASSIGNMENTS"] == [] and resto["AREA LOADS - UNIFORM"] == [] and not avisos


def test_fora_do_que_o_programa_analisa_fica_no_caminho_antigo():
    m, resto, avisos = _ler(_tabelas("Shell-Layered"))
    assert not m.areas and resto["AREA SECTION ASSIGNMENTS"] and any("Shell-Layered" in t for t in avisos)
    m, _, avisos = _ler(_tabelas(extra={"F11Mod": 0.5}))
    assert m.areas and any("modificadores" in t for t in avisos)


def test_malha_automatica_do_arquivo():
    T = _tabelas()
    T["AREA AUTO MESH ASSIGNMENTS"] = [{"Area": "A1", "MeshType": "Maximum Size", "Max1": 300, "Max2": 250}]
    m, _, avisos = _ler(T)
    assert m.areas[1]["malha"] == pytest.approx(250.0) and any("menor" in t for t in avisos)
    T["AREA AUTO MESH ASSIGNMENTS"] = [{"Area": "A1", "MeshType": "General", "GenMaxSize": 1200}]
    assert _ler(T)[0].areas[1]["malha"] == pytest.approx(1200.0)
    T["AREA AUTO MESH ASSIGNMENTS"] = [{"Area": "A1", "MeshType": "Cookie Cut"}]
    m, _, avisos = _ler(T)
    assert "malha" not in m.areas[1] and any("malha geral" in t for t in avisos)
