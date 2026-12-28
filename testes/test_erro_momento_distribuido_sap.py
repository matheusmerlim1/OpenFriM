"""Erros-38: momento DISTRIBUÍDO em barra "de verdade", como o SAP2000 (nucleo/sap/momento_distribuido).

Antes (erros-37) a flexão virava forças de mesmo trabalho em v' (= giro + distorção por cortante) e a torção momentos
em pedaços: com a deformação por cortante as reações e P ficavam 0,2 % fora, o V2/V3 dentro do trecho difería pelo
próprio m(x) (135 % / 202 % nas estações) e a torção tinha degraus; havia aviso na leitura. Agora o momento todo
vai em momentos concentrados de pedaços de 100 mm (agem no giro) e as estações recebem ΔM = Σ pedaços à direita −
∫ m — × SAP2000 26 (testes/bateria_sap_erros38 "mdist", ELEMENT FORCES - FRAMES em todas as estações):
P, V2, V3, T, M2, M3 a 2e-5 do maior valor. O .$2k gravado leva o momento distribuído (Type=Moment)."""
import json
import tempfile
from pathlib import Path

import numpy as np

SAP = json.loads(Path(__file__).with_name("erros38_sap.json").read_text(encoding="utf-8"))["mdist"]
C = ("P", "V2", "V3", "T", "M2", "M3")


def _tabela(pj, motor="interno"):
    from nucleo.saida_sap import tabela_esforcos
    r = pj.rodar("C1", "1a", motor)
    nb = pj.sap.nome_barra
    return [(f"{float(nb(x['Frame'])):g}", float(x["Station"]), np.array([float(x[k]) for k in C]))
            for x in tabela_esforcos(pj.sap, pj.mapa("C1"), r.final, "C1")]


def _pior(of) -> np.ndarray:
    esc = np.array([1e3] * 3 + [1e6] * 3)
    ref = np.abs(np.array([[x[k] for k in C] for x in SAP["forcas"]])).max(axis=0) / esc
    pior = np.zeros(6)
    for x in SAP["forcas"]:
        sv = np.array([x[k] for k in C]) / esc
        cand = [v for f, s, v in of if f == f"{float(x['Frame']):g}" and abs(s - float(x["Station"])) < 1e-3]
        assert cand, x
        pior = np.maximum(pior, min((np.abs(v - sv) for v in cand), key=lambda a: a.max()) / ref)
    return pior


def _projeto(t):
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros37 import momento_s2k
    return Projeto.abrir(str(momento_s2k(t, SAP)), Path(t) / "of")


def test_estacoes_iguais_as_do_sap2000():
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t)
        assert not pj.sap.avisos
        assert _pior(_tabela(pj)).max() < 1e-4


def test_montagem_completa_igual_a_malha_leve():
    """OpenSees (montagem completa, montar_mastan) = interno na malha leve: o mesmo mapa["momento_dist"]."""
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t)
        a, b = _tabela(pj), _tabela(pj, "opensees")
    assert max(np.abs(x[2] - y[2]).max() for x, y in zip(a, b)) < 1e-6


def test_grava_o_momento_distribuido_e_rele_igual():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.projeto import Projeto
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t)
        arq = escrever_s2k(pj.sap, Path(t) / "de_novo.$2k", limpo=True)
        T = ler_tabelas(arq)
        assert not T.get("FRAME LOADS - POINT")                         # os pedaços não vão como momentos
        assert {r["Type"] for r in T["FRAME LOADS - DISTRIBUTED"]} == {"Moment"}
        a = _tabela(pj)
        b = _tabela(Projeto.abrir(str(arq), Path(t) / "of2"))
    assert max(np.abs(x[2] - y[2]).max() for x, y in zip(a, b)) < 1e-9


def test_barra_partida_fica_com_os_momentos_concentrados():
    """Edição depois da leitura (partir a barra): o registro deixa de valer — a análise segue com os pedaços
    (momentos concentrados, ainda nos nós certos) e o .$2k leva os momentos concentrados."""
    from nucleo.edicao import nos_barras as NB
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.sap.mastan_cargas import cargas_da_combinacao
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t)
        f = [k for k in pj.sap.barras if f"{float(pj.sap.nome_barra(k)):g}" == "2"][0]
        NB.dividir_barra(pj.sap, f, 2)
        assert not cargas_da_combinacao(pj.sap, [("P", 1.0)])["momentos_dist"].get(f)
        T = ler_tabelas(escrever_s2k(pj.sap, Path(t) / "partida.$2k", limpo=True))
    assert any(r["Type"] == "Moment" for r in T.get("FRAME LOADS - POINT") or [])
