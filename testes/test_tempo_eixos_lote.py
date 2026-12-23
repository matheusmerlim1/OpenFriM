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


def _beta_antes(xm, y_alvo, theta):
    """O que montar_mastan fazia antes de beta_eixos: duas eixos_locais e dois produtos escalares numpy."""
    from nucleo.solver import eixos_locais
    R0 = eixos_locais(np.zeros(3), xm, 0.0)
    beta = math.atan2(y_alvo @ R0[2], y_alvo @ R0[1])
    beta += theta
    return beta, eixos_locais(np.zeros(3), xm, beta)


def test_beta_eixos_igual_bit_a_bit():
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    from nucleo.solver import beta_eixos
    rng = np.random.default_rng(5)
    eixos = [np.array(v, float) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    casos = [(a, b) for a in eixos for b in eixos if abs(a @ b) < 0.5]
    casos += [(-0.0 * a + a, b) for a, b in casos]                         # zeros com sinal trocado
    for _ in range(3000):
        a = rng.normal(size=3)
        a /= np.linalg.norm(a)
        b = rng.normal(size=3)
        b -= (b @ a) * a
        casos.append((a, b / np.linalg.norm(b)))
    for e1, e2 in casos:
        for theta in (0.0, 0.3, -1.1):
            xm, ya = SAP_PARA_MASTAN @ e1, SAP_PARA_MASTAN @ e2
            b0, R0 = _beta_antes(xm, ya, theta)
            b1, R1 = beta_eixos(xm, ya, theta)
            assert _bits(b0, b1) and _bits(R0, R1)


def _orientar_antes(mod, b, y_alvo, registro=None):
    """abracadeira_giro._orientar de antes da rodada 6 (três eixos_locais e dois produtos escalares numpy)."""
    from nucleo import abracadeira_giro as AG
    from nucleo.solver import eixos_locais
    ni, nj = mod.no(b.ni), mod.no(b.nj)
    xi, xj = np.array([ni.x, ni.y, ni.z]), np.array([nj.x, nj.y, nj.z])
    R0 = eixos_locais(xi, xj, 0.0)
    beta = math.atan2(float(y_alvo @ R0[2]), float(y_alvo @ R0[1]))
    Ra, Rd = eixos_locais(xi, xj, b.beta), eixos_locais(xi, xj, beta)
    if registro is not None:
        registro.append((b.id, Ra, Rd))
    b.carga_unif = AG.girar_carga(Ra, Rd, b.carga_unif)
    if any(b.carga_var):
        b.carga_var = AG.girar_carga(Ra, Rd, b.carga_var)
    d, b.beta = beta - b.beta, beta
    return d


def test_abracadeiras_que_giram_igual_ao_de_antes(monkeypatch):
    import pickle
    from nucleo import abracadeira_giro as AG
    m = MG.andaime_solto(3, 1, 2, 2)
    assert AG.preparar(m)                                          # o modelo tem abraçadeira que gira
    for combo in list(m.combos)[:3]:
        r1 = {}
        novo = montar_mastan(m, combo, registro=r1)
        monkeypatch.setattr(AG, "_orientar", _orientar_antes)
        r0 = {}
        velho = montar_mastan(m, combo, registro=r0)
        monkeypatch.undo()
        assert pickle.dumps(novo) == pickle.dumps(velho)
        assert pickle.dumps(r1["giros"]) == pickle.dumps(r0["giros"]) and r1["giros"]
