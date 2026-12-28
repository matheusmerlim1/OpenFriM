"""Erros-33: tabelas de carga do SAP2000 que a leitura do .$2k não usava ficavam de fora SEM aviso (nucleo/sap/
cargas_extra_sap). Carga de gravidade (FrameObj/AreaObj.SetLoadGravity: o peso próprio × MultiplierX/Y/Z no padrão)
agora entra: barra → distribuída γ·A·WMod·|m|, casca → uniforme γ·t·|m|, na direção do vetor. Temperatura de área e
modificadores de área (a casca do programa não tem) e qualquer outra "… LOADS - …" não lida: aviso.

SAP2000 26 (testes/bateria_sap_erros33, casos grav e gravh; as tabelas como o SAP2000 as grava, lidas pela OAPI, vão
no .$2k que o programa abre):
- grav (verticais: 2 vigas × 1 e × 1,5, chapa × 2): reações e V2 das vigas iguais (< 4e-7 e 2e-4); os M3 das pontas
  são resíduo de ~0,005 kN·m nos cantos rotulados (11 % do maior, 0,001 kN·m) — casca × viga no canto, como na laje1;
- gravh (também X numa viga, Y noutra, X na chapa): as resultantes F1, F2, F3 iguais (< 2e-6 kN) e, desde erros-34
  (membrana com o giro normal do SAP2000, nucleo/casca_giro), também a repartição da carga NO PLANO da chapa
  (F1/F2 de cada apoio < 1e-4 do maior; antes 2,5 % / 5,6 % com a mola relativa de erros-33, 1,7/1,9 % com a mola
  ao chão)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from testes.bateria_sap_erros33 import s2k
from testes.bateria_sap_util import diferencas
from testes.test_erro_casca_terceiros import _abrir

SAP = json.loads(Path(__file__).with_name("erros33_sap.json").read_text(encoding="utf-8"))


def _tabelas_txt(tabs: dict) -> str:
    def val(k, v):
        if k in ("Area", "Frame"):
            return str(int(v))
        return f'"{v}"' if " " in str(v) else str(v)
    return "".join(f'TABLE:  "{n}"\n' + "".join("   " + "   ".join(f"{k}={val(k, v)}" for k, v in r.items()) + "\n"
                                                for r in rows) + "\n" for n, rows in tabs.items())


def _com(caso, pasta, tabs: dict):
    arq = s2k(caso, pasta)
    txt = arq.read_text(encoding="utf-8")
    arq.write_text(txt.replace('TABLE:  "COMBINATION DEFINITIONS"', _tabelas_txt(tabs) + 'TABLE:  "COMBINATION '
                                                                                        'DEFINITIONS"'),
                   encoding="utf-8")
    return _abrir(arq, Path(pasta) / "p")


def test_gravidade_vertical_igual_ao_sap(tmp_path):
    m, of = _com("grav", tmp_path, SAP["grav"]["grav_tab"])
    assert not m.avisos
    d = {k: v for k, (v, _) in diferencas(of, SAP["grav"]).items()}
    assert d["reacoes.F3"] < 1e-6 and d["pontas.V2"] < 3e-4 and d["desloc.R2"] < 1e-3
    assert max(abs(a - b) for f, v in SAP["grav"]["pontas"].items() for e in (0, 1)
               for a, b in zip(of["pontas"][f][e], v[e])) < 2e-3          # kN e kN·m (M3 de canto ~0,001)


def test_gravidade_horizontal_resultantes_iguais(tmp_path):
    m, of = _com("gravh", tmp_path, SAP["gravh"]["grav_tab"])
    for i in range(3):
        assert sum(v[i] for v in of["reacoes"].values()) == pytest.approx(
            sum(v[i] for v in SAP["gravh"]["reacoes"].values()), abs=2e-5)
    d = {k: v for k, (v, _) in diferencas(of, SAP["gravh"]).items()}
    # erros-34: membrana com o giro normal do SAP2000 (test_erro_giro_sap) — num elemento só a repartição F1/F2 era
    # 2,5/5,6 % com a mola relativa de erros-33 (1,7/1,9 % com a mola ao chão)
    assert d["reacoes.F3"] < 1e-6 and d["reacoes.F1"] < 1e-4 and d["reacoes.F2"] < 1e-4   # antes 0,025 / 0,056


def test_sem_gravidade_a_carga_nao_existia(tmp_path):
    """Sem as tabelas (o que o programa lia antes): só as reações nulas."""
    m, of = _abrir(s2k("grav", tmp_path), tmp_path / "p")
    assert max(abs(v[2]) for v in of["reacoes"].values()) < 1e-9


def test_avisos_das_tabelas_que_o_programa_nao_tem(tmp_path):
    tabs = {"AREA LOADS - TEMPERATURE": [{"Area": 1, "LoadPat": "DEAD", "Type": "Temperature", "Temp": 20.0,
                                          "JtPattern": "None"}],
            "AREA STIFFNESS MODIFIERS": [{"Area": 1, "f11": 0.5, "f22": 1, "f12": 1, "m11": 0.7, "m22": 1, "m12": 1,
                                          "v13": 1, "v23": 1, "MassMod": 1, "WeightMod": 1}],
            "AREA LOADS - SURFACE PRESSURE": [{"Area": 1, "LoadPat": "DEAD", "Face": "Top", "Pressure": 0.001,
                                               "JtPattern": "None"}],
            "AREA LOADS - ROTATE": [{"Area": 1, "LoadPat": "DEAD", "AngVel": 1.0}]}
    m, _ = _com("grav", tmp_path, tabs)
    av = " | ".join(m.avisos)
    assert "modificadores" in av and "AREA LOADS - ROTATE" in av
    assert "SURFACE PRESSURE" not in av                # erros-39: lida (testes/test_erro_pressao_area_sap)
    assert "temperatura" not in av                     # erros-35: lida (testes/test_erro_temp_area_sap)
