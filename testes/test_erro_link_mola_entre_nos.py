"""Erros-25: link de comprimento nulo com mola (rigidez finita) entre dois nós livres — antes virava rígido (aviso
"rigidez finita tratada como rígida", limitação de nucleo/links_mola); agora é mola acoplada entre os dois nós
(nucleo/molas_par), nos eixos locais do link com o ângulo, GDL fixo por penalidade e livre solto. Comparado com o
SAP2000 26 (link criado pela OAPI no modelo exportado sem ele): reações, deslocamentos e esforços iguais.
Modelo testes/bateria_sap_erros25.link_mola; valores em erros25_sap.json "link_mola"."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros25_sap.json").read_text(encoding="utf-8"))["link_mola"]


def _of(m):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        of = resultados_of(escrever_s2k(m, Path(t) / "m.$2k", limpo=True), t, so=["C1"])
    return {k: {n.split("|")[-1]: v for n, v in of[k].items()} for k in ("reacoes", "desloc", "pontas")}


def test_link_mola_entre_nos_igual_ao_sap():
    from testes.bateria_sap_erros25 import link_mola
    d = diferencas(_of(link_mola()), SAP)
    assert d and max(v for v, _ in d.values()) < 1e-3, d


def test_flambagem_com_link_mola(tmp_path):
    """SAP2000 26: λ 15,2385; 16,8457; 48,6804. Erros-26 (P-Δ do link, nucleo/links_pdelta): o 1º modo, do conjunto
    com as 6 rigidezes finitas e ângulo de 30°, bate (era 15,7592, +3,4 %); o 2º, do conjunto com U1 FIXO, sai 16,3381
    (−3,0 %) — o SAP2000 tira o P-Δ do link com U1 fixo mas não com U1 rígido de mola (decisão física,
    test_erro_link_pdelta)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros25 import link_mola
    pj = Projeto.abrir(escrever_s2k(link_mola(), tmp_path / "m.$2k", limpo=True), tmp_path / "p")
    lam = [float(x) for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    assert [lam[0], lam[2]] == pytest.approx([SAP["lambda_sap"][0], SAP["lambda_sap"][2]], rel=1e-5)
    assert lam[1] == pytest.approx(16.3381, rel=1e-4) and lam[1] < SAP["lambda_sap"][1]      # U1 fixo (docstring)


def test_link_mola_sem_aviso_de_rigido_e_matriz_da_mola():
    from nucleo.sap.mastan import montar_mastan
    from testes.bateria_sap_erros25 import K_LINK, link_mola
    m = link_mola()
    mod, mapa = montar_mastan(m, "C1")
    assert not any("tratada como rígida" in a for a in mapa["avisos"])
    pares = [(a, b, np.array(M).reshape(6, 6), p) for a, b, M, p in mod.molas_par]
    k1 = [M for a, b, M, p in pares if not p and a == mapa["juntas"][2]][0]
    # eixos do link de comprimento nulo: 1 = +Z (malha Y), 2 e 3 girados de 30° em torno dele (traço = Σk)
    assert abs(np.trace(k1[:3, :3]) - sum(K_LINK[:3])) < 1e-6
    assert abs(k1[1, 1] - K_LINK[0]) < 1e-9


def test_link_mola_outros_motores_passam_ao_interno():
    from nucleo.opensees_cisalhamento import motor_para
    from nucleo.sap.mastan import montar_mastan
    from testes.bateria_sap_erros25 import link_mola
    mod, _ = montar_mastan(link_mola(), "C1")
    motor, avisos = motor_para(mod, "opensees")
    assert motor == "interno" and avisos
