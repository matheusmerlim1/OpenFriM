"""Erros-10 (25/dez): dupla cantoneira (2L) de cabeça para baixo em relação ao SAP2000 — contra a segurança.

O SAP2000 desenha a Double Angle com as abas horizontais EM CIMA (+2) e o programa as punha embaixo: no mesmo .$2k a
F9 (abas verticais comprimidas × tracionadas) saía trocada pelo sinal de M3 e a razão ficava até 35 % ABAIXO da do
SAP2000 (treliça de 2L da bateria erros-8). Além disso, comparando o detalhe PMM do SAP2000 26 (instância própria e
oculta, valores em erro_2l_como_sap.json):
- abas verticais comprimidas: F9.2(b)(2) — F10-2/F10-3 com o Mcr de B < 0 (o programa usava 1,5·My) e interação
  H2-1 (soma das razões; o programa usava H1-1);
- compressão: E4 da 360-16 (Fe pela E4-6 com Fez = (π²ECw/Lcz² + GJ)/(Ag·ro²), depois a curva da E3) — o programa
  usava a E4-2 da 360-10 (Fcry/Fcrz) e Cw = 0;
- J = 2 × o J de Roark da cantoneira (6 721,5 × 6 541,5) e Cw = 2·t³/36·(b'³ + d'³) (1,36·10⁶ × 0).
Arquivo gravado antes (abas embaixo, erro_2l_antiga.$2k) é virado na leitura sem mudar a peça no espaço."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo import trelica_perfis as TP
from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes import bateria_sap_util as BU
from testes.bateria_sap_modelos import _base, _combo

AQUI = Path(__file__).parent
SAP = json.loads((AQUI / "erro_2l_como_sap.json").read_text(encoding="utf-8"))
PERFIS = (("BS", '2L 2"x3/16"+8'), ("AL", '2L 1.1/2"x1/8"+8'))


def sondas():
    """Balanços de 2L com P e M3 constantes de cada sinal (o mesmo modelo que foi ao SAP2000)."""
    m = _base(0.0)
    for k, nome in PERFIS:
        m.secoes[k] = dict(TP.secao_parametrica(nome, "A36"), SectionName=k)
    p, y = Padrao("P", 0.0), 0.0
    for sec, P, M, L in (("BS", 20e3, 1.5e6, 1000), ("AL", 8e3, 3e5, 700)):
        for sp, sm in ((0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            a, b = NB.adicionar_no(m, 0, y, 0), NB.adicionar_no(m, L, y, 0)
            NB.adicionar_barra(m, a, b, sec)
            m.restricoes[a] = (True,) * 6
            m.restricoes[b] = (False, True, False, True, False, True)
            p.nos.append((b, np.array([sp * P, 0, 0, 0, sm * M, 0])))
            y += 1000.0
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


@pytest.mark.parametrize("k,nome", PERFIS)
def test_secao_como_o_sap2000(k, nome):
    s = TP.secao_parametrica(nome, "A36")
    for c in ("Area", "TorsConst", "I22", "I33", "Z33"):
        assert s[c] == pytest.approx(SAP["secoes"][k][c], rel=1e-6), c
    assert min(s["S33Top"], s["S33Bot"]) == pytest.approx(SAP["secoes"][k]["S33"], rel=1e-6)
    assert s["CGOffset2"] > 0 and s["S33Top"] > s["S33Bot"]            # abas horizontais em cima (+2)
    t, b = s["tf"], (s["t2"] - s["dis"]) / 2
    assert s["Cw"] == pytest.approx(2 * t ** 3 / 36 * 2 * (b - t / 2) ** 3)
    cont = np.vstack(s["Contorno"])
    assert np.sum(np.isclose(cont[:, 1], s["t3"] / 2)) == 4               # os 4 cantos das abas horizontais no topo


def test_razoes_dos_balancos_iguais_ao_sap2000(tmp_path):
    """M3 < 0 (pontas das abas verticais comprimidas): F10-2 e H2-1; M3 > 0: F9-2 e H1-1b — com P de tração,
    compressão e nulo; razões, equação e resistências iguais às do SAP2000."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(sondas(), tmp_path / "s.$2k"), tmp_path / "t")
    res = pj.verificar_aisc("1a", combos=["C1"])
    for f, r in res.items():
        ref = SAP["sondas"][pj.sap.nome_barra(f)]
        d = r["detalhes"]
        assert r["razao"] == pytest.approx(ref["razao"], rel=5e-4), (f, r["eq"], ref)
        assert r["eq"] in ref["eq"]
        assert d["Mcx"] == pytest.approx(ref["Mc"], rel=1e-5)
        if d["Pc"] < 0:
            assert -d["Pc"] == pytest.approx(ref["Pc"], rel=1e-3)


def test_trelica_de_2l_igual_ao_sap2000(tmp_path):
    """A treliça da bateria erros-8 (xfail até aqui): razões das 17 barras em 0,5 % (a diagonal tem 0,17 %: o SAP2000
    verifica no meio da barra e o programa nas divisões da malha); montante com E4 em 0,1 %."""
    from testes import bateria_sap_erros8 as B
    ref = json.loads((AQUI / "bateria_sap_erros8.json").read_text(encoding="utf-8"))["trelica_2l"]["razoes"]
    of = BU.razoes_of(B.trelica_2l(), tmp_path)
    for b, r in ref.items():
        assert of[b] == pytest.approx(r, rel=5e-3, abs=5e-4), b
    assert SAP["trelica_pmm"]["13"]["eq"] == "(H2-1)" and of["13"] == pytest.approx(0.24526, rel=1e-3)


def _pontos(m, f):
    from nucleo.perfil_3d import solido
    rs, _ = solido(m, f)
    return set(map(tuple, np.round(np.vstack([np.asarray(r).reshape(-1, 3) for r in rs]), 1)))


def test_arquivo_antigo_virado_na_leitura_sem_mudar_a_peca():
    """Treliça de 2L no vértice gravada antes da correção (abas embaixo, CGOffset2 < 0, cardinal 2): lida agora, a
    seção fica com as abas em cima e cada barra gira 180° — os sólidos 3D são os da mesma treliça feita agora."""
    from nucleo.conversor_sap import ler_sap
    from testes.test_trelica_2lu import _nova
    assert "CGOffset2=-" in (AQUI / "erro_2l_antiga.$2k").read_text(encoding="utf-8")
    m = ler_sap(AQUI / "erro_2l_antiga.$2k")
    (s,) = [s for s in m.secoes.values() if s["Shape"] == "Double Angle"]
    assert s["CGOffset2"] > 0 and s["S33Top"] > s["S33Bot"] and s["Cw"] > 0
    assert {b["cardinal"] for b in m.barras.values()} == {8}
    P = '2L 1.1/2"x1/8"+6'
    n, t = _nova(p_banzo=P, p_montante=P, p_diagonal=P, tubos=2, h0=300.0, i_banzo="vertice", i_montante="vertice",
                 i_diagonal="vertice")
    assert len(m.barras) == len(t["barras"])
    novos = {frozenset(_pontos(n, f)) for f in t["barras"]}
    assert {frozenset(_pontos(m, f)) for f in m.barras} == novos


def test_migrar_e_involucao_e_nao_mexe_na_2l_nova():
    from nucleo import migrar_2l as MG
    s = TP.secao_parametrica('2L 2"x3/16"+8', "A36")
    assert not MG.antiga(s)
    v = dict(s)
    MG.virar_secao(v)
    assert MG.antiga(v) and v["S33Top"] == s["S33Bot"]
    MG.virar_secao(v)
    assert v["Contorno"] == s["Contorno"] and v["CGOffset2"] == pytest.approx(s["CGOffset2"])
    b = {"ang": 30.0, "cardinal": 2, "jt_off": {"sis": "Local", "i": [1, 2, 3], "j": [0, -4, 5]}}
    MG.virar_barra(b)
    assert b == {"ang": 210.0, "cardinal": 8, "jt_off": {"sis": "Local", "i": [1, -2, -3], "j": [0, 4, -5]}}
