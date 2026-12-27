"""Erros-27: carga de barra (distribuída e concentrada) em sistema de coordenadas nomeado — era lida como global,
com aviso ("carga em sistema de coordenadas … lida como global"). Agora (nucleo/sap/conferencia._direcao com os
sistemas de nucleo/sistemas_coord, como a carga nodal do erros-26) Dir X/Y/Z e X/Y/Z Proj do sistema giram para os
globais; Gravity continua −Z global. × SAP2000 26 (sistemas e cargas de barra criados pela OAPI —
FrameObj.SetLoadDistributed/SetLoadPoint no runner): reações, deslocamentos e esforços iguais. Modelo
testes/bateria_sap_erros27.s2k_carga_barra_sistema; valores em erros27_sap.json "carga_barra_cs"."""
import json
from pathlib import Path

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros27_sap.json").read_text(encoding="utf-8"))["carga_barra_cs"]


def test_carga_barra_em_sistema_igual_ao_sap(tmp_path):
    from testes.bateria_sap_erros27 import s2k_carga_barra_sistema
    from testes.usuarios.sap_comparar import resultados_of
    of = resultados_of(s2k_carga_barra_sistema(tmp_path), tmp_path, so=["C1"])
    of = {k: {n.split("|")[-1]: v for n, v in of[k].items()} for k in ("reacoes", "desloc", "pontas")}
    d = diferencas(of, SAP)
    assert d and max(v for v, _ in d.values()) < 1e-3, d               # SAP2000 com 6 casas nas rotações
    assert max(v for k, (v, _) in d.items() if not k.startswith("desloc.R")) < 1e-5, d


def test_sem_aviso_e_gravidade_global(tmp_path):
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros27 import s2k_carga_barra_sistema
    p = Path(s2k_carga_barra_sistema(tmp_path))
    m = ler_sap(str(p))
    assert not any("lida como global" in a for a in m.avisos), m.avisos
    txt = p.read_text(encoding="utf-8").replace("Dir=Z   DistType=RelDist   RelDist=0.4",
                                                "Dir=Gravity   DistType=RelDist   RelDist=0.4", 1)
    p.write_text(txt, encoding="utf-8")
    c = [c for c in ler_sap(str(p)).padroes["P"].pontos if c.P == 8000.0][0]
    assert list(c.direcao) == [0.0, 0.0, -1.0]


def test_sistema_sem_definicao_continua_com_aviso(tmp_path):
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros27 import s2k_carga_barra_sistema
    p = Path(s2k_carga_barra_sistema(tmp_path))
    p.write_text(p.read_text(encoding="utf-8").replace("CoordSys=CSB   Type=Force   Dir=X",
                                                       "CoordSys=CSZ   Type=Force   Dir=X", 1), encoding="utf-8")
    assert any("CSZ lida como global" in a for a in ler_sap(str(p)).avisos)
