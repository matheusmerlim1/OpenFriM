"""Erros-26: carga nodal em sistema de coordenadas nomeado (COORDINATE SYSTEMS do SAP2000). Antes era lida como
global, com aviso ("carga nodal em sistema CSA lida como global"). Agora (nucleo/sistemas_coord) força e momento giram
do sistema para os globais com Rz·Ry·Rx (AboutZ, AboutY, AboutX), a matriz do CoordSys.GetTransformationMatrix do
SAP2000 26. Comparado com o SAP2000 26 (sistemas e cargas criados pela OAPI): reações, deslocamentos e esforços iguais.
Modelo testes/bateria_sap_erros26.carga_sistema; valores em erros26_sap.json "carga_sistema"."""
import json
import tempfile
from pathlib import Path

import numpy as np

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros26_sap.json").read_text(encoding="utf-8"))["carga_sistema"]


def test_matriz_igual_a_do_sap():
    from nucleo.sistemas_coord import matriz
    from testes.bateria_sap_erros26 import SISTEMAS
    for nome, v in SISTEMAS.items():
        assert np.allclose(matriz(*v[3:]), np.array(SAP["matriz_cs"][nome]).reshape(3, 3), atol=1e-7)


def test_carga_em_sistema_nomeado_igual_ao_sap():
    from testes.bateria_sap_erros26 import s2k_carga_sistema
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        of = resultados_of(s2k_carga_sistema(t), t, so=["C1"])
    of = {k: {n.split("|")[-1]: v for n, v in of[k].items()} for k in ("reacoes", "desloc", "pontas")}
    d = diferencas(of, SAP)
    assert d and max(v for v, _ in d.values()) < 1e-3, d       # SAP2000 com 6 casas nas rotações


def test_leitura_sem_aviso_e_carga_girada(tmp_path):
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros26 import carga_sistema, s2k_carga_sistema
    m = ler_sap(s2k_carga_sistema(tmp_path))
    assert not [a for a in m.avisos if "lida como global" in a], m.avisos
    ref = carga_sistema(True).padroes["P"].nos
    lido = m.padroes["P"].nos
    assert len(lido) == len(ref) and all(j == k and np.allclose(F, G) for (j, F), (k, G) in zip(lido, ref))


def test_sistema_desconhecido_continua_com_aviso(tmp_path):
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros26 import s2k_carga_sistema
    p = Path(s2k_carga_sistema(tmp_path))
    p.write_text(p.read_text(encoding="utf-8").replace("CoordSys=CSB", "CoordSys=CSX"), encoding="utf-8")
    assert any("CSX" in a for a in ler_sap(str(p)).avisos)
