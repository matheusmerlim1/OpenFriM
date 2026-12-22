"""Geometria do desenho interativo da sapata (22/dez): função pura esquema(v, W, H, medir) que devolve as primitivas
em pixels — planta (A × B, pilar a0 × b0, topo do chanfro, barras nas duas direções com a quantidade real) e corte
ao longo de A (sapata reta ou chanfrada, pedestal, pilar, nível do terreno com o aterro, armadura inferior com
ganchos, malha superior, arranques e, depois da análise, o diagrama de tensões no solo da combinação que governa,
com a zona sem contato). Cotas: A, B, a0, b0, h, h0, hs, hp. Mesmo formato de interface/chumbador_esquema (ilustrativo,
não é desenho de norma); primitivas extras: {"t": "area", "e": estilo, "p": [...], "alfa"} (polígono cheio) e "alfa"
(0–1) em qualquer primitiva (barras que entram/saem). v["destaque"] = nome da cota realçada (campo em foco)."""
from __future__ import annotations

from interface.chumbador_esquema import _Esquema, _Vista, _n
from nucleo import sapatas_dados as D

TOPO_PLANTA = 0.46
MAX_BARRAS = 40                  # barras desenhadas por direção (acima disso, uma a cada k)
FOLGA_COTA = 5                   # px a mais entre o traço da cota e o texto (o realce largo não cobre o texto)


def _xs(s: dict, k: str) -> list[float]:
    """Posições (mm, do centro) das barras da direção k ("a": paralelas a A, espalhadas em B)."""
    larg = (s["B"] if k == "a" else s["A"]) - 2 * s["c_lat"]
    n = D.n_barras(s, k)
    passo = max(1, -(-n // MAX_BARRAS))
    return [-larg / 2 + i * larg / (n - 1) for i in range(0, n, passo)] if n > 1 else [0.0]


def esquema(v: dict, W: float, H: float, medir=None) -> list[dict]:
    try:
        s = D.normalizar({k: v[k] for k in D.PADRAO if k in v})
    except ValueError:
        s = dict(D.PADRAO)
    E = _Esquema(W, H, medir)
    a0 = float(v.get("a0_ef") or s["a0"] or 400.0)
    b0 = float(v.get("b0_ef") or s["b0"] or 400.0)
    m = 8.0
    leg = _linhas(E, D.texto_armadura(s), W - 2 * m)          # legenda em quantas linhas couber
    hp = E.th * (len(leg) + 0.3)
    topo = m + 2 * E.th + 20                                   # faixa do título e, abaixo dela, a da cota a0
    folga = 10 + 4 + FOLGA_COTA + 2                            # traço da cota + afastamento do texto
    esq = folga + max(E.medir(t)[0] for t in (f"b0 = {_n(b0)}", f"h0 = {_n(s['h0'])}", f"aterro {_n(s['hs'])}"))
    dir_ = folga + max(E.medir(t)[0] for t in (f"B = {_n(s['B'])}", f"h = {_n(s['h'])}"))
    larg = max(W - 2 * m - esq - dir_, 40.0)
    _planta(E, v, s, a0, b0, (m + esq, topo, larg, H * TOPO_PLANTA - topo - E.th - 22))
    y0 = H * TOPO_PLANTA + 4
    _corte(E, v, s, a0, b0, (m + esq, y0 + E.th + 4, larg, H - y0 - E.th - hp - 10))
    for i, t in enumerate(leg):
        E.texto("legenda" + (str(i + 1) if i else ""), t, m, H - hp + i * E.th, (0, 0, W, H), "d")
    _afastar(E.prims, W, H)
    for pr in E.prims:
        if pr["t"] == "cota" and pr.get("nome") == v.get("destaque"):
            pr["destaque"] = float(v.get("pulso", 1.0))
    return E.prims


def _planta(E, v, s, a0, b0, caixa):
    A, B = s["A"], s["B"]
    bx, by, bw, bh = caixa
    E.texto("titulo_planta", f"Planta — {_n(A)} × {_n(B)} mm", bx, by - 2 * E.th - 18, (0, 0, E.W, E.H), "d")
    V = _Vista(caixa, -A / 2, A / 2, -B / 2, B / 2, False)
    E.add("ret", e="concreto", r=(V.x(-A / 2), V.y(B / 2), A * V.k, B * V.k))
    if s["h0"] < s["h"]:
        at, bt = min(A, a0 + 2 * D.FOLGA_TOPO), min(B, b0 + 2 * D.FOLGA_TOPO)
        E.add("poli", e="divisa", p=[(V.x(-at / 2), V.y(bt / 2)), (V.x(at / 2), V.y(bt / 2)),
                                     (V.x(at / 2), V.y(-bt / 2)), (V.x(-at / 2), V.y(-bt / 2)),
                                     (V.x(-at / 2), V.y(bt / 2))])
        for sx in (-1, 1):
            for sy in (-1, 1):
                E.add("poli", e="divisa", p=[(V.x(sx * A / 2), V.y(sy * B / 2)), (V.x(sx * at / 2), V.y(sy * bt / 2))])
    alfa = float(v.get("alfa_barras", 1.0))
    xa = A / 2 - s["c_lat"]
    for y in _xs(s, "a"):
        E.add("poli", e="arm", p=[(V.x(-xa), V.y(y)), (V.x(xa), V.y(y))], alfa=alfa)
    yb = B / 2 - s["c_lat"]
    for x in _xs(s, "b"):
        E.add("poli", e="arm_b", p=[(V.x(x), V.y(-yb)), (V.x(x), V.y(yb))], alfa=alfa)
    ap, bp = (s["ap"], s["bp"]) if s["ped"] else (a0, b0)
    if s["ped"]:
        E.add("ret", e="pedestal", r=(V.x(-ap / 2), V.y(bp / 2), ap * V.k, bp * V.k))
    E.add("ret", e="pilar", r=(V.x(-a0 / 2), V.y(b0 / 2), a0 * V.k, b0 * V.k))
    yb0 = V.y(-B / 2) + 10
    _cota(E, "A", (V.x(-A / 2), yb0), (V.x(A / 2), yb0), f"A = {_n(A)}", caixa_txt(E), "abaixo",
           ref=[(V.x(-A / 2), V.y(-B / 2)), (V.x(A / 2), V.y(-B / 2))])
    xr = V.x(A / 2) + 10
    _cota(E, "B", (xr, V.y(B / 2)), (xr, V.y(-B / 2)), f"B = {_n(B)}", caixa_txt(E), "dir",
           ref=[(V.x(A / 2), V.y(B / 2)), (V.x(A / 2), V.y(-B / 2))])
    yt = V.y(B / 2) - 8
    _cota(E, "a0", (V.x(-a0 / 2), yt), (V.x(a0 / 2), yt), f"a0 = {_n(a0)}", caixa_txt(E), "acima")
    xl = V.x(-A / 2) - 10
    _cota(E, "b0", (xl, V.y(b0 / 2)), (xl, V.y(-b0 / 2)), f"b0 = {_n(b0)}", caixa_txt(E), "esq",
           ref=[(V.x(-a0 / 2), V.y(b0 / 2)), (V.x(-a0 / 2), V.y(-b0 / 2))])


def _linhas(E, texto: str, largura: float) -> list[str]:
    """Quebra a legenda nos " + " (e no " / ") para caber na largura."""
    partes = texto.replace(" / ", " /\0").replace(" + ", "\0+ ").split("\0")
    out = [partes[0]]
    for p in partes[1:]:
        junto = out[-1] + " " + p
        if E.medir(junto)[0] <= largura:
            out[-1] = junto
        else:
            out.append(p)
    return out


def _cota(E, *a, **k):
    """Cota com o texto FOLGA_COTA px mais longe do traço."""
    E.cota(*a, **k)
    pr = E.prims[-1]
    (x1, y1), (x2, y2) = pr["p"]
    rx, ry, w, h = pr["rect"]
    if abs(x1 - x2) < 0.5:                                      # vertical: texto à esquerda ou à direita
        rx += FOLGA_COTA if rx >= x1 else -FOLGA_COTA
    else:
        ry += FOLGA_COTA if ry >= y1 else -FOLGA_COTA
    pr["rect"] = (min(max(rx, 0.0), E.W - w), min(max(ry, 0.0), E.H - h), w, h)


def _cruza(a, b) -> bool:
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])


def _afastar(prims, W, H) -> None:
    """Textos (títulos, cotas, σmax, legenda) que se tocam: o de depois anda ao longo do seu traço (cota vertical:
    para cima/baixo; horizontal e texto solto: para baixo/cima e depois para o lado) até ficar livre e dentro."""
    feitos = []
    for pr in prims:
        if "rect" not in pr:
            continue
        x, y, w, h = pr["rect"]
        passos = [(0, 0)] + [(0, s * k) for k in range(3, 400, 3) for s in (1, -1)]
        passos += [(s * k, 0) for k in range(3, 400, 3) for s in (1, -1)]
        for dx, dy in passos:
            r = (x + dx, y + dy, w, h)
            if r[0] >= 0 and r[1] >= 0 and r[0] + w <= W and r[1] + h <= H and not any(_cruza(r, f) for f in feitos):
                pr["rect"] = r
                break
        feitos.append(pr["rect"])


def caixa_txt(E):
    return (0, 0, E.W, E.H)


def _corte(E, v, s, a0, b0, caixa):
    A, h, h0, hs = s["A"], s["h"], s["h0"], s["hs"]
    hp = s["hp"] if s["ped"] else 0.0
    ap = s["ap"] if s["ped"] else a0
    pil = max(0.35 * (h + hp), 250.0)
    pres = v.get("pressao")
    fundo = 0.30 * (h + hp + hs) if pres else 0.0
    bx, by, bw, bh = caixa
    E.texto("titulo_corte", "Corte ao longo de A", bx, by - E.th - 2, (0, 0, E.W, E.H), "d")
    V = _Vista(caixa, -A / 2, A / 2, -fundo, h + hp + max(hs, pil) + 40, False)
    E.add("ret", e="solo", r=(V.x(-A / 2) - 14, V.y(h + hs), A * V.k + 28, (h + hs) * V.k))
    at = min(A, a0 + 2 * D.FOLGA_TOPO)
    E.add("area", e="concreto", p=[(V.x(-A / 2), V.y(0)), (V.x(A / 2), V.y(0)), (V.x(A / 2), V.y(h0)),
                                   (V.x(at / 2), V.y(h)), (V.x(-at / 2), V.y(h)), (V.x(-A / 2), V.y(h0))])
    if s["ped"]:
        E.add("ret", e="pedestal", r=(V.x(-ap / 2), V.y(h + hp), ap * V.k, hp * V.k))
    E.add("ret", e="pilar", r=(V.x(-a0 / 2), V.y(h + hp + pil), a0 * V.k, pil * V.k))
    E.quebra_h(V.x(-a0 / 2) - 4, V.x(a0 / 2) + 4, V.y(h + hp + pil))
    E.add("poli", e="terreno", p=[(V.x(-A / 2) - 14, V.y(h + hs)), (V.x(A / 2) + 14, V.y(h + hs))])
    _armadura(E, V, v, s, A, h, hp)
    xd = V.x(A / 2) + 10
    _cota(E, "h", (xd, V.y(0)), (xd, V.y(h)), f"h = {_n(h)}", caixa_txt(E), "dir",
           ref=[(V.x(at / 2), V.y(h)), (V.x(A / 2), V.y(0))])
    if h0 < h:
        xe = V.x(-A / 2) - 10
        _cota(E, "h0", (xe, V.y(0)), (xe, V.y(h0)), f"h0 = {_n(h0)}", caixa_txt(E), "esq",
               ref=[(V.x(-A / 2), V.y(0)), (V.x(-A / 2), V.y(h0))])
    if hs > 0:                                                  # aterro à esquerda: não disputa lugar com h
        xh = V.x(-A / 2) - 10
        _cota(E, "hs", (xh, V.y(h)), (xh, V.y(h + hs)), f"aterro {_n(hs)}", caixa_txt(E), "esq")
    if hp > 0:
        xp = V.x(-ap / 2) - 8
        _cota(E, "hp", (xp, V.y(h)), (xp, V.y(h + hp)), f"hp = {_n(hp)}", caixa_txt(E), "esq")
    if pres:
        _pressao(E, V, v, s, pres, fundo)


def _armadura(E, V, v, s, A, h, hp):
    alfa = float(v.get("alfa_barras", 1.0))
    ci, cl = s["c_inf"], s["c_lat"]
    ya = ci + s["phi_a"] / 2
    xa = A / 2 - cl
    gancho = min(10 * s["phi_a"], s["h0"] - 2 * ci) if s["gancho"] else 0.0
    pts = [(V.x(-xa), V.y(ya))]
    if gancho > 0:
        pts = [(V.x(-xa), V.y(ya + gancho))] + pts + [(V.x(xa), V.y(ya)), (V.x(xa), V.y(ya + gancho))]
    else:
        pts.append((V.x(xa), V.y(ya)))
    E.add("poli", e="arm", p=pts, alfa=alfa)
    yb = ci + s["phi_a"] + s["phi_b"] / 2
    for x in _xs(s, "b"):
        E.add("circ", e="arm_b", c=(V.x(x), V.y(yb)), r=max(1.6, s["phi_b"] / 2 * V.k), alfa=alfa)
    if s["sup"]:
        ys = s["h0"] - ci
        E.add("poli", e="arm_sup", p=[(V.x(-xa), V.y(ys)), (V.x(xa), V.y(ys))], alfa=alfa)
    if s["n_arr"] > 0 and s["phi_arr"] > 0:
        a0 = float(v.get("a0_ef") or s["a0"] or 400.0)
        for x in (-a0 / 2 + 50, a0 / 2 - 50):
            E.add("poli", e="arm", p=[(V.x(x + (-60 if x < 0 else 60)), V.y(ya + s["phi_a"])),
                                      (V.x(x), V.y(ya + s["phi_a"])), (V.x(x), V.y(h + hp + 200))], alfa=alfa)


def _pressao(E, V, v, s, pres, fundo):
    """Diagrama σ(x) sob a base (escala própria), crescendo com v["t_pressao"]; zona sem contato hachurada."""
    a, b, _ = pres["plano"]
    A = s["A"]
    t = float(v.get("t_pressao", 1.0))
    n = 24
    xs = [-A / 2 + A * i / n for i in range(n + 1)]
    sig = [max(a + b * x / 1e3, 0.0) for x in xs]
    smax = max(max(sig), 1e-9)
    esc = 0.85 * fundo / smax * t
    pts = [(V.x(xs[0]), V.y(0))] + [(V.x(x), V.y(-sg * esc)) for x, sg in zip(xs, sig)] + [(V.x(xs[-1]), V.y(0))]
    E.add("area", e="pressao", p=pts, alfa=0.85)
    zero = [x for x, sg in zip(xs, sig) if sg <= 0]
    if zero:
        x0, x1 = min(zero), max(zero)
        E.add("area", e="levanta", p=[(V.x(x0), V.y(0)), (V.x(x1), V.y(0)), (V.x(x1), V.y(-0.25 * fundo)),
                                      (V.x(x0), V.y(-0.25 * fundo))], alfa=0.6 * t)
    k = max(range(len(sig)), key=lambda i: sig[i])
    E.texto("sigma", f"σmax = {pres.get('smax', smax):.0f} kPa ({pres.get('combo', '')})".replace(".", ","),
            V.x(xs[k]) + (-6 if k > n // 2 else 6), V.y(-smax * esc / 2), caixa_txt(E), "e" if k > n // 2 else "d")
