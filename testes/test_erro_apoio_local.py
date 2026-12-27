"""Erros-25: eixos locais de nó (JOINT LOCAL AXES do SAP2000) — apoio inclinado e carga nodal em CoordSys=Local.
Antes a leitura avisava "eixos locais de nó ignorados" e lia apoios e cargas nos eixos globais: o apoio inclinado
prendia as direções erradas e a carga local entrava sem giro. Agora (nucleo/apoio_local) o apoio prende as direções
locais (nó auxiliar + penalidade, nucleo/molas_par), a carga Local é girada para os globais e as tabelas de reações e
deslocamentos do nó saem nos eixos dele, como no SAP2000 26 (eixos, restrições e cargas locais criados pela OAPI no
modelo exportado sem eles). Modelo testes/bateria_sap_erros25.apoio_local; valores em erros25_sap.json."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros25_sap.json").read_text(encoding="utf-8"))["apoio_local"]


def test_apoio_local_e_carga_local_iguais_ao_sap():
    from testes.bateria_sap_erros25 import s2k_apoio_local
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        of = resultados_of(s2k_apoio_local(t), t, so=["C1"])
    fix = {k: {n.split("|")[-1]: v for n, v in of[k].items()} for k in ("reacoes", "desloc", "pontas")}
    d = diferencas(fix, {k: SAP[k] for k in ("reacoes", "desloc", "pontas")})
    assert d and max(v for v, _ in d.values()) < 1e-3, d
    assert abs(fix["desloc"]["1"][1]) > 100 and abs(fix["desloc"]["1"][0]) < 1e-6   # desliza só no U2 local


def test_flambagem_com_apoio_local_igual_ao_sap(tmp_path):
    """λ positivos do SAP2000 26 (ele também dá os negativos, que o programa não lista)."""
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros25 import s2k_apoio_local
    pj = Projeto.abrir(s2k_apoio_local(tmp_path), tmp_path / "p")
    lam = [float(x) for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    assert lam == pytest.approx([x for x in SAP["lambda_sap"] if x > 0][:3], rel=1e-5)


def test_matriz_dos_eixos_igual_a_do_sap():
    from nucleo.apoio_local import matriz
    from testes.bateria_sap_erros25 import EIXOS
    for j, (a, b, c) in EIXOS.items():
        assert matriz(a, b, c).ravel() == pytest.approx(SAP["matriz_no"][str(j)], abs=1e-9)


def test_leitura_sem_aviso_e_ida_e_volta_do_s2k():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros25 import EIXOS, s2k_apoio_local
    with tempfile.TemporaryDirectory() as t:
        m = ler_sap(s2k_apoio_local(t))
        assert not any("eixos locais de nó ignorados" in a or "lida como global" in a for a in m.avisos)
        assert m.eixos_no == EIXOS
        F4 = dict(m.padroes["P"].nos)[4]
        assert F4[:2] == pytest.approx([5000 / np.sqrt(2)] * 2) and F4[5] == pytest.approx(1e6)
        n = ler_sap(escrever_s2k(m, Path(t) / "volta.$2k", limpo=True))
    assert n.eixos_no == EIXOS
    ida, volta = (np.array([np.r_[j, v] for j, v in sorted(x.padroes["P"].nos, key=lambda t: t[0])]) for x in (m, n))
    assert np.allclose(ida, volta)


def test_apoio_local_outros_motores_passam_ao_interno():
    from nucleo.opensees_cisalhamento import motor_para
    from nucleo.sap.mastan import montar_mastan
    from testes.bateria_sap_erros25 import apoio_local
    mod, mapa = montar_mastan(apoio_local(), "C1")
    assert len(mapa["apoio_local"]) == 2                        # bases 1 e 3 (o topo 4 não tem apoio)
    assert motor_para(mod, "opensees")[0] == "interno"
