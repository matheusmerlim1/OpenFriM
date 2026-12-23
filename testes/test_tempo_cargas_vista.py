"""Vista "Cargas (todas)" mais rápida (rodada 7 de tempo, 23/dez — 3,4 → 0,9 s no andaime grande de 91 mil cargas
nodais): setas das cargas nodais numa conta só por padrão (interface.janela.cargas_nodais) e rótulos espalhados
olhando primeiro a própria célula. Os pontos, a ordem e os textos são os mesmos de antes, bit a bit."""
from types import SimpleNamespace

import numpy as np

from interface.editor import fmt
from interface.janela import cargas_nodais as CN
from interface.janela.vista import VistaMixin


def test_normas_iguais_ao_linalg_norm():
    rng = np.random.default_rng(7)
    V = np.vstack([rng.normal(size=(20000, 3)) * 10.0 ** rng.integers(-8, 9, (20000, 1)),
                   [[0, 0, 0], [0, 0, -3e3], [1e-200, 0, 0], [5, 0, 0]]])
    n = CN.normas(V)
    assert n.tobytes() == np.array([np.linalg.norm(v) for v in V]).tobytes()


def _antigo(m, p, fc, dst, dgr, cor_p, comp, fig, cor_fig):
    """O laço de antes (simbolos._desenhar_cargas até a rodada 6), para comparar."""
    grupos, conc, rot_p, rot_t, rot_c, info = {}, ([], []), [], [], [], []
    for k, (j, F) in enumerate(m.padroes[p].nos):
        if j not in m.juntas:
            continue
        cor = "#00b8d4" if dst == ("nodal", p, k) or ("nodal", p, k) in dgr else cor_p
        caudas, vetores = conc if fig else grupos.setdefault(cor, ([], [], []))[:2]
        Fv = np.asarray(F[:3], float) * fc
        if np.linalg.norm(Fv) > 0:
            d = Fv / np.linalg.norm(Fv)
            caudas.append(m.juntas[j] - d * comp)
            vetores.append(d * comp)
            rot_p.append(m.juntas[j] - d * comp)
            rot_t.append(f"Q = {fmt(np.linalg.norm(Fv) / 1e3, 2)} kN" if fig else
                         ", ".join(f"{e} = {fmt(v / 1e3, 2)}" for e, v in zip(("Fx", "Fy", "Fz"), Fv)
                                   if abs(v) > 1e-9) + " kN")
            rot_c.append(cor_fig if fig else cor)
            if fig:
                info.append((np.asarray(m.juntas[j], float), rot_t[-1]))
        Mv = np.asarray(F[3:], float) * fc
        if np.linalg.norm(Mv) > 0:
            rot_p.append(m.juntas[j])
            rot_t.append(", ".join(f"{e} = {fmt(v / 1e6, 2)}" for e, v in zip(("Mx", "My", "Mz"), Mv)
                                   if abs(v) > 1e-9) + " kN·m")
            rot_c.append(cor)
    return grupos, conc, (rot_p, rot_t, rot_c), info


def _novo(m, p, fc, dst, dgr, cor_p, comp, fig, cor_fig):
    grupos, conc, rot, info = {}, ([], []), ([], [], []), []
    CN.setas_nodais(m, p, fc, CN.ciano(dst, dgr, "nodal", p), cor_p, comp, cor_fig if fig else None,
                    lambda c: grupos.setdefault(c, ([], [], [])), conc, rot, info)
    return grupos, conc, rot, info


def _bytes(lst):
    return [np.asarray(x, float).tobytes() for x in lst]


def _modelo():
    rng = np.random.default_rng(3)
    J = {j: rng.normal(size=3) * 1e3 for j in range(1, 60)}
    nos = []
    for k in range(400):
        F = np.zeros(6)
        F[rng.integers(0, 6, rng.integers(0, 4))] = rng.choice([-2500.0, 1200.0, 3.3e5, 1e-12, 7.77e3])
        nos.append((int(rng.integers(1, 64)), F))           # nós 60–63 não existem (a carga fica de fora)
    nos += [(5, np.array([1e3, 0, 0, 0, 0, 0.0]))] * 30      # cargas repetidas (o texto vem da memória)
    return SimpleNamespace(juntas=J, padroes={"Q": SimpleNamespace(nos=nos)})


def test_setas_nodais_iguais_ao_laco_antigo():
    m = _modelo()
    for fc, dst, dgr, fig in ((1.0, None, set(), False), (-1.35, ("nodal", "Q", 4), {("nodal", "Q", 9)}, False),
                              (0.7, ("grupo",), {("nodal", "Q", 2), ("dist", "Q", 3)}, False),
                              (1.0, ("nodal", "Q", 1), set(), True)):
        a = _antigo(m, "Q", fc, dst, dgr, "#123456", 37.5, fig, "#d50000")
        b = _novo(m, "Q", fc, dst, dgr, "#123456", 37.5, fig, "#d50000")
        assert list(a[0]) == list(b[0])                       # mesmos grupos de cor, na mesma ordem
        for ga, gb in zip(a[0].values(), b[0].values()):
            assert _bytes(ga[0]) == _bytes(gb[0]) and _bytes(ga[1]) == _bytes(gb[1])
        assert _bytes(a[1][0]) == _bytes(b[1][0]) and _bytes(a[1][1]) == _bytes(b[1][1])
        assert _bytes(a[2][0]) == _bytes(b[2][0]) and a[2][1:] == b[2][1:]
        assert [(x.tobytes(), t) for x, t in a[3]] == [(x.tobytes(), t) for x, t in b[3]]


def _espalhar_todos_contra_todos(pts, valores, dist):
    esc = []
    for k in np.argsort(-np.abs(np.asarray(valores))):
        if all(np.linalg.norm(pts[k] - pts[e]) >= dist for e in esc):
            esc.append(int(k))
    return esc


def test_espalhar_igual_a_todos_contra_todos():
    rng = np.random.default_rng(11)
    P = np.round(rng.uniform(0, 10, (1500, 3)), 1)            # muitos rótulos no mesmo ponto / célula
    val = rng.integers(3, 30, len(P))
    for dist in (0.3, 1.0, 2.5):
        assert VistaMixin._espalhar(P, val, dist) == _espalhar_todos_contra_todos(P, val, dist)
