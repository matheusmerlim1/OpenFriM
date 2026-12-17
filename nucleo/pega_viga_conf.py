"""Conferência física do Pega viga (nucleo/pega_viga.py): cada tubo da feature — os gerados e os incluídos à mão —
contra as partes do perfil (mesas e alma, pelas medidas reais da seção), e o espaço para os grampos de viga e as
abraçadeiras. O tubo é o cilindro de Ø do tubo com as pontas retas; encostado na chapa (até TOL_COLISAO) não conta."""
from __future__ import annotations

import math

import numpy as np

from nucleo.pega_viga import TOL_COLISAO, _f, _n, geometria, local, partes, segmentos


def _pontos_do_tubo(pa, pb, r: float, passo: float = 5.0, n_giro: int = 16) -> np.ndarray:
    """Pontos (locais) do sólido do tubo de eixo pa–pb e raio r: o eixo e a borda de discos a cada `passo` — as
    pontas são retas (o tubo cortado não sobra meia esfera)."""
    d = pb - pa
    L = float(np.linalg.norm(d))
    u = d / L
    v1 = np.cross(u, [1.0, 0, 0] if abs(u[0]) < 0.9 else [0, 1.0, 0])
    v1 /= np.linalg.norm(v1)
    v2 = np.cross(u, v1)
    th = np.linspace(0.0, 2 * math.pi, n_giro, endpoint=False)
    disco = np.vstack([np.zeros(3), r * (np.cos(th)[:, None] * v1 + np.sin(th)[:, None] * v2)])
    s = np.linspace(0.0, L, max(2, int(math.ceil(L / passo)) + 1))
    return (pa + s[:, None] * u)[:, None, :].repeat(len(disco), 1).reshape(-1, 3) + np.tile(disco, (len(s), 1))


def colisoes(t: dict, segs: list | None = None) -> list[tuple]:
    """[(papel, parte do perfil, penetração mm, atravessa)] de cada tubo (a, b, papel) que entra no perfil (mesas ou
    alma) no trecho da viga — o tubo é o cilindro de Ø do tubo; encostado (até TOL_COLISAO) não conta; penetração =
    quanto da espessura da chapa o tubo ocupa; atravessa = a espessura toda (passa pela chapa)."""
    g = geometria(t)
    segs = segmentos(t) if segs is None else segs
    r, L = g["D"] / 2, g["quadro"][4]
    out = []
    ps = partes(g["sc"])
    passo = min(5.0, min(min(y1 - y0, z1 - z0) for _, y0, y1, z0, z1 in ps) / 3)
    for a, b, papel in segs:
        P = _pontos_do_tubo(local(a, g["quadro"]), local(b, g["quadro"]), r, passo)
        P = P[(P[:, 0] >= 0.0) & (P[:, 0] <= L)]
        if not len(P):
            continue
        for nome, y0, y1, z0, z1 in ps:
            if not (np.minimum.reduce([P[:, 1] - y0, y1 - P[:, 1], P[:, 2] - z0, z1 - P[:, 2]]) > TOL_COLISAO).any():
                continue
            k, lo, hi, o, o0, o1 = (1, y0, y1, 2, z0, z1) if y1 - y0 < z1 - z0 else (2, z0, z1, 1, y0, y1)
            q = P[(P[:, o] > o0 + TOL_COLISAO) & (P[:, o] < o1 - TOL_COLISAO), k]   # na espessura da chapa
            pen = min(float(q.max()), hi) - max(float(q.min()), lo)
            out.append((papel, nome, pen, bool(q.min() <= lo and q.max() >= hi)))
    return out


def avisos(t: dict, segs: list | None = None) -> list[str]:
    """Falta de espaço para o grampo, longarina sem transversal ou no lugar do grampo, transversais juntas demais,
    perfil girado e tubos que batem no perfil (colisoes)."""
    g = geometria(t)
    sc, D, out = g["sc"], g["D"], []
    proj, gr = _f(t, "pv_proj"), _f(t, "pv_grampo")
    if proj < gr:
        out.append(f"sem espaço para o grampo de viga: a transversal passa {proj:g} mm da ponta da mesa e o grampo "
                   f"precisa de {gr:g} mm")
    if _n(t, "pv_n") > 1 and _f(t, "pv_esp") < 2 * D:
        out.append(f"transversais a {_f(t, 'pv_esp'):g} mm: não cabem as abraçadeiras (mín. {2 * D:.0f} mm)")
    for p, q, papel, fila in g["segs"]:
        if papel != "longarina":
            continue
        y0, y1 = g["pontas_dentro" if fila == "longarina dentro" else "pontas"]
        y = p[1]
        if not y0 + D / 2 <= y <= y1 - D / 2:
            out.append(f"longarina a {y:.0f} mm do eixo fica fora das transversais (sem abraçadeira)")
        elif sc["ymin"] - gr - D / 2 < y < sc["ymin"] + D / 2 or sc["ymax"] - D / 2 < y < sc["ymax"] + gr + D / 2:
            out.append(f"longarina a {y:.0f} mm do eixo fica no lugar do grampo de viga")
    e2 = g["quadro"][3]
    if abs(float(e2[2])) < 0.7:
        out.append("viga girada: \"embaixo\"/\"em cima\" seguem o eixo local 2 do perfil")
    vistos = {}
    for papel, nome, pen, passa in colisoes(t, segs):
        x = vistos.get((papel, nome), (0.0, False))
        vistos[(papel, nome)] = (max(pen, x[0]), passa or x[1])
    out += [f"{'transversal' if p == 'travessa' else p} " + (f"atravessa a {nome} do perfil" if passa else
                                                              f"entra {pen:.0f} mm na {nome} do perfil")
            for (p, nome), (pen, passa) in vistos.items()]
    return list(dict.fromkeys(out))
