"""Regerar feature (✓ / Recarregar) mais rápido — rodada 6 de tempo, 18/dez: no andaime de 6 900 barras refazer o
Andaime-1 (5 700 barras) levava 10–12 s → ~2,5 s, modelo bit a bit igual (conferido com a versão anterior):
- cargas e apoios de volta no lugar (trelica_cargas._no): filtro numpy + o teste exato, em vez de todos os nós;
- abraçadeiras: nós pela grade (IndiceNos), barras de cada tubo pela caixa do tubo (barras_por_tubo);
- importar_linhas: retas candidatas pela grade (IndiceEixos) em vez de todas a cada ponta;
- pés do andaime (andaime.pes): filtro + teste exato; np.cross trocado por filtro_geo.cruz (mesmas contas).
Cada troca confere com a conta antiga (copiada aqui)."""
import time

import numpy as np
import pytest

from nucleo import andaime as A
from nucleo import andaime_exc as AE
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo import trelica_cargas as TC
from nucleo.edicao import filtro_geo as FG
from testes.test_andaime_afastado import _andaime


def test_cruz_igual_bit_a_bit_ao_np_cross():
    r = np.random.default_rng(1)
    a, b = r.normal(size=(500, 3)) * 1e3, r.normal(size=(500, 3))
    assert np.array_equal(FG.cruz(a, b), np.cross(a, b))
    assert np.array_equal(FG.cruz(a, b[0]), np.cross(a, b[0]))
    for k in range(50):
        assert np.array_equal(FG.cruz(a[k], b[k]), np.cross(a[k], b[k]))


@pytest.mark.parametrize("tol", [0.5, 1.0])
def test_indice_eixos_igual_a_eixos_com_ponto(tol):
    r = np.random.default_rng(7)
    A_ = r.uniform(-4000, 4000, (400, 3)).round(0)
    B_ = A_ + r.choice([0.0, 1.0], (400, 3)) * r.uniform(-3000, 3000, (400, 3)).round(0)
    B_[:5] = A_[:5] + np.array([1e6, 1e6, 1e6])                    # longas demais: lista "sempre"
    B_[5] = A_[5]                                                    # comprimento zero
    ie = FG.IndiceEixos(A_, B_, tol)
    ie.VARRER = 3                                                    # varre nas 3 primeiras, depois a grade
    u = (B_ - A_)[10:200] / np.maximum(np.linalg.norm((B_ - A_)[10:200], axis=1), 1e-9)[:, None]
    pts = list(A_[10:200] + u * r.uniform(0, 3000, (190, 1)) + r.uniform(-1.2, 1.2, (190, 3)) * tol) + \
        list(r.uniform(-5000, 5000, (200, 3))) + [A_[7], B_[8]]
    n = 0
    for p in pts:
        a, b = FG.eixos_com_ponto(A_, B_, p, tol), ie.com_ponto(p)
        assert np.array_equal(a, b)
        n += len(a)
    assert n > 50 and ie.sempre == [0, 1, 2, 3, 4]                                                    # o teste acha retas de verdade


def _pes_antigo(segs):
    ini = [np.asarray(a) for a, _, p in segs if p == "montante"]
    fim = [np.asarray(b) for _, b, p in segs if p == "montante"]
    return [a for a in ini if not any(np.linalg.norm(a - b) <= 1.0 for b in fim)]


def _barras_por_tubo_antigo(m, tubos, barras, bloco=32, tol=1.0):
    fs = [f for f in barras if f in m.barras]
    A_ = np.array([np.asarray(a, float) for a, _, _ in tubos])
    D = np.array([np.asarray(b, float) for _, b, _ in tubos]) - A_
    L = np.linalg.norm(D, axis=1)
    U = D / L[:, None]
    P = np.array([[m.juntas[m.barras[f][q]] for q in ("i", "j")] for f in fs], float)
    out = []
    for c in range(0, len(tubos), bloco):
        a, u, l_ = A_[c:c + bloco], U[c:c + bloco], L[c:c + bloco]
        ok = np.ones((len(a), len(fs)), bool)
        for q in (0, 1):
            d = P[None, :, q, :] - a[:, None, :]
            s = np.einsum("tbx,tx->tb", d, u)
            perp = np.linalg.norm(np.cross(d, u[:, None, :]), axis=2)
            ok &= (perp <= tol) & (s >= -tol) & (s <= l_[:, None] + tol)
        out += [[fs[i] for i in np.flatnonzero(linha)] for linha in ok]
    return out


def test_pes_e_barras_por_tubo_iguais_aos_antigos():
    m = M.novo_modelo()
    t = _andaime(m, diagonais="x", planta="extremos")
    segs = T3.segmentos(m, t)
    pes = A.pes(segs)
    antigo = _pes_antigo(segs)
    assert len(pes) == len(antigo) == 6 and all(np.array_equal(x, y) for x, y in zip(pes, antigo))
    segs2 = segs + [(np.array([0.0, 0, 0.6]), np.array([0.0, 0, -500]), "montante")]   # pé quase na ponta
    assert [tuple(x) for x in A.pes(segs2)] == [tuple(x) for x in _pes_antigo(segs2)]
    tub = [(a, b, p) for a, b, p, _ in T3.tubos(m, t)]
    tub += [(np.array([-1.0, 0, 0]), np.array([5001.0, 0, 0]), "longarina"), (tub[0][0], tub[0][0] + [0, 0, 0.5], "x")]
    novo, antigo = AE.barras_por_tubo(m, tub, t["barras"]), _barras_por_tubo_antigo(m, tub, t["barras"])
    assert novo == antigo and sum(map(len, novo)) >= len(t["barras"]) // 2


def test_no_das_cargas_igual_ao_laco_antigo():
    m = M.novo_modelo()
    r = np.random.default_rng(3)
    for p in r.uniform(-100, 100, (300, 3)).round(0):
        M.adicionar_no(m, *p, tol=0.0)
    idx = (list(m.juntas), FG.pontos(m.juntas.values()))
    for c in list(r.uniform(-100, 100, (200, 3))) + [m.juntas[5] + [1.0, 0, 0], m.juntas[9] + [0.6, 0.6, 0.6]]:
        assert TC._no(m, c, idx) == TC._no(m, c)


def test_refazer_andaime_com_cargas_e_tempo_folgado():
    """Andaime afastado de 3 × 2 vãos com carga nodal e de barra: refazer duas vezes (altura e volta) devolve o mesmo
    modelo e as cargas no lugar; tempo com limite folgado."""
    from nucleo.sap.modelo_sap import CargaBarra
    m = M.novo_modelo()
    t = _andaime(m, ret=[(0, 0, 0), (6000, 0, 0), (6000, 2400, 0), (0, 2400, 0)], vao_c=2000.0, vao_l=1200.0)
    f = t["barras"][3]
    m.padroes["DEAD"].nos.append((m.barras[f]["i"], np.array([0, 0, -1.0, 0, 0, 0])))
    m.padroes["DEAD"].barras.append(CargaBarra(f, "Gravity", [(0.0, 10.0, 1.0, 1.0)]))
    antes = (sorted(map(tuple, (np.round(m.juntas[j], 6) for j in m.juntas))), len(m.barras), len(m.restricoes))
    t0 = time.perf_counter()
    T3.editar(m, t["nome"], altura=6000.0)
    T3.editar(m, t["nome"], altura=4000.0)
    assert time.perf_counter() - t0 < 30.0                             # medido: ~0,3 s (limite folgado)
    assert (sorted(map(tuple, (np.round(m.juntas[j], 6) for j in m.juntas))), len(m.barras), len(m.restricoes)) \
        == antes
    assert len(m.padroes["DEAD"].nos) == 1 and m.padroes["DEAD"].barras and not t.get("_perdidas")


def _barra_perto_antiga(m, p, fora, alcance):
    melhor = None
    for f, b in m.barras.items():
        if f in fora:
            continue
        a, c = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        L = float(np.linalg.norm(c - a))
        if L < 1e-9:
            continue
        u = (c - a) / L
        q = a + u * min(max(float((p - a) @ u), 0.0), L)
        dist = float(np.linalg.norm(p - q))
        if dist <= alcance and (melhor is None or dist < melhor[2]):
            melhor = (f, q, dist)
    return melhor


def test_barra_perto_da_mao_francesa_igual_a_antiga():
    from nucleo import mao_francesa as MF
    m = M.novo_modelo()
    t = _andaime(m)
    j0, j1 = M.adicionar_no(m, 9000.0, 0, 0), M.adicionar_no(m, 9100.0, 0, 0)
    f0 = M.adicionar_barra(m, j0, j1, m.barras[t["barras"][0]]["secao"])
    m.juntas[j1] = m.juntas[j0].copy()                                           # barra de comprimento zero
    r = np.random.default_rng(5)
    for p in list(r.uniform(-500, 5500, (60, 3))) + [np.array([2500.0, -300.0, 2000.0]), m.juntas[j0]]:
        for alc in (100.0, 400.0, 1e4):
            fora = set(t["barras"][:40])
            a, b = MF._barra_perto(m, p, fora, alc), _barra_perto_antiga(m, p, fora, alc)
            assert (a is None) == (b is None) and (a is None or (a[0] == b[0] and np.array_equal(a[1], b[1])
                                                                  and a[2] == b[2]))
    assert f0 in m.barras
