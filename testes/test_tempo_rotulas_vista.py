"""Rótulas e molas das pontas de barra (rodada 7 de tempo, 23/dez): as pontas rotuladas sem mola numa conta só
(o andaime grande tem milhares); os mesmos pontos, na mesma ordem, bit a bit, que o laço barra a barra de antes."""
from types import SimpleNamespace

import numpy as np

from interface.janela import simbolos_molas as SM


def _geometria_antiga(m, tam: float) -> tuple[list, list, list]:
    """O laço de antes (até a rodada 6), para comparar."""
    rot, zig, ks = [], [], []
    for b in m.barras.values():
        rel = {"I": tuple(b.get("rel_i") or ()), "J": tuple(b.get("rel_j") or ())}
        if not (rel["I"] or rel["J"]):
            continue
        pi, pj = (np.asarray(m.juntas[b[x]], float) for x in ("i", "j"))
        L = float(np.linalg.norm(pj - pi))
        if L < 1e-9:
            continue
        molas = b.get("mola") or {}
        comp = min(0.05 * tam, 0.3 * L)                    # trecho da ponta ocupado pelo símbolo
        for ponta, p0, u in (("I", pi, (pj - pi) / L), ("J", pj, (pi - pj) / L)):
            if not rel[ponta]:
                continue
            com_mola = [r for r in rel[ponta] if float(molas.get(r, 0.0) or 0.0) > 0]
            if len(com_mola) < len(rel[ponta]):            # alguma liberação livre: rótula
                rot.append(p0 + u * (0.25 * comp if not com_mola else 1.2 * comp))
            if com_mola:
                n = SM._perpendicular(u) * 0.22 * comp
                s = np.linspace(0.15 * comp, comp, SM.DENTES + 1)
                pts = [p0 + u * 0.05 * comp]
                pts += [p0 + u * t + (n if k % 2 else -n) * (0 < k < SM.DENTES) for k, t in enumerate(s)]
                pts.append(p0 + u * 1.05 * comp)
                zig.append(np.array(pts))
                ks.append(p0 + u * 0.6 * comp + 2.5 * n)
    return rot, zig, ks


def _modelo():
    rng = np.random.default_rng(5)
    J = {k: rng.normal(size=3) * 2e3 for k in range(1, 80)}
    J[80] = J[1].copy()                                       # barra de comprimento zero (fica de fora)
    barras = {}
    for f in range(1, 300):
        b = {"i": int(rng.integers(1, 80)), "j": int(rng.integers(1, 81))}
        if b["i"] == b["j"]:
            b["j"] = 80
        r = rng.integers(0, 6)
        if r == 1:
            b["rel_i"] = ["M2", "M3"]
        elif r == 2:
            b["rel_j"] = ("M3",)
        elif r == 3:
            b["rel_i"], b["rel_j"] = ["T"], ["M2", "M3"]
        elif r == 4:
            b["rel_i"], b["mola"] = ["M2", "M3"], {"M3": 1e6}
        elif r == 5:
            b["rel_j"], b["mola"] = ["M2"], {"M2": 0.0}
        barras[f] = b
    barras[400] = {"i": 1, "j": 80, "rel_i": ["M3"]}
    return SimpleNamespace(juntas=J, barras=barras)


def _b(lst):
    return [np.asarray(x).tobytes() for x in lst]


def test_geometria_igual_ao_laco_antigo():
    m = _modelo()
    for tam in (50.0, 3000.0, 1e5):
        a, b = _geometria_antiga(m, tam), SM.geometria(m, tam)
        for xa, xb in zip(a, b):
            assert _b(xa) == _b(xb)
        assert len(a[0]) > 100 and a[1]


def test_sem_liberacao_nada():
    m = SimpleNamespace(juntas={1: np.zeros(3), 2: np.ones(3)}, barras={1: {"i": 1, "j": 2}})
    assert SM.geometria(m, 10.0) == ([], [], [])
