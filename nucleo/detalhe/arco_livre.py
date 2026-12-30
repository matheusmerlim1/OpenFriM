"""Arco do ângulo longe das setas dos rótulos (rodada 8b, 29/dez — coordenador: "basket E: a seta do Item 7 encosta no
arco 50,3°"; "CT K: a seta do Item 43 fica junto da ponta do arco 54,5°").

marcar(v, angs): guarda na vista o que as chamadas evitam do ângulo — v.evitar_pontas (pontas das setas do arco),
v.linhas_ang (arco, setas e a caixa do texto; as pernas não) e v.caixas_ang (a caixa do texto);
afastar(v, rots, sols, angs): o rótulo que, depois de todo o resto, ainda tem a seta a menos de 3 mm do arco de um
ângulo (ou a chamada cruzando o arco) leva o arco para outro raio (o mais perto do atual) onde nenhuma seta fica
perto dele nem chamada o cruza, o texto do ângulo não cai sobre linha (nem no círculo do detalhe) nem sobre outra
chamada."""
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


def eixo_nas_pernas(v, angs: list) -> None:
    """30/dez (basket E: "linha fina contínua da diagonal até o centro do nó, passando pelo banzo"): a perna do ângulo
    que corre sobre a linha de centro da peça não se desenha (cheia, cobria o traço-ponto) — c["eixo_ate"] = quanto
    do vértice para fora, em cada perna, as linhas de centro (emendadas: a viga dividida no nó, CT H) já cobrem (mm
    do papel; o trecho escondido atrás de outra peça conta — a perna também não passa por cima dela)."""
    E = (np.asarray(v.geo.eixos, float).reshape(-1, 2, 2) - [v.cx, v.cy]) / v.escala
    for c in angs:
        if c.get("tipo") != "dang":
            continue
        o = np.asarray(c["pts"][0], float)
        ate = []
        for p in c["pts"][1:3]:
            u = np.asarray(p, float) - o
            u = u / max(float(np.hypot(*u)), 1e-12)
            t = (E - o) @ u                                          # (n, 2): ao longo da perna
            d = np.abs((E - o) @ np.array([-u[1], u[0]]))           # (n, 2): fora dela
            fim = 0.0
            for a, b in sorted((float(x.min()), float(x.max())) for x in t[d.max(1) < 0.05]):
                if a > fim + 0.05:
                    break
                fim = max(fim, b)
            ate.append(fim)
        c["eixo_ate"] = tuple(ate)


def marcar(v, angs: list) -> None:
    eixo_nas_pernas(v, angs)
    v.evitar_pontas = [tuple(p[1][0]) for c in angs for p in _prims(v, c) if p[0] == "p"]
    v.linhas_ang = [s for c in angs for s in linhas(v, c)]
    from nucleo.detalhe import ocupacao as OC                 # o texto do ângulo: a chamada não passa nele (basket C)
    v.caixas_ang = [r for r in (OC.caixa([p for p in _prims(v, c) if p[0] == "t"]) for c in angs) if r is not None]


def _arco(v, c) -> np.ndarray:
    """Arco, setas e caixa do texto (o que a seta de um rótulo não pode ter a menos de 3 mm)."""
    return np.asarray(linhas(v, c), float).reshape(-1, 2, 2)


def afastar(v, rots: list, sols: list, angs: list, ocup=(), cotas=()) -> None:
    from nucleo.detalhe import detalhe_lugar as DL
    from nucleo.detalhe.conferir_chamadas import linhas_vista, textos_sobre
    from nucleo.detalhe.conferir_textos import _caixas
    from nucleo.detalhe import aparar as AP
    polis = AP.polis_papel(v)
    todos, angs = angs, [c for c in angs if c.get("tipo") == "dang" and c.get("lado") is not None]
    if not angs or not any(c.get("ponta") is not None for c in rots):
        return
    L = linhas_vista(v)                 # + as linhas das cotas (30/dez, basket F: o "50,3°" na linha de chamada do 156)
    L = np.concatenate([L, np.asarray(cotas, float).reshape(-1, 2, 2)]) if len(cotas) else L
    rmax = float(getattr(v, "circulo", 0.0) or 0.0) / v.escala or None
    txt = list(ocup or ()) + [r for c in rots if c.get("pos") is not None for r in CLV._caixas_rot(c)]
    from nucleo.detalhe.angulo_lugar import FORA_S
    fs = [None] + ([(ld, x) for ld in (1, -1) for x in FORA_S] if rmax else [])   # texto fora do setor (CT H)
    rs = [(r, f) for r in DL.R_ANG + (DL.R_EXTRA if rmax else ()) for f in fs]     # os grandes: dentro do círculo
    mudou = False

    def ruim(A) -> bool:              # 30/dez (basket E, Item 7 à esquerda): nem a chamada cruzando o arco
        return any(CL.perto(c["ponta"], (np.zeros((0, 2)), A)) for c in rots if c.get("ponta") is not None) or \
            any(DL.cruzamentos(c["ponta"], c["pos"], A).any() for c in rots
                if c.get("pos") is not None and c.get("ponta") is not None)

    def cabe(c, op, outros) -> bool:  # o texto do ângulo fora das linhas e das chamadas; o arco dentro do círculo
        r = _por(c, op)
        A = _arco(v, c)
        ch = [(tuple(o["ponta"]), tuple(o["pos"])) for o in rots + sols if o.get("pos") is not None]
        cx = _caixas(_prims(v, c))
        if textos_sobre(v, c, L) or any(DL.seg_ret(a, b, q) for a, b in ch for q in cx) \
                or any(q.cruza(t, 0.3) for q in cx for t in outros) \
                or any(AP._no_poli(((q.x + q.x2) / 2, (q.y + q.y2) / 2), P) for q in cx for P in polis):
            return False                # nem dentro de uma peça (30/dez, basket F: o "50,3°" dentro do banzo)
        return not (rmax and (float(np.abs(A).max()) > rmax or ((r in DL.R_EXTRA or op[1]) and float(
            np.hypot(*A.reshape(-1, 2).T).max()) > rmax - (2.0 if r in DL.R_EXTRA else 0.0))))
    for c in angs:
        if not ruim(_arco(v, c)):
            continue
        op0 = (float(c["lado"]), c.get("txt_fora"))
        meu = _caixas(_prims(v, c))
        outros = [t for t in txt if not any(abs(t.x - m.x) + abs(t.y - m.y) < 0.05 for m in meu)]
        rs_c = sorted(rs, key=lambda op: (bool(op[1]) != bool(op0[1]), abs(op[0] - op0[0]), op[1] or (0, 0)))
        for op in rs_c:
            if cabe(c, op, outros) and not ruim(_arco(v, c)):
                mudou = True
                break
        else:
            _por(c, op0)
            mudou = _com_pontas(v, c, rots, sols, ocup, todos, rs_c, ruim, lambda op: cabe(c, op, outros)) or mudou
    if mudou:
        marcar(v, todos)


def _com_pontas(v, c, rots, sols, ocup, angs, rs, ruim, cabe) -> bool:
    """30/dez (basket E: o "Item 7" vem pela esquerda e, no meio da diagonal, a seta fica no arco ou a chamada o
    cruza em todos os raios): outro raio junto com outro ponto do meio da peça para as chamadas ruins — só se a nota
    das chamadas (cruzamentos, peças, setas perto, arco) não piora."""
    op0 = (float(c["lado"]), c.get("txt_fora"))
    antes = [(o, o.get("ponta")) for o in rots]
    marcar(v, angs)
    n0 = CLV._Ctx(v, rots, sols, ocup, angs).nota()
    for op in rs:
        if not cabe(op):
            continue
        marcar(v, angs)
        X = CLV._Ctx(v, rots, sols, ocup, angs)
        A = _arco(v, c)
        for o in rots:
            if o.get("barra") in X.pts and o.get("pos") is not None and ruim_um(o, A):
                X.escolher(o)
        if not ruim(A) and cabe(op) and X.nota() <= n0:
            return True
        for o, p in antes:
            o["ponta"] = p
    _por(c, op0)
    marcar(v, angs)
    return False


def _por(c, op) -> float:
    """Raio e lugar do texto (no meio do setor ou fora dele) do ângulo c."""
    c["lado"] = op[0]
    if op[1]:
        c["txt_fora"] = op[1]
    else:
        c.pop("txt_fora", None)
    return op[0]


def ruim_um(o, A) -> bool:
    from nucleo.detalhe import detalhe_lugar as DL
    return bool(CL.perto(o["ponta"], (np.zeros((0, 2)), A)) or DL.cruzamentos(o["ponta"], o["pos"], A).any())
