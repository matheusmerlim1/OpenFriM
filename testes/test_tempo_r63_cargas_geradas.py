"""Tempo r63 (4): cargas geradas pelo SAP2000 (vento/sismo automáticos) a partir do modelo engastado — o ajuste do
diagrama de cada elemento sem os invólucros de np.polyfit/polyder/polyval (nucleo/sap_cargas_geradas): os MESMOS
números bit a bit (e o mesmo tipo) que a conta antiga, copiada abaixo, em tabelas sintéticas no formato do SAP2000
(estações fora de ordem, elementos de barra, componentes ausentes, zeros com sinal, estações coincidentes)."""
import collections
import random
import warnings

import numpy as np

from nucleo import sap_cargas_geradas as CG


def _antigo(casos, R, F, J):
    barras, nos = [], []
    grupos = collections.defaultdict(list)
    for r in F:
        if r.get("OutputCase") in casos:
            grupos[(r["OutputCase"], r["Frame"], r.get("FrameElem", ""))].append(r)
    for (c, f, _), rs in grupos.items():
        rs.sort(key=lambda r: r["Station"])
        x = np.array([r["Station"] for r in rs], float)
        if len(x) < 2 or x[-1] - x[0] < 1e-9:
            continue
        for comp in ("P", "V2", "V3"):
            V = np.array([r.get(comp, 0.0) for r in rs], float)
            g = min(2, len(x) - 1)
            cf = np.polyfit(x - x[0], V, g)
            dv = np.polyder(cf)
            q0, q1 = -np.polyval(dv, 0.0), -np.polyval(dv, x[-1] - x[0])
            if max(abs(q0), abs(q1)) > 1e-9:
                barras.append({"LoadPat": casos[c], "Frame": f, "Comp": comp, "X0": x[0], "X1": x[-1], "Q0": q0,
                               "Q1": q1})
    soma = collections.defaultdict(lambda: np.zeros(6))
    for r in R:
        if r.get("OutputCase") in casos:
            soma[(r["OutputCase"], r["Joint"])] -= [r[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
    for r in J:
        if r.get("OutputCase") in casos:
            soma[(r["OutputCase"], r["Joint"])] += [r[k] for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
    for (c, j), v in soma.items():
        if np.abs(v[:3]).max() > 1e-3 or np.abs(v[3:]).max() > 1e-1:
            nos.append({"LoadPat": casos[c], "Joint": j, **dict(zip(("F1", "F2", "F3", "M1", "M2", "M3"), v.tolist()))})
    return barras, nos


def _tabelas(semente, n=300):
    rnd = random.Random(semente)
    casos = {"@gerada_W0": "W0", "@gerada_W45": "W45"}
    F, R, J = [], [], []
    for fr in range(n):
        L = rnd.choice([1000.0, 2500.0, rnd.uniform(100, 6000)])
        ns = rnd.choice([2, 3, 3, 5, 7])
        for c in list(casos) + ["OUTRO"]:
            for e in rnd.choice([[""], ["1", "2"]]):
                x0 = rnd.choice([0.0, L / 2])
                st = [x0 + L / 2 * k / (ns - 1) for k in range(ns)]
                if rnd.random() < 0.03:
                    st = [x0] * ns                                  # comprimento nulo: fora
                elif ns == 3 and rnd.random() < 0.05:
                    st = [x0, x0 + 1e-7, x0 + L]                    # quase coincidentes: mal condicionado
                a, b, d = (rnd.uniform(-1, 1) for _ in range(3))
                for s in rnd.sample(st, len(st)):
                    r = {"OutputCase": c, "Frame": str(fr), "FrameElem": e, "Station": s}
                    for comp in CG.COMPS:
                        u = rnd.random()
                        v = 0.0 if u < 0.15 else -0.0 if u < 0.2 else a * s * s * 1e-3 + b * s + d * 1e3
                        if rnd.random() > 0.05:
                            r[comp] = v
                    F.append(r)
            for jn in (2 * fr, 2 * fr + 1):
                R.append({"OutputCase": c, "Joint": str(jn), **{k: rnd.uniform(-1e3, 1e3) for k in CG.REACOES}})
                J.append({"OutputCase": c, "Joint": str(jn), **{k: rnd.uniform(-1e3, 1e3) for k in CG.REACOES}})
    return casos, R, F, J


def _txt(lst):
    return [tuple((k, type(v).__name__, repr(v)) for k, v in d.items()) for d in lst]


def test_igual_bit_a_bit_a_conta_antiga():
    for semente in (1, 2, 3):
        casos, R, F, J = _tabelas(semente)
        with warnings.catch_warnings(record=True) as wa:
            warnings.simplefilter("always")
            b0, n0 = _antigo(casos, R, [dict(r) for r in F], J)
        with warnings.catch_warnings(record=True) as wn:
            warnings.simplefilter("always")
            b1, n1 = CG.barras(casos, [dict(r) for r in F]), CG.nos(casos, R, J)
        assert b0 and n0 and _txt(b0) == _txt(b1) and _txt(n0) == _txt(n1)
        assert len([w for w in wa if "poorly" in str(w.message)]) == len([w for w in wn if "poorly" in str(w.message)])


def test_carga_linear_exata():
    casos = {"@gerada_W": "W"}
    F = [{"OutputCase": "@gerada_W", "Frame": "7", "Station": s, "P": 0.0, "V2": 3.0 - 0.002 * s - 1e-6 * s * s,
          "V3": 0.0} for s in (2000.0, 0.0, 1000.0)]
    b = CG.barras(casos, F)
    assert [x["Comp"] for x in b] == ["V2"]
    assert abs(b[0]["Q0"] - 0.002) < 1e-12 and abs(b[0]["Q1"] - 0.006) < 1e-12
    assert type(b[0]["Q0"]) is np.float64 and type(b[0]["X0"]) is np.float64
