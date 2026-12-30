"""Arco do ângulo longe das setas dos rótulos (rodada 8b, 29/dez — coordenador: "basket E: a seta do Item 7 encosta no
arco 50,3°"; "CT K: a seta do Item 43 fica junto da ponta do arco 54,5°").

marcar(v, angs): guarda na vista o que as chamadas evitam do ângulo — v.evitar_pontas (pontas das setas do arco) e
v.linhas_ang (arco, setas e a caixa do texto; as pernas não);
afastar(v, rots, sols, angs): o rótulo que, depois de todo o resto, ainda tem a seta a menos de 3 mm do arco de um
ângulo leva o arco para outro raio (o mais perto do atual) onde nenhuma seta fica perto dele, o texto do ângulo não
cai sobre linha (nem no círculo do detalhe) nem sobre outra chamada."""
from __future__ import annotations

import numpy as np

from nucleo.detalhe import chamada_livre as CL, chamada_livrar as CLV


def no_circulo(o, R: float, t1: float, tm: float, r, rmax: float, folga: float = 2.0) -> bool:
    """30/dez (galpão H: o "43°" com o vértice fora do centro ficava só com raios até 22 mm e caía sobre a aresta do
    U): o arco de raio R (de t1 a 2·tm − t1, vértice o) e a caixa r do texto ficam dentro do círculo do detalhe."""
    ts = np.linspace(t1, 2 * tm - t1, 9)
    pts = np.concatenate([np.stack([o[0] + R * np.cos(ts), o[1] + R * np.sin(ts)], axis=1),
                          [(r.x, r.y), (r.x2, r.y), (r.x, r.y2), (r.x2, r.y2)]])
    return bool(np.hypot(*pts.T).max() <= rmax - folga)


def _prims(v, c) -> list:
    from nucleo.detalhe.primitivas import prims_cota
    hw, hh = v.meia
    return prims_cota(c, hw, hh, v.escala, v.cx, v.cy)


def _sem_pernas(c, ps) -> list:
    o = c["pts"][0]
    return [p for p in ps if not (p[0] == "l" and np.hypot(p[1] - o[0], p[2] - o[1]) < 1e-6)]


def linhas(v, c) -> list:
    """Arco, setas e caixa do texto do ângulo c (sem as pernas)."""
    from nucleo.detalhe import ocupacao as OC
    from nucleo.detalhe.conferir_textos import _segs
    ps = _sem_pernas(c, _prims(v, c))
    r = OC.caixa([p for p in ps if p[0] == "t"])
    out = [tuple(map(tuple, y)) for y in _segs([p for p in ps if p[0] != "t"])]
    if r is not None:
        out += [((r.x, r.y), (r.x2, r.y)), ((r.x2, r.y), (r.x2, r.y2)), ((r.x2, r.y2), (r.x, r.y2)),
                ((r.x, r.y2), (r.x, r.y))]
    return out


def marcar(v, angs: list) -> None:
    v.evitar_pontas = [tuple(p[1][0]) for c in angs for p in _prims(v, c) if p[0] == "p"]
    v.linhas_ang = [s for c in angs for s in linhas(v, c)]


def _arco(v, c) -> np.ndarray:
    """Arco, setas e caixa do texto (o que a seta de um rótulo não pode ter a menos de 3 mm)."""
    return np.asarray(linhas(v, c), float).reshape(-1, 2, 2)


def afastar(v, rots: list, sols: list, angs: list, ocup=()) -> None:
    from nucleo.detalhe import detalhe_lugar as DL
    from nucleo.detalhe.conferir_chamadas import linhas_vista, textos_sobre
    angs = [c for c in angs if c.get("tipo") == "dang" and c.get("lado") is not None]
    pontas = [tuple(c["ponta"]) for c in rots if c.get("ponta") is not None]
    if not angs or not pontas:
        return
    L = linhas_vista(v)
    ch = [(tuple(c["ponta"]), tuple(c["pos"])) for c in rots + sols if c.get("pos") is not None]
    rmax = float(getattr(v, "circulo", 0.0) or 0.0) / v.escala or None
    txt = list(ocup or ()) + [r for c in rots if c.get("pos") is not None for r in CLV._caixas_rot(c)]
    rs = DL.R_ANG + (DL.R_EXTRA if rmax else ())         # os grandes: o arco e o texto dentro do círculo (abaixo)
    mudou = False
    for c in angs:
        if not any(CL.perto(p, (np.zeros((0, 2)), _arco(v, c))) for p in pontas):
            continue
        r0 = float(c["lado"])
        from nucleo.detalhe.conferir_textos import _caixas
        meu = _caixas(_prims(v, c))
        outros = [t for t in txt if not any(abs(t.x - m.x) + abs(t.y - m.y) < 0.05 for m in meu)]
        for r in sorted(rs, key=lambda r: abs(r - r0)):
            c["lado"] = r
            A = _arco(v, c)
            if any(CL.perto(p, (np.zeros((0, 2)), A)) for p in pontas) or textos_sobre(v, c, L):
                continue
            cx = _caixas(_prims(v, c))
            if any(DL.seg_ret(a, b, q) for a, b in ch for q in cx) or any(q.cruza(t, 0.3) for q in cx for t in outros):
                continue
            if rmax and (float(np.abs(A).max()) > rmax or
                         (r in DL.R_EXTRA and float(np.hypot(*A.reshape(-1, 2).T).max()) > rmax - 2.0)):
                continue
            mudou = True
            break
        else:
            c["lado"] = r0
    if mudou:
        marcar(v, angs)
