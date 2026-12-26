"""Erros-14 (25/dez): estações de saída do SAP2000 entre os nós da malha (L/2 das diagonais e pilares).

O SAP2000 26 dá os esforços e dimensiona nas pontas dos elementos da malha E nas estações de saída de cada barra; ao
importar o .$2k o padrão é: barra horizontal (viga) com espaçamento máximo de 500 mm, as demais com no mínimo 3
estações (0, L/2, L). Numa diagonal de 1 204 mm com malha de 500 mm o SAP2000 tem a estação 602 mm, que o programa não
tinha: o momento máximo do vão cai ali e as razões das treliças de L e 2L ficavam 0,3–0,7 % abaixo das do SAP2000
(contra a segurança). nucleo.estacao_meio: estações a mais na tabela de esforços (todas as normas, diagramas, tabelas)
com os esforços pelo equilíbrio do trecho do elemento. Valores do SAP2000 em erro_estacao_meio_sap.json; razões da
AISC-ASD89 em erro_asd89_formas_sap.json (as do detalhe PMM, com Location = L/2)."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from nucleo import estacao_meio as EM
from testes import bateria_sap_erros11 as B

SAP = json.loads(Path(__file__).with_name("erro_estacao_meio_sap.json").read_text(encoding="utf-8"))
ASD = json.loads(Path(__file__).with_name("erro_asd89_formas_sap.json").read_text(encoding="utf-8"))


def _tabela(nome):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_esforcos
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(B.CASOS[nome](), Path(t) / "m.$2k"), Path(t) / "t")
        r = pj.rodar("C1", "1a", "interno")
        tab = tabela_esforcos(pj.sap, pj.mapa("C1"), r.final, "C1")
        out: dict = {}
        for x in tab:
            out.setdefault(pj.sap.nome_barra(x["Frame"]), []).append(
                [float(x["Station"])] + [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")])
        return out


def test_padrao_das_estacoes_de_saida_do_sap2000():
    s = SAP["trelica_l"]["saida"]
    assert s["5"][0] == 2 and s["5"][2] == 3          # diagonal: nº mínimo de 3 estações
    assert s["6"][0] == 1 and s["6"][1] == 500.0      # horizontal: espaçamento máximo de 500 mm
    cortes = [0.0, 401.3865, 802.773, 1204.1595]
    assert EM.estacoes_saida(cortes, False) == [(1, pytest.approx(200.69325))]
    assert EM.estacoes_saida(cortes, True) == []      # ⌈1 204/500⌉ = 3 = os nós da malha
    assert EM.estacoes_saida([0.0, 500.0, 1000.0], False) == []           # L/2 já é nó
    assert EM.estacoes_saida([0.0, 300.0, 1200.0], True) == [(1, pytest.approx(100.0)), (1, pytest.approx(500.0))]
    assert EM.horizontal((0, 0, 0), (1000, 600, 0)) and not EM.horizontal((0, 0, 0), (1000, 300, 600))


def test_esforcos_no_ponto_pelo_equilibrio():
    """Viga biapoiada (L = 1 000, carga linear 2 → 5 N/mm no eixo y): M no meio = o da estática; a = L devolve a
    ponta j do elemento."""
    L, w0, w1 = 1000.0, 2.0, 3.0                       # w(s) = w0 + w1·s/L
    W = w0 * L + w1 * L / 2
    Rj = (w0 * L**2 / 2 + w1 * L**2 / 3) / L           # reação em j (momentos em i)
    Ri = W - Rj
    F = np.zeros((1, 12))
    F[0, 1], F[0, 7] = -Ri, -Rj                        # forças dos apoios no elemento: contra a carga (+y)
    F[0, 6], F[0, 0] = 5.0, -5.0                       # axial constante
    r = EM.forcas_no_ponto(F, np.array([L]), np.array([L]))
    assert np.allclose(r, F, atol=1e-9)
    a = 500.0
    r = EM.forcas_no_ponto(F, np.array([a]), np.array([L]))[0]
    M = Ri * a - w0 * a**2 / 2 - w1 * a**3 / (6 * L)   # momento fletor da estática
    assert abs(r[11]) == pytest.approx(M, rel=1e-12)
    assert abs(r[7]) == pytest.approx(abs(Ri - w0 * a - w1 * a**2 / (2 * L)), rel=1e-12)
    assert r[6] == pytest.approx(5.0)


@pytest.mark.parametrize("nome", ["trelica_l", "trelica_2l"])
def test_estacoes_e_esforcos_em_l2_iguais_ao_sap2000(nome):
    of = _tabela(nome)
    s = SAP[nome]
    for b, xs in s["estacoes"].items():
        assert sorted({round(r[0], 3) for r in of[b]}) == pytest.approx(xs, abs=2e-3), b
    esc = [max(abs(v[q]) for v in s["meio"].values()) or 1.0 for q in range(1, 7)]
    for b, v in s["meio"].items():
        o = next(r for r in of[b] if abs(r[0] - v[0]) < 2e-3)
        for q in range(1, 7):                          # trelica_l: o ruído da análise com cardinal 1 (≤ 0,7 %)
            assert abs(o[q] - v[q]) / esc[q - 1] < 0.008, (b, q, o[q], v[q])


@pytest.mark.parametrize("nome,barras", [("trelica_l", ["10"]), ("trelica_2l", ["3", "12"])])
def test_razao_no_meio_como_o_sap2000(nome, barras):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(B.CASOS[nome](), Path(t) / "m.$2k"), Path(t) / "t")
        res = pj.verificar_aisc("1a", motor="interno", norma="AISC ASD 1989", combos=["C1"])
        of = {pj.sap.nome_barra(f): r for f, r in res.items()}
    for b in barras:
        s = ASD[nome]["AISC-ASD89"][b]
        assert of[b]["estacao"] == pytest.approx(s["Location"], abs=0.05), b       # L/2 (antes: nó a L/3)
        assert of[b]["razao"] == pytest.approx(s["TotalRatio"], rel=1e-3), b       # antes −0,66 % / −0,48 %
