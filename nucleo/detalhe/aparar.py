"""Peças aparadas no nó nas vistas de detalhe (rodada 8, 29/dez — "a ponta da diagonal atravessa o banzo").

A barra que CHEGA numa peça contínua termina na FACE dela (corte em ângulo / boca de lobo projetada): o trecho do
contorno dela que entra no contorno da peça que manda (e o que passa além) sai do desenho, e a ponta dela (tampa)
some — o fechamento é a própria face da outra peça. Quem manda num nó, entre duas barras que se encontram nele:
  1. a que passa pelo nó (o nó no meio dela, ou a ponta continua na mesma peça — tampa aberta);
  2. a de seção maior (raio do contorno da seção, folga FOLGA_SECAO);
  3. com a mesma seção, a alinhada com X/Y/Z (montante, banzo) sobre a inclinada (diagonal) e a vista de topo
     sobre a que chega no plano (30/dez, galpão E: as vigas U 100 terminavam no eixo, por cima da aba do U de topo).
Duas que passam pelo nó (viga contínua × pilar): o pilar interrompe a viga (corta()).
Barras paralelas e barras vistas de topo (as que chegam de frente para quem vê) não se aparam. A linha de eixo fica
inteira (ela vai até o ponto de trabalho, "ajustar no eixo do nó").

aparar(geo, g3d) → a VistaGeo aparada, com geo.aparadas = [(barra que chega, barra que manda, contorno 2D da que
manda)] para a conferência dentro() ("linha de peça dentro de outra peça")."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from nucleo.detalhe import projecao as P

TOL = 1.0              # mm do modelo: ponta da barra a até (raio da seção + TOL) do eixo da outra = no nó dela
FOLGA_SECAO = 1.0      # mm: seções que diferem menos que isto são "iguais"
PARALELA = 0.98        # |cos| entre as barras acima disto: paralelas (não se aparam)
EPS = 0.05             # mm do modelo: em cima da face não é "dentro"


def _casco(p: np.ndarray) -> np.ndarray:
    """Contorno convexo (anti-horário) dos pontos 2D."""
    p = np.unique(np.round(np.asarray(p, float), 4), axis=0)
    if len(p) < 3:
        return p
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def meia(pts):
        h = []
        for q in pts:
            while len(h) >= 2 and P._vet(h[-1] - h[-2], q - h[-2]) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]
    return np.array(meia(p) + meia(p[::-1]))


def dentro_seg(a, b, poli, eps: float = EPS) -> tuple[float, float] | None:
    """(t0, t1) do trecho do segmento a→b dentro do polígono convexo (anti-horário), recuado eps das faces; None
    se não entra (Cyrus–Beck)."""
    if len(poli) < 3:
        return None
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    t0, t1 = 0.0, 1.0
    for k in range(len(poli)):
        p, q = poli[k], poli[(k + 1) % len(poli)]
        e = q - p
        L = float(np.hypot(*e))
        if L < 1e-9:
            continue
        n = np.array([-e[1], e[0]]) / L                    # para dentro (anti-horário)
        num, den = float((a - p) @ n) - eps, float(d @ n)
        if abs(den) < 1e-12:
            if num < 0:
                return None
            continue
        t = -num / den
        if den > 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return None
    return t0, t1


def _dist(p, a, b) -> float:
    ab = b - a
    t = float(np.clip((p - a) @ ab / max(float(ab @ ab), 1e-12), 0.0, 1.0))
    return float(np.linalg.norm(p - (a + t * ab)))


def _dados(geo, g3d):
    idx = {f: k for k, f in enumerate(g3d.barras)}
    r, u = P.base(geo.nome)
    R = np.stack([r, u], axis=1)
    out = []
    for f in geo.barras:
        k = idx.get(f)
        anel = g3d.aneis[k] if k is not None else None
        if anel is None or not len(anel):
            out.append(None)
            continue
        xi, xj = np.asarray(g3d.xi[k], float), np.asarray(g3d.xj[k], float)
        a = xj - xi
        L = float(np.linalg.norm(a))
        anel = np.asarray(anel, float)
        tp = g3d.tampas[k] if k < len(g3d.tampas) else (True, True)
        pw = (anel - xi) @ np.cross(r, u)                                  # para quem vê
        out.append({"xi": xi, "xj": xj, "dir": a / max(L, 1e-12), "L": L, "tampas": tp,
                    "raio": float(np.linalg.norm(anel - xi, axis=1).max()),
                    "alinhada": float(np.abs(a).max()) >= 0.999 * max(L, 1e-12),
                    "topo": float(np.hypot(*(a @ R))) < 0.05 * max(L, 1e-12),         # de frente: o círculo
                    "poli": _casco(np.concatenate([anel @ R, (anel + a) @ R])), "R": R,
                    "w": np.cross(r, u), "frente": float(pw.max()), "tras": float(pw.min())})
    return out


def _passa(b: dict, e: np.ndarray) -> bool:
    """A barra b passa pelo ponto e (no meio dela, ou na ponta que continua na mesma peça)."""
    for x, aberta in ((b["xi"], not b["tampas"][0]), (b["xj"], not b["tampas"][1])):
        if float(np.linalg.norm(e - x)) <= b["raio"] + TOL:
            return aberta
    return True


def manda(a: dict, b: dict, e: np.ndarray) -> bool:
    """b manda em a no nó e (a ponta fechada de a está em e)."""
    if _passa(b, e):
        return True
    if b["raio"] > a["raio"] + FOLGA_SECAO:
        return True
    if abs(b["raio"] - a["raio"]) > FOLGA_SECAO:
        return False
    return (b["alinhada"] and not a["alinhada"]) or (b["topo"] and not a["topo"])     # 30/dez: U de topo (galpão E)


def _vertical(b: dict) -> bool:
    return abs(float(b["dir"][2])) > 0.999


def corta(a: dict, b: dict, e: np.ndarray) -> bool:
    """a continua no nó e (viga que segue do outro lado) mas b, que também passa, a interrompe: o pilar (vertical)
    sobre a horizontal; entre duas não verticais, a de seção maior."""
    if not _passa(b, e) or _vertical(a):
        return False
    return _vertical(b) or b["raio"] > a["raio"] + FOLGA_SECAO or \
        (b["topo"] and abs(b["raio"] - a["raio"]) <= FOLGA_SECAO)     # mesma seção: a vista de topo (EC B)


def pares(geo, g3d) -> list:
    """[(k da barra que chega, ponta 3D, direção 2D para fora do nó, k da que manda)] da vista."""
    return _pares(_dados(geo, g3d))


def _pares(ds) -> list:
    out = []
    for ka, a in enumerate(ds):
        if a is None or a["L"] < 1e-6:
            continue
        for e, o, fechada in ((a["xi"], a["xj"], a["tampas"][0]), (a["xj"], a["xi"], a["tampas"][1])):
            d2 = (o - e) @ a["R"]
            n2 = float(np.hypot(*d2))
            if n2 < 0.05 * a["L"]:                         # chega de frente para quem vê
                continue
            for kb, b in enumerate(ds):
                if kb == ka or b is None or abs(float(a["dir"] @ b["dir"])) > PARALELA:
                    continue
                if _dist(e, b["xi"], b["xj"]) <= b["raio"] + TOL and (manda(a, b, e) if fechada else corta(a, b, e)):
                    out.append((ka, e, d2 / n2, kb))
    return out


def aparar(geo, g3d):
    """A vista com as barras que chegam aparadas na face de quem manda (a mesma geo se nada muda)."""
    cont = np.asarray(geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(geo.dono, int)
    if g3d is None or not len(cont) or len(dono) != len(cont):
        return geo
    ds = _dados(geo, g3d)
    polis = [None if d is None else d["poli"] for d in ds]
    ps = _pares(ds)
    if not ps:
        return replace(geo, polis=polis)
    seg = [s.copy() for s in cont]
    vivo = [True] * len(seg)
    aparadas = []
    por_ponta: dict = {}
    for ka, e, d2, kb in ps:
        por_ponta.setdefault((ka, tuple(np.round(e, 3))), (e, d2, []))[2].append(kb)
    for (ka, _c), (e, d2, kbs) in por_ponta.items():
        e2 = e @ ds[ka]["R"]
        cortes: dict = {}
        for kb in kbs:
            cb = _cortes(seg, dono, ka, e2, d2, ds[kb]["poli"])
            if cb and _na_frente(ds[ka], ds[kb], e, max(cb.values())):
                continue                                   # a que chega passa NA FRENTE da outra: fica inteira
            aparadas.append((geo.barras[ka], geo.barras[kb], ds[kb]["poli"]))
            for i, uc in cb.items():
                cortes[i] = max(uc, cortes.get(i, uc))
        if not cortes:
            continue
        umin = min(cortes.values())
        for i in np.nonzero(dono == ka)[0]:
            a, b = seg[i]
            ua, ub = float((a - e2) @ d2), float((b - e2) @ d2)
            lim = cortes.get(int(i), umin)
            if abs(ub - ua) < 1e-9:                         # tampa / linha de través: some se fica até o corte
                if ua <= lim + EPS:
                    vivo[i] = False
                continue
            if max(ua, ub) <= lim + EPS:
                vivo[i] = False
                continue
            t = (lim - ua) / (ub - ua)
            if 0.0 < t < 1.0:
                p = a + t * (b - a)
                seg[i] = np.array([p, b]) if ub > ua else np.array([a, p])
    k = [i for i in range(len(seg)) if vivo[i]]
    novo = np.array([seg[i] for i in k], float).reshape(-1, 2, 2)
    return replace(geo, contorno=novo, dono=dono[k], aparadas=aparadas, polis=polis)


def _cortes(seg, dono, ka, e2, d2, poli) -> dict:
    """Por linha da barra ka: até onde (u, ao longo de d2 a partir do nó e2) ela entra no contorno poli."""
    out = {}
    for i in np.nonzero(dono == ka)[0]:
        a, b = seg[i]
        tt = dentro_seg(a, b, poli, eps=-EPS)                  # até a face (tangente ao tubo também)
        if tt is not None and tt[1] - tt[0] >= 1e-9:
            out[int(i)] = max(float((a + t * (b - a) - e2) @ d2) for t in tt)
    return out


def _na_frente(a: dict, b: dict, e, u: float) -> bool:
    """A barra a, saindo do nó e, já está toda NA FRENTE da face da frente de b (para quem vê) onde ela sai do
    contorno de b (u no papel do modelo): ela é vista por cima de b — não se apara (skid I: a diagonal fora do
    plano passa diante da viga)."""
    w = a["w"]
    d = a["dir"] if float(np.linalg.norm(a["xi"] - e)) < float(np.linalg.norm(a["xj"] - e)) else -a["dir"]
    proj = float(np.linalg.norm(d @ a["R"]))
    s = u / max(proj, 1e-9)                                     # comprimento 3D até a saída
    return float(d @ w) * s + a["tras"] > b["frente"] + TOL


def dentro(geo, minimo: float = 0.3) -> list[tuple]:
    """Conferência: [(barra que chega, barra que manda)] com linha de contorno da que chega DENTRO do contorno da que
    manda por mais de `minimo` mm do modelo (recuado das faces)."""
    cont = np.asarray(geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(geo.dono, int)
    ix = {f: k for k, f in enumerate(geo.barras)}
    out = []
    for fa, fb, poli in getattr(geo, "aparadas", None) or ():
        ka = ix.get(fa)
        for i in np.nonzero(dono == ka)[0] if ka is not None and len(dono) == len(cont) else ():
            a, b = cont[i]
            tt = dentro_seg(a, b, poli, eps=4 * EPS)
            if tt is not None and (tt[1] - tt[0]) * float(np.hypot(*(b - a))) > minimo:
                out.append((fa, fb))
                break
    return out


def polis_papel(v) -> list:
    """Contornos das peças da vista v no papel (relativos ao centro)."""
    return [(np.asarray(p, float) - [v.cx, v.cy]) / v.escala for p in getattr(v.geo, "polis", None) or ()
            if p is not None and len(p) >= 3]


def _no_poli(p, poli, eps: float = 0.2) -> bool:
    for k in range(len(poli)):
        a, b = poli[k], poli[(k + 1) % len(poli)]
        e = b - a
        if (e[0] * (p[1] - a[1]) - e[1] * (p[0] - a[0])) / max(float(np.hypot(*e)), 1e-12) < eps:
            return False
    return True


def pena_angulo(o, R: float, t1: float, tm: float, caixa, polis) -> float:
    """Ângulo em cima das peças: 4 × (texto dentro de uma peça) + 0,5 × (fração do arco dentro de peças) — o arco
    pode cruzar peça; raio grande demais estica as pernas sobre o resto (galpão C: perna do 47° no símbolo da solda)."""
    if not polis:
        return 0.0
    cx, cy = (caixa.x + caixa.x2) / 2, (caixa.y + caixa.y2) / 2
    txt = any(_no_poli((cx, cy), q) for q in polis)
    ts = np.linspace(t1, 2 * tm - t1, 9)
    arco = sum(any(_no_poli((o[0] + R * np.cos(t), o[1] + R * np.sin(t)), q) for q in polis) for t in ts) / 9
    return 4.0 * txt + 0.5 * arco


def _papel(v, P) -> np.ndarray:
    return (np.asarray(P, float) - [v.cx, v.cy]) / v.escala


def junta(v, fs, no) -> dict | None:
    """Junta da solda no nó `no` (papel): o canto onde a barra que chega encontra a FACE da que manda, do lado do
    maior vão entre as duas — o símbolo vai nesse vão (rodada 8, detalhe E: o símbolo foi para baixo do banzo e a
    seta parou na face de baixo, que não é junta). {"ponta", "dirs", "lado_n", "lado_c"} ou None."""
    ix = {f: k for k, f in enumerate(v.geo.barras)}
    no = np.asarray(no, float)
    cont = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(v.geo.dono, int)
    alts: list = []
    for fa, fb, poli in getattr(v.geo, "aparadas", None) or ():
        if fa not in fs or fb not in fs or fa not in ix or fb not in ix or len(dono) != len(cont):
            continue
        ea = _papel(v, v.geo.eixos[ix[fa]])
        far = ea[0] if np.hypot(*(ea[0] - no)) > np.hypot(*(ea[1] - no)) else ea[1]
        La = float(np.hypot(*(no - far)))
        tt = dentro_seg(far, no, _papel(v, poli), eps=0.0) if La > 1e-6 else None
        if tt is None:
            continue
        dA = (no - far) / La
        j0 = far + tt[0] * (no - far)
        eb = _papel(v, v.geo.eixos[ix[fb]])
        tb = eb[1] - eb[0]
        tb = tb / np.hypot(*tb) if np.hypot(*tb) > 1e-6 else np.array([-dA[1], dA[0]])
        pp = _papel(v, poli)
        qs = [q for s in _papel(v, cont[dono == ix[fa]]) for q in s       # pontas das arestas na face de quem manda
              if min(_dist(q, pp[k], pp[(k + 1) % len(pp)]) for k in range(len(pp))) < 0.3]
        for sg in (1.0, -1.0):
            ts = sg * tb
            ang = float(np.arccos(np.clip(-dA @ ts, -1.0, 1.0)))
            cs = [q for q in qs if float((q - j0) @ ts) > 0]
            if not cs:
                continue
            canto = max(cs, key=lambda q: float((q - j0) @ ts))
            bis = -dA + ts
            bis = bis / max(float(np.hypot(*bis)), 1e-12)
            alts.append((ang, {"ponta": (float(canto[0]), float(canto[1])), "dirs": [tuple(-dA), tuple(ts)],
                               "lado_n": tuple(bis), "lado_c": float(np.cos(ang / 2)) - 0.01}))
    if not alts:
        return None
    alts.sort(key=lambda a: -a[0])                                  # o maior vão primeiro
    return dict(alts[0][1], alts=[a for _ang, a in alts])


def seta_dentro(p, q, polis) -> int:
    """1 se a seta q → p (até 0,6 mm antes da ponta p) passa por dentro de uma peça (chegaria pela face errada)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    L = float(np.hypot(*(p - q)))
    if L < 1e-6:
        return 0
    p2 = p - (p - q) / L * min(0.6, 0.5 * L)
    return int(any(dentro_seg(q, p2, P, eps=0.15) is not None for P in polis))
