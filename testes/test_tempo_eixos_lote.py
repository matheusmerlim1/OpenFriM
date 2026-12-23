"""Eixos locais em lote (rodada 6 de tempo, 23/dez — nucleo.sap.eixos_lote): igual bit a bit a ModeloSAP.eixos e
eixos_sap barra a barra, com barras verticais (subindo e descendo), quase verticais dos dois lados do limite do
SAP2000 (sen = 10⁻³), inclinadas, com ângulo de eixos locais e U (Channel); e o que usa: montar_mastan e os
diagramas (por estação e por trecho) dão o mesmo que com ModeloSAP.eixos."""
import math
import time

import numpy as np

from nucleo import modelador as M
from nucleo import diagrama as DG
from nucleo.sap import eixos_lote as EL
from nucleo.sap.mastan import montar_mastan
from nucleo.sap.modelo_sap import ModeloSAP
from testes import modelos_grandes as MG


def _bits(a, b) -> bool:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and np.array_equal(a.view(np.int64), b.view(np.int64))


def _variado():
    m = MG.portico(2)
    sec = next(iter(m.secoes))
    rng = np.random.default_rng(7)
    nos = []
    for p in rng.uniform(-5000, 5000, (60, 3)):
        nos.append(M.adicionar_no(m, *map(float, p)))
    base = M.adicionar_no(m, 100.0, 200.0, 0.0)
    fs = [M.adicionar_barra(m, a, b, sec) for a, b in zip(nos[:-1], nos[1:])]
    for dz, dx in ((3000.0, 0.0), (-3000.0, 0.0), (3000.0, 2.9), (3000.0, 3.6), (3000.0, -0.5), (0.0, 2500.0)):
        fs.append(M.adicionar_barra(m, base, M.adicionar_no(m, 100.0 + dx, 200.0, dz), sec))
    for k, f in enumerate(fs):
        m.barras[f]["ang"] = (0.0, 90.0, 37.5, -12.0, 180.0)[k % 5]
    m.secoes["U"] = dict(m.secoes[sec], Shape="Channel")
    for f in fs[::3]:
        m.barras[f]["secao"] = "U"
    return m


def test_igual_a_eixos_bit_a_bit():
    for m in (_variado(), MG.andaime_grande(3, 1, 2, 1), MG.portico_misto()):
        fs = list(m.barras)
        X1, E2, E3 = EL.eixos_lote(m, fs)
        S1, S2, S3 = EL.eixos_sap_lote(m, fs)
        for k, f in enumerate(fs):
            for a, b in zip(m.eixos(f), (X1[k], E2[k], E3[k])):
                assert _bits(a, b), f
            for a, b in zip(m.eixos_sap(f), (S1[k], S2[k], S3[k])):
                assert _bits(a, b), f


def test_limite_vertical_do_sap():
    m = _variado()
    fs = list(m.barras)
    X1 = EL.eixos_lote(m, fs)[0]
    hip = [math.hypot(*x[:2]) for x in X1.tolist()]
    assert min(hip) < 1e-3 < max(h for h in hip if h < 2e-3)        # há barras dos dois lados do limite


def test_vazio():
    m = MG.portico(1)
    assert all(a.shape == (0, 3) for a in EL.eixos_lote(m, []))


def test_montar_mastan_igual_ao_laco(monkeypatch):
    m = _variado()
    combo = list(m.combos)[0]
    novo = montar_mastan(m, combo)[0]

    def um_a_um(mm, fs):
        fs = list(fs)
        rs = [mm.eixos(f) for f in fs]
        return tuple(np.array([r[k] for r in rs]).reshape(-1, 3) for k in range(3))
    monkeypatch.setattr(EL, "eixos_lote", um_a_um)
    velho = montar_mastan(m, combo)[0]
    assert [(b.ni, b.nj, b.beta) for b in novo.barras] == [(b.ni, b.nj, b.beta) for b in velho.barras]
    assert [(n.x, n.y, n.z) for n in novo.nos] == [(n.x, n.y, n.z) for n in velho.nos]


def test_diagramas_iguais_ao_laco(monkeypatch):
    m = _variado()
    fs = list(m.barras)
    linhas = [{"Frame": f, "Station": x, "M3": v} for k, f in enumerate(fs)
              for x, v in ((0.0, k - 3.0), (500.0, 2.0 - k), (900.0, 1.5))]
    P0 = np.array([m.juntas[m.barras[f][q]] for f in fs for q in ("i", "j")], float)
    E = np.arange(2 * len(fs)).reshape(-1, 2)
    v = np.linspace(-3, 5, len(fs))
    novo = (DG.diagrama(m, linhas, "M3", 1e4), DG.diagrama_elementos(m, P0, E, v, np.array(fs), 1e4))
    monkeypatch.setattr(EL, "eixos_lote", lambda mm, ff: tuple(
        np.array([mm.eixos(f)[k] for f in ff]).reshape(-1, 3) for k in range(3)))
    velho = (DG.diagrama(m, linhas, "M3", 1e4), DG.diagrama_elementos(m, P0, E, v, np.array(fs), 1e4))
    for a, b in zip(novo[0][:3] + novo[1], velho[0][:3] + velho[1]):
        assert np.array_equal(a, b)
    assert [(tuple(p), x, f) for p, x, f in novo[0][3]] == [(tuple(p), x, f) for p, x, f in velho[0][3]]


def test_tempo_folgado():
    m = MG.andaime_grande(12, 4, 10, 1)
    fs = list(m.barras)
    t0 = time.perf_counter()
    EL.eixos_lote(m, fs)
    lote = time.perf_counter() - t0
    assert isinstance(m, ModeloSAP) and lote < 5.0                 # medido: ~5 ms (2 410 barras); laço ~40 ms
