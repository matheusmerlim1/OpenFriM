"""Geometria do desenho interativo da janela do chumbador (22/dez, pedido "adicione uma imagem interativa que
conforme muda os valores a imagem vai alterando"): função pura esquema(v, W, H, medir) que, dos valores da janela
(interface/chumbador_ui.valores()), devolve as primitivas em pixels — planta (placa com a grade linhas × colunas,
ou ressalto ou laje com os chumbadores em volta da barra) e corte (concreto, placa, graute, chumbador com
porca/cabeça, furo do pós-instalado, gancho do vergalhão e o cone de ruptura 1,5·hef tracejado), com as cotas sx,
sy, ca,min, hef, ha, B, L, H e laje. Esquema ilustrativo (não é desenho de norma); não muda cálculo nem dados.

Primitivas (dicts): {"t": "ret", "e": estilo, "r": (x, y, w, h)}; {"t": "poli", "e": estilo, "p": [(x, y), ...]};
{"t": "circ", "e": estilo, "c": (x, y), "r": raio}; {"t": "cota", "nome": ..., "p": [p1, p2], "ref": [r1, r2],
"texto": ..., "rect": (x, y, w, h), "escala": bool}; {"t": "texto", "nome": ..., "texto": ..., "rect": ...}.
Estilos: concreto, laje, placa, graute, aco, furo, barra, cone, quebra, borda. Desenho: interface/chumbador_desenho.
A borda livre da placa fica do lado +X (como em nucleo/chumbadores_geom)."""
from __future__ import annotations

from nucleo import chumbadores_dados as D
from nucleo import chumbadores_geom as G

TOPO_PLANTA = 0.44            # fração da altura para a planta (o resto: corte + legenda)
LEGENDA = "tracejado: cone de ruptura 1,5·hef (ilustrativo)"


def _medir_padrao(t: str) -> tuple[float, float]:
    return 7.0 * len(t), 14.0


def _n(x: float) -> str:
    """Número em mm sem casas desnecessárias, vírgula decimal."""
    return (f"{x:.0f}" if abs(x - round(x)) < 0.05 else f"{x:.1f}").replace(".", ",")


def diametro(v: dict) -> tuple[float, str]:
    """(d mm, texto) do diâmetro escolhido: produto de catálogo ou diâmetro comercial/vergalhão."""
    p, d = v.get("produto"), v.get("d") or D.PADRAO["d"]
    try:
        if p and p != D.TODOS:
            from nucleo import chumbadores_catalogo as K
            return float(K.item(p, d)["d_mm"]), K.texto_tamanho(p, d)
        return float(D.diametro(d)[0]), D.texto_diametro(d)
    except (ValueError, KeyError, TypeError):
        return 16.0, str(d)


class _Vista:
    """Mapeia mundo (mm) → pixels numa caixa, escala única (proporcional), conteúdo centrado."""

    def __init__(self, caixa, x0, x1, y0, y1, y_para_baixo: bool):
        cx, cy, cw, ch = caixa
        ww, wh = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        self.k = max(min(cw / ww, ch / wh), 1e-9)
        self.ox = cx + (cw - ww * self.k) / 2 - x0 * self.k
        self.y0, self.y1, self.baixo = y0, y1, y_para_baixo
        self.oy = cy + (ch - wh * self.k) / 2

    def x(self, x: float) -> float:
        return self.ox + x * self.k

    def y(self, y: float) -> float:
        return self.oy + ((y - self.y0) if self.baixo else (self.y1 - y)) * self.k


class _Esquema:
    def __init__(self, W, H, medir):
        self.W, self.H, self.medir = W, H, medir or _medir_padrao
        self.prims: list[dict] = []
        self.th = self.medir("Ag")[1]

    def add(self, t, **kw):
        self.prims.append({"t": t, **kw})

    def _rect_texto(self, texto, x, y, caixa, ancora):
        """Retângulo do texto com o ponto (x, y) na âncora ('c' centro, 'cb' centro-baixo, 'ct' centro-topo,
        'e' à esquerda do ponto, 'd' à direita), preso dentro da caixa."""
        w, h = self.medir(texto)
        rx = {"e": x - w, "d": x}.get(ancora, x - w / 2)
        ry = {"cb": y - h, "ct": y}.get(ancora, y - h / 2)
        bx, by, bw, bh = caixa
        rx = min(max(rx, bx), bx + bw - w)
        ry = min(max(ry, by), by + bh - h)
        return (rx, ry, w, h)

    def texto(self, nome, texto, x, y, caixa, ancora="d"):
        self.add("texto", nome=nome, texto=texto, rect=self._rect_texto(texto, x, y, caixa, ancora))

    def cota(self, nome, p1, p2, texto, caixa, lado, ref=None, escala=True):
        """Cota entre p1 e p2 (horizontal ou vertical); texto do lado 'acima', 'abaixo', 'esq' ou 'dir'."""
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        ancora, dx, dy = {"acima": ("cb", 0, -2), "abaixo": ("ct", 0, 2), "esq": ("e", -4, 0),
                          "dir": ("d", 4, 0)}[lado]
        self.add("cota", nome=nome, p=[p1, p2], ref=ref or [], texto=texto, escala=escala,
                 rect=self._rect_texto(texto, mx + dx, my + dy, caixa, ancora))

    def quebra_h(self, x0, x1, y):
        """Linha de quebra (zigue-zague) horizontal."""
        n, pts = 8, []
        for i in range(n + 1):
            pts.append((x0 + (x1 - x0) * i / n, y + (3 if i % 2 else -3) * (0 < i < n)))
        self.add("poli", e="quebra", p=pts)

    def quebra_v(self, x, y0, y1):
        n, pts = 6, []
        for i in range(n + 1):
            pts.append((x + (3 if i % 2 else -3) * (0 < i < n), y0 + (y1 - y0) * i / n))
        self.add("poli", e="quebra", p=pts)


def _placa_xs(v):
    nx, ny = max(int(v.get("colunas") or 1), 1), max(int(v.get("linhas") or 1), 1)
    sx, sy = float(v.get("sx") or 0.0), float(v.get("sy") or 0.0)
    xs = [(i - (nx - 1) / 2) * sx for i in range(nx)]
    ys = [(j - (ny - 1) / 2) * sy for j in range(ny)]
    return xs, ys, sx, sy


def _planta_placa(E, v, caixa, d, dt):
    xs, ys, sx, sy = _placa_xs(v)
    nx, ny = len(xs), len(ys)
    bx, by, bw, bh = caixa
    E.texto("titulo_planta", f"Planta — {ny} × {nx} = {nx * ny} chumbadores {dt}", bx, by, caixa, "d")
    e = max(50.0, 2.5 * d)
    px0, px1, py0, py1 = xs[0] - e, xs[-1] + e, ys[0] - e, ys[-1] + e
    borda = float(v.get("borda") or 0.0)
    larg_placa = px1 - px0
    bd = min(borda, 1.5 * max(larg_placa, py1 - py0)) if borda else 0.0
    xb = xs[-1] + bd
    x1 = max(px1, xb) + (0.08 * larg_placa if borda else 0.0)
    tsx, tsy, tca = f"sx = {_n(sx)}", f"sy = {_n(sy)}", f"ca,min = {_n(borda)}"
    topo = E.th + 4 + (E.th + 8 if borda else 0)
    base = E.th + 12 if nx > 1 else 4
    dir_ = E.medir(tsy)[0] + 16 if ny > 1 else 4
    inner = (bx + 6, by + topo, bw - 12 - dir_, bh - topo - base)
    V = _Vista(inner, px0, x1, py0, py1, False)
    if borda:
        E.add("ret", e="concreto", r=(bx, inner[1], V.x(xb) - bx, inner[3]))
        E.add("poli", e="borda", p=[(V.x(xb), inner[1]), (V.x(xb), inner[1] + inner[3])])
    else:
        E.add("ret", e="concreto", r=(bx, inner[1], bw, inner[3]))
        E.texto("longe", "longe de bordas", bx + bw - 2, inner[1] + inner[3] - E.th / 2 - 2, caixa, "e")
    E.add("ret", e="placa", r=(V.x(px0), V.y(py1), (px1 - px0) * V.k, (py1 - py0) * V.k))
    r = min(max(d / 2 * V.k, 2.5), 10.0)
    for y in ys:
        for x in xs:
            E.add("circ", e="aco", c=(V.x(x), V.y(y)), r=r)
    if nx > 1:
        yc = V.y(py0) + 7
        E.cota("sx", (V.x(xs[0]), yc), (V.x(xs[1]), yc), tsx, caixa, "abaixo",
               ref=[(V.x(xs[0]), V.y(ys[0])), (V.x(xs[1]), V.y(ys[0]))])
    if ny > 1:
        xc = V.x(px1) + 7
        E.cota("sy", (xc, V.y(ys[0])), (xc, V.y(ys[1])), tsy, caixa, "dir",
               ref=[(V.x(xs[-1]), V.y(ys[0])), (V.x(xs[-1]), V.y(ys[1]))])
    if borda:
        yc = inner[1] - 5
        E.cota("ca", (V.x(xs[-1]), yc), (V.x(xb), yc), tca, caixa, "acima",
               ref=[(V.x(xs[-1]), V.y(ys[-1])), (V.x(xb), inner[1])], escala=bd == borda)


def _planta_ressalto(E, v, caixa, d, dt):
    """Planta do ressalto (B × L cotados) ou da laje (concreto sem contorno; borda livre +X se informada)."""
    bx, by, bw, bh = caixa
    ch = dict(D.PADRAO, **v)
    P = G.posicoes(ch)
    R, rm = G.raio(ch), float(ch.get("r_membro") or G.R_MEMBRO_PADRAO)
    E.texto("titulo_planta", f"Planta — {len(P)} × {dt} em volta da barra, r = {_n(R)}", bx, by, caixa, "d")
    if G.laje(v):
        _planta_laje(E, v, caixa, d, P, R, rm)
        return
    B, L = float(v.get("bx") or 1.0), float(v.get("by") or 1.0)
    tB, tL = f"B = {_n(B)}", f"L = {_n(L)}"
    topo, base, dir_ = E.th + 6, E.th + 12, E.medir(tL)[0] + 16
    inner = (bx + 6, by + topo, bw - 12 - dir_, bh - topo - base)
    cx, cy = -G.excentricidade(ch)                                   # centro do ressalto (barra na origem)
    m = max(abs(cx) + B / 2, abs(cy) + L / 2, R + d)
    V = _Vista(inner, -m, m, -m, m, False)
    E.add("ret", e="concreto", r=(V.x(cx - B / 2), V.y(cy + L / 2), B * V.k, L * V.k))
    E.add("circ", e="barra", c=(V.x(0), V.y(0)), r=max(rm * V.k, 3.0))
    r = min(max(d / 2 * V.k, 2.5), 10.0)
    for x, y in P:
        E.add("circ", e="aco", c=(V.x(x), V.y(y)), r=r)
    if len(P):
        E.add("poli", e="cone", p=[(V.x(0), V.y(0)), (V.x(P[0][0]), V.y(P[0][1]))])
    yc = V.y(cy - L / 2) + 7
    E.cota("B", (V.x(cx - B / 2), yc), (V.x(cx + B / 2), yc), tB, caixa, "abaixo")
    xc = V.x(cx + B / 2) + 7
    E.cota("L", (xc, V.y(cy - L / 2)), (xc, V.y(cy + L / 2)), tL, caixa, "dir")


def _planta_laje(E, v, caixa, d, P, R, rm):
    """Chumbadores em volta da barra direto na laje: concreto em toda a vista, borda livre +X (cota ca) se houver."""
    bx, by, bw, bh = caixa
    borda = float(v.get("borda") or 0.0) or None
    topo = E.th + 6 + (E.th + 8 if borda else 0)
    inner = (bx + 6, by + topo, bw - 12, bh - topo - 6)
    m = 2.5 * (R + d)
    xb = float(P[:, 0].max()) + borda if borda else None
    xr = min(xb, 1.6 * m) if xb else m
    V = _Vista(inner, -m, xr, -m, m, False)
    E.add("ret", e="concreto", r=(V.x(-m), V.y(m), (xr + m) * V.k, 2 * m * V.k))
    if xb:
        E.add("poli", e="borda", p=[(V.x(xr), V.y(m)), (V.x(xr), V.y(-m))])
    E.add("circ", e="barra", c=(V.x(0), V.y(0)), r=max(rm * V.k, 3.0))
    r = min(max(d / 2 * V.k, 2.5), 10.0)
    for x, y in P:
        E.add("circ", e="aco", c=(V.x(x), V.y(y)), r=r)
    if len(P):
        E.add("poli", e="cone", p=[(V.x(0), V.y(0)), (V.x(P[0][0]), V.y(P[0][1]))])
    if xb:
        x0, yc = float(P[:, 0].max()), inner[1] - 5
        E.cota("ca", (V.x(x0), yc), (V.x(xr), yc), f"ca,min = {_n(borda)}", caixa, "acima", escala=xr == xb)


def _chumbador(E, V, x, d, hef, topo, v, pos):
    """Barra (de topo até hef), porca sobre a placa, cabeça (pré), furo (pós) ou gancho (vergalhão)."""
    w = max(d * V.k, 3.0)
    verg = D.vergalhao(v.get("d") or "")
    if pos:
        f = w + max(0.25 * d * V.k, 3.0)
        E.add("ret", e="furo", r=(V.x(x) - f / 2, V.y(0), f, (hef + 0.3 * d) * V.k + 2))
    E.add("ret", e="aco", r=(V.x(x) - w / 2, V.y(topo), w, V.y(hef) - V.y(topo)))
    if verg and v.get("ponta") == "gancho":
        eh = float(v.get("eh") or 4.5 * d)
        E.add("ret", e="aco", r=(V.x(x) - w / 2, V.y(hef) - w, max((eh + d) * V.k, w * 2), w))
    elif not pos and not verg:
        c = max(1.8 * d * V.k, w + 4)
        E.add("ret", e="aco", r=(V.x(x) - c / 2, V.y(hef), c, max(0.6 * d * V.k, 3.0)))


def _cone(E, V, xa, xb, hef, lim_e, lim_d):
    """Cone de ruptura: de (xa, hef) a 1,5·hef na superfície, cortado nas bordas lim_e/lim_d (None = livre)."""
    pts = []
    for x, lado, lim in ((xa, -1, lim_e), (xb, 1, lim_d)):
        xs = x + lado * 1.5 * hef
        if lim is not None and (xs - lim) * lado > 0:
            prof = max(hef * (1 - abs(lim - x) / (1.5 * hef)), 0.0)
            sup = [(lim, 0.0), (lim, prof)] if lado < 0 else [(lim, prof), (lim, 0.0)]
        else:
            sup = [(xs, 0.0)]
        pts += sup + [(x, hef)] if lado < 0 else [(x, hef)] + sup
    E.add("poli", e="cone", p=[(V.x(x), V.y(y)) for x, y in pts])


def _corte(E, v, caixa, d, dt):
    bx, by, bw, bh = caixa
    res, lj = G.ressalto(v), G.laje(v)
    sold = res or lj
    prod = bool(v.get("produto")) and v.get("produto") != D.TODOS
    pos = prod or v.get("tipo") == "pos"
    hef = max(float(v.get("hef") or 1.0), 1.0)
    graute = bool(v.get("graute")) and not sold and not prod
    tit = "Corte — " + ("pós-instalado" if pos else "pré-concretado") + (", com graute" if graute else "")
    if res:
        tit = "Corte — ressalto, barra soldada nos chumbadores"
    elif lj:
        tit = "Corte — direto na laje, barra soldada nos chumbadores"
    E.texto("titulo_corte", tit, bx, by, caixa, "d")
    t_hef = f"hef = {_n(hef)}"
    if res:
        ch = dict(D.PADRAO, **v)
        xs = sorted({round(float(x), 3) for x in G.posicoes(ch)[:, 0]})
        B, Hp, laje = float(v.get("bx") or 1.0), float(v.get("hp") or 1.0), float(v.get("laje") or 0.0)
        c0 = -float(G.excentricidade(ch)[0])                        # centro do ressalto (barra no eixo 0)
        ha, lim_e, lim_d = Hp + laje, c0 - B / 2, c0 + B / 2
        rm = float(ch.get("r_membro") or G.R_MEMBRO_PADRAO)
        topo = -max(float(v.get("solda_lw") or 100.0), 2 * d)
        xl, xr = c0 - B / 2 - (0.3 * B if laje else 0.05 * B), c0 + B / 2 + (0.3 * B if laje else 0.05 * B)
        borda = bd = None
        quebra_fundo = False
        textos_dir = [f"H = {_n(Hp)}"] + ([f"laje = {_n(laje)}"] if laje else [])
    elif lj:
        ch = dict(D.PADRAO, **v)
        xs = sorted({round(float(x), 3) for x in G.posicoes(ch)[:, 0]})
        ha = max(float(v.get("laje") or 1.0), 1.0)
        rm = float(ch.get("r_membro") or G.R_MEMBRO_PADRAO)
        topo = -max(float(v.get("solda_lw") or 100.0), 2 * d)
        borda = float(v.get("borda") or 0.0) or None
        bd = min(borda, 3.0 * hef) if borda else None
        lim_e, lim_d = None, (xs[-1] + bd if bd else None)
        xl = min(xs[0], -rm) - 1.8 * hef
        xr = lim_d if bd else max(xs[-1], rm) + 1.8 * hef
        quebra_fundo = False
        textos_dir = [f"laje = {_n(ha)}"]
    else:
        xs, _, sx, _ = _placa_xs(v)
        borda = float(v.get("borda") or 0.0) or None
        ha_v = float(v.get("ha") or 0.0) or None
        e = max(50.0, 2.5 * d)
        bd = min(borda, 3.0 * hef) if borda else None
        lim_e, lim_d = None, (xs[-1] + bd if bd else None)
        xl = xs[0] - 1.8 * hef
        xr = lim_d if bd else xs[-1] + 1.8 * hef
        ha = min(ha_v, 3.0 * hef) if ha_v else 1.6 * hef
        quebra_fundo = not ha_v or ha < ha_v
        g = 30.0 if graute else 0.0
        tp = max(16.0, 0.8 * d)
        topo = -(g + tp + (0.5 if D.vergalhao(v.get("d") or "") else 1.4) * d)
        textos_dir = [f"ha = {_n(ha_v)}"] if ha_v else []
    topo_px = E.th + 4 + (E.th + 8 if borda else 0)
    esq = E.medir(t_hef)[0] + 14
    dir_ = max([E.medir(t)[0] for t in textos_dir] + [0]) + 16 if textos_dir else 6
    inner = (bx + esq, by + topo_px, bw - esq - dir_, bh - topo_px - 4)
    V = _Vista(inner, xl, xr, topo, ha, True)
    if res:
        if laje:
            E.add("ret", e="laje", r=(V.x(xl), V.y(Hp), (xr - xl) * V.k, laje * V.k))
            E.quebra_v(V.x(xl), V.y(Hp), V.y(ha))
            E.quebra_v(V.x(xr), V.y(Hp), V.y(ha))
        E.add("ret", e="concreto", r=(V.x(c0 - B / 2), V.y(0), B * V.k, Hp * V.k))
        E.add("ret", e="barra", r=(V.x(-rm), V.y(topo), 2 * rm * V.k, -topo * V.k))
    elif lj:
        E.add("ret", e="concreto", r=(V.x(xl), V.y(0), (xr - xl) * V.k, ha * V.k))
        E.quebra_v(V.x(xl), V.y(0), V.y(ha))
        if bd:
            E.add("poli", e="borda", p=[(V.x(xr), V.y(0)), (V.x(xr), V.y(ha))])
        else:
            E.quebra_v(V.x(xr), V.y(0), V.y(ha))
        E.add("ret", e="barra", r=(V.x(-rm), V.y(topo), 2 * rm * V.k, -topo * V.k))
    else:
        E.add("ret", e="concreto", r=(V.x(xl), V.y(0), (xr - xl) * V.k, ha * V.k))
        E.quebra_v(V.x(xl), V.y(0), V.y(ha))
        if bd:
            E.add("poli", e="borda", p=[(V.x(xr), V.y(0)), (V.x(xr), V.y(ha))])
        else:
            E.quebra_v(V.x(xr), V.y(0), V.y(ha))
        if quebra_fundo:
            E.quebra_h(V.x(xl), V.x(xr), V.y(ha))
        if graute:
            E.add("ret", e="graute", r=(V.x(xs[0] - e - 10), V.y(-g), (xs[-1] - xs[0] + 2 * e + 20) * V.k, g * V.k))
        E.add("ret", e="placa", r=(V.x(xs[0] - e), V.y(-(g + tp)), (xs[-1] - xs[0] + 2 * e) * V.k, tp * V.k))
    verg = D.vergalhao(v.get("d") or "")
    for x in xs:
        _chumbador(E, V, x, d, hef, topo, v, pos)
        if not sold and not verg:                                   # porca sobre a placa
            w = max(1.6 * d * V.k, max(d * V.k, 3.0) + 4)
            E.add("ret", e="aco", r=(V.x(x) - w / 2, V.y(-(g + tp)) - max(0.8 * d * V.k, 3), w,
                                     max(0.8 * d * V.k, 3)))
    _cone(E, V, xs[0], xs[-1], hef, lim_e, lim_d)
    xc = V.x(xl) - 7
    E.cota("hef", (xc, V.y(0)), (xc, V.y(hef)), t_hef, caixa, "esq",
           ref=[(V.x(xs[0]), V.y(0)), (V.x(xs[0]), V.y(hef))])
    xd = V.x(xr) + 7
    if res:
        E.cota("H", (xd, V.y(0)), (xd, V.y(Hp)), textos_dir[0], caixa, "dir",
               ref=[(V.x(c0 + B / 2), V.y(0)), (V.x(c0 + B / 2), V.y(Hp))])
        if laje:
            E.cota("laje", (xd, V.y(Hp)), (xd, V.y(ha)), textos_dir[1], caixa, "dir")
    elif lj:
        E.cota("laje", (xd, V.y(0)), (xd, V.y(ha)), textos_dir[0], caixa, "dir")
    elif textos_dir:
        E.cota("ha", (xd, V.y(0)), (xd, V.y(ha)), textos_dir[0], caixa, "dir", escala=not quebra_fundo)
    if bd:
        yc = inner[1] - 5
        E.cota("ca", (V.x(xs[-1]), yc), (V.x(xr), yc), f"ca,min = {_n(borda)}", caixa, "acima",
               ref=[(V.x(xs[-1]), V.y(topo)), (V.x(xr), V.y(0))], escala=bd == borda)


def esquema(v: dict, W: float, H: float, medir=None) -> list[dict]:
    """Primitivas (pixels) da planta e do corte para os valores v da janela, numa área W × H."""
    E = _Esquema(W, H, medir)
    d, dt = diametro(v)
    hp = round(H * TOPO_PLANTA)
    leg = E.th + 4
    (_planta_ressalto if G.soldado(v) else _planta_placa)(E, v, (4, 4, W - 8, hp - 8), d, dt)
    E.add("poli", e="divisa", p=[(4, hp - 1), (W - 4, hp - 1)])
    _corte(E, v, (4, hp + 4, W - 8, H - hp - leg - 8), d, dt)
    E.texto("legenda", LEGENDA, 4, H - 4 - E.th / 2, (4, 4, W - 8, H - 8), "d")
    return E.prims


def cotas(prims: list[dict]) -> dict[str, str]:
    """nome → texto das cotas (testes)."""
    return {p["nome"]: p["texto"] for p in prims if p["t"] == "cota"}
