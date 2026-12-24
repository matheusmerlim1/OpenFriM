"""Rigidez geométrica de Timoshenko (23/dez): com deformação por cortante (φ = 12·E·I/(G·As·L²) > 0) o SAP2000 26 usa
a rigidez geométrica consistente com o elemento de Timoshenko (Przemieniecki); o programa usava a de Euler-Bernoulli e
o λ da flambagem do U (AS2 com o centro de cisalhamento) saía até 15 % ABAIXO do SAP2000 numa treliça de galpão.
Os valores abaixo foram medidos no SAP2000 26 (instância própria, OAPI, caso Buckling com as cargas de C1) com
estes mesmos modelos — malha MaxLength 500/100 mm igual à do programa. Sem cortante (φ = 0): os termos de antes."""
import numpy as np
import pytest

from nucleo import solver as S
from nucleo import solver_lote as SL
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.secoes import secao_parametrica
from nucleo.projeto import Projeto
from nucleo.sap.mastan import montar_mastan
from nucleo.sap.modelo_sap import Padrao
from nucleo.solver import flambagem_elastica


def _coluna(tmp_path, forma="U", engaste=False):
    """Coluna de 1 000 mm, 10 kN no topo, torção travada nas pontas (pino) ou engastada na base."""
    m = NB.novo_modelo()
    m.padroes.clear()
    m.materiais["A36"]["E"] = 200000.0
    m.secoes["S"] = (secao_parametrica("S", "C", "A36", 76.2, 38.1, 3.175, 3.175) if forma == "U" else
                     secao_parametrica("S", "Pipe", "A36", 60.3, 0, 0, 3.9))
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 0, 0, 1000.0)
    NB.adicionar_barra(m, a, b, "S")
    m.restricoes[a] = (True,) * 6 if engaste else (True, True, True, False, False, True)
    m.restricoes[b] = (True, True, False, True, True, True) if engaste else (True, True, False, False, False, True)
    p = Padrao("P", 0.0)
    p.nos.append((b, np.array([0, 0, -10000.0, 0, 0, 0])))
    m.padroes["P"] = p
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    return Projeto.abrir(escrever_s2k(m, tmp_path / "c.$2k"), tmp_path / "t")


# (λ1, λ2) do SAP2000 26 por malha; antes o programa dava U pino 15,47/15,28 no 2º modo e U engastado 17,25/17,40
COLUNAS = {("U", False): {500: (12.8017, 16.1498), 100: (12.6922, 17.1968)},
           ("U", True): {500: (18.2258, 50.6524), 100: (20.4210, 21.0686)},
           ("T", False): {500: (53.9882, 53.9882), 100: (53.4136, 53.4136)}}


@pytest.mark.parametrize("forma, engaste", sorted(COLUNAS))
@pytest.mark.parametrize("lote", [True, False])
def test_coluna_igual_ao_sap2000(tmp_path, forma, engaste, lote):
    pj = _coluna(tmp_path, forma, engaste)
    for malha, sap in COLUNAS[(forma, engaste)].items():
        mod, _ = montar_mastan(pj.sap, "C1", trecho_max=malha)
        lam, _ = flambagem_elastica(mod, lote=lote)
        assert sorted(x for x in lam if x > 0)[:2] == pytest.approx(sap, rel=2e-5)


def _trelica(tmp_path, forma, card=10, off=0.0):
    """Treliça plana de 6 painéis (6 000 × 1 000 mm), banzos U 4" × 2" × 1/8" e alma U 3" × 1 1/2" × 1/8" (ou
    tubos), fora do plano travado nos nós, 20 kN em cada nó de cima."""
    m = NB.novo_modelo()
    m.padroes.clear()
    m.materiais["A36"]["E"] = 200000.0
    if forma == "U":
        m.secoes["BS"] = secao_parametrica("BS", "C", "A36", 101.6, 50.8, 3.175, 3.175)
        m.secoes["AL"] = secao_parametrica("AL", "C", "A36", 76.2, 38.1, 3.175, 3.175)
    else:
        m.secoes["BS"] = secao_parametrica("BS", "Pipe", "A36", 101.6, 0, 0, 5.0)
        m.secoes["AL"] = secao_parametrica("AL", "Pipe", "A36", 60.3, 0, 0, 3.9)
    inf = [NB.adicionar_no(m, k * 1000.0, 0, 0) for k in range(7)]
    sup = [NB.adicionar_no(m, k * 1000.0, 0, 1000.0) for k in range(7)]
    fs = []
    for k in range(6):
        fs += [NB.adicionar_barra(m, inf[k], inf[k + 1], "BS"), NB.adicionar_barra(m, sup[k], sup[k + 1], "BS")]
        a, b = (inf[k], sup[k + 1]) if k < 3 else (inf[k + 1], sup[k])
        fs.append(NB.adicionar_barra(m, a, b, "AL"))
    fs += [NB.adicionar_barra(m, inf[k], sup[k], "AL") for k in range(7)]
    for f in fs:
        m.barras[f]["cardinal"] = card
        if off:
            m.barras[f]["jt_off"] = {"sis": "Local", "i": [0.0, 0.0, off], "j": [0.0, 0.0, off]}
    m.restricoes[inf[0]] = (True, True, True, False, False, False)
    m.restricoes[inf[-1]] = (False, True, True, False, False, False)
    for n in sup + inf[1:-1]:
        m.restricoes[n] = (False, True, False, True, False, True)
    p = Padrao("P", 0.0)
    for n in sup:
        p.nos.append((n, np.array([0, 0, -20000.0, 0, 0, 0])))
    m.padroes["P"] = p
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    return Projeto.abrir(escrever_s2k(m, tmp_path / "t.$2k"), tmp_path / "trab")


# λ1–3 do SAP2000 26 (MaxLength 500 mm) e a tolerância: no eixo, igual; com ponto de inserção ou joint offset fica
# um resto de até 0,2 % (o trecho rígido); antes o U saía 7,8 % abaixo (1,679 × 1,822)
TRELICAS = {("U", 10, 0.0): ((1.8219, 1.8418, 2.5714), 1e-3), ("U", 8, 0.0): ((1.8201, 1.8408, 2.5604), 1e-3),
            ("U", 10, 30.0): ((1.8198, 1.8397, 2.6172), 2e-3), ("T", 10, 0.0): ((14.1169, 14.1169, 14.4586), 1e-4),
            ("T", 8, 0.0): ((14.0332, 14.0863, 14.5678), 2.5e-3)}


@pytest.mark.parametrize("caso", sorted(TRELICAS))
def test_trelica_igual_ao_sap2000(tmp_path, caso):
    sap, tol = TRELICAS[caso]
    pj = _trelica(tmp_path, *caso)
    lam = [x for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    assert lam == pytest.approx(sap, rel=tol)


def test_sem_cortante_os_termos_de_antes_bit_a_bit():
    r = np.random.default_rng(3)
    P, L, A, Iz, Iy = r.normal(0, 1e4, 7), r.uniform(50, 3000, 7), r.uniform(100, 900, 7), r.uniform(1e5, 1e7, 7), \
        r.uniform(1e5, 1e7, 7)
    antes = np.zeros((7, 12, 12))
    c = P / L
    for v, t, sg in ((1, 5, 1.0), (2, 4, -1.0)):
        idx = (v, t, v + 6, t + 6)
        sub = [[6 / 5, sg * L / 10, -6 / 5, sg * L / 10], [sg * L / 10, 2 * L ** 2 / 15, -sg * L / 10, -L ** 2 / 30],
               [-6 / 5, -sg * L / 10, 6 / 5, -sg * L / 10], [sg * L / 10, -L ** 2 / 30, -sg * L / 10, 2 * L ** 2 / 15]]
        for a in range(4):
            for b in range(4):
                antes[:, idx[a], idx[b]] += c * sub[a][b]
    r2 = (Iy + Iz) / A
    antes[:, 3, 3] = antes[:, 9, 9] = c * r2
    antes[:, 3, 9] = antes[:, 9, 3] = -c * r2
    assert np.array_equal(SL.kg_local(P, L, A, Iz, Iy), antes)
    assert np.array_equal(SL.kg_local(P, L, A, Iz, Iy, np.zeros(7), np.zeros(7)), antes)
    for k in range(7):
        assert np.array_equal(S._kg_local(P[k], L[k], A[k], Iz[k], Iy[k]), antes[k])
    ph = r.uniform(0.1, 5, 7)                                  # com cortante: lote = denso
    lote = SL.kg_local(P, L, A, Iz, Iy, ph, ph * 0.5)
    for k in range(7):
        assert np.allclose(S._kg_local(P[k], L[k], A[k], Iz[k], Iy[k], ph[k], ph[k] * 0.5), lote[k], rtol=1e-14)


def _cg_sap(s: dict) -> float:
    """CGOffset3 que o SAP2000 26 grava para um Channel no .$2k salvo por ele: +(b/2 − x̄) (galpão: U 4" × 1/8" →
    9,70138888888889 = b/2 − x̄ pelas dimensões)."""
    b, d, tf, tw = s["t2"], s["t3"], s["tf"], s["tw"]
    a_f, a_w = b * tf, (d - 2 * tf) * tw
    return b / 2 - (2 * a_f * b / 2 + a_w * tw / 2) / (2 * a_f + a_w)


@pytest.mark.parametrize("card", [8, 10])
def test_u_do_arquivo_salvo_pelo_sap2000_com_cgoffset(tmp_path, card):
    """Regressão (24/dez): o .$2k salvo pelo SAP2000 traz CGOffset2/CGOffset3 nos Channel; o CGOffset3 = +(b/2 − x̄)
    era somado em +3 e punha o centroide do U do lado das abas (galpão: λ 7,707 × 8,132 do SAP2000 no mesmo arquivo).
    O U vai sempre pelas dimensões: mesmo λ do arquivo sem CGOffset, bit a bit, e o do SAP2000 (TRELICAS)."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    sem = [x for x, _ in _trelica(tmp_path / "a", "U", card).rodar("C1", "flamb", "interno").modos][:3]
    pj = _trelica(tmp_path / "b", "U", card)
    for s in pj.sap.secoes.values():
        s.update(CGOffset2=0.0, CGOffset3=_cg_sap(s))
    assert abs(_cg_sap({"t2": 38.1, "t3": 101.6, "tf": 3.175, "tw": 3.175}) - 9.70138888888889) < 1e-9
    com = [x for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]
    assert com == sem
    assert com == pytest.approx(TRELICAS[("U", card, 0.0)][0], rel=TRELICAS[("U", card, 0.0)][1])
