"""Planta da base (CORTE A-A) ao lado da elevação do detalhe típico da BASE DO PILAR (nucleo/detalhe/bases_anotar):
contorno do bloco ou da placa, seções cortadas das pernas (hachuradas), chumbadores (círculo + linhas de centro) e
furos da placa, cotados em cadeia embaixo e à esquerda; na elevação, a marca do corte A-A logo acima do concreto.

A planta vai à direita de tudo o que a elevação já anotou (rótulos, soldas), alinhada pelo centro. As cotas dela
são h/v comuns da vista, num sistema deslocado (mm do modelo da elevação + o deslocamento da planta), com ids
":pa…" — fora da soma das cadeias da elevação."""
from __future__ import annotations

import numpy as np

from nucleo import idioma as I

GAP = 12.0                   # mm do papel entre o que a elevação anotou e as cotas verticais da planta
H_TIT = 3.5


def _direita(v, feito) -> float:
    from nucleo.detalhe import ocupacao as OC
    from nucleo.detalhe.primitivas import prims_cota
    hw, hh = v.meia
    xs = [(v.geo.caixa[2] - v.cx) / v.escala]
    for c in feito:
        r = OC.caixa(prims_cota(c, hw, hh, v.escala, v.cx, v.cy))
        if r is not None:
            xs.append(r.x2)
    return max(xs)


def _base_planta(nome: str):
    """(direita, cima) em planta com a direita da elevação (corte olhando para baixo)."""
    from nucleo.detalhe import projecao as P
    r, _u = P.base(nome)
    r = np.array([r[0], r[1], 0.0])
    r /= max(float(np.linalg.norm(r)), 1e-12)
    return r[:2], np.cross([0.0, 0.0, 1.0], r)[:2]


def anotar(m, v, feito) -> list[dict]:
    from nucleo.detalhe import cotas as C
    from nucleo.detalhe.hachura import linhas as hach
    from nucleo.detalhe.primitivas import FINA, MEDIA
    b, con, nv = v.base_pilar, v.con, v.con["nv"]
    n = v.escala
    dr, du = _base_planta(v.nome)

    def pl(x, y):
        return float(np.dot((x, y), dr)), float(np.dot((x, y), du))
    pts = [pl(x, y) for x, y, _c in con["chs"]] + [pl(*m.juntas[j][:2]) for j in b.js]
    ret = con["ret"]
    if ret is not None:
        pts += [pl(ret[0], ret[1]), pl(ret[2], ret[3]), pl(ret[0], ret[3]), pl(ret[2], ret[1])]
    aneis = _aneis(m, v, pl)
    P = np.array(pts + [q for a in aneis for q in a[0]], float)
    lo, hi = P.min(axis=0), P.max(axis=0)
    pc = (lo + hi) / 2
    X0 = _direita(v, feito) + GAP + 2 * C.PASSO + 4.0 + (pc[0] - lo[0]) / n
    Y0 = 0.0

    def q(h, u):
        return X0 + (h - pc[0]) / n, Y0 + (u - pc[1]) / n
    out = []
    if ret is not None:
        R = np.array([q(*pl(ret[0], ret[1])), q(*pl(ret[2], ret[1])), q(*pl(ret[2], ret[3])), q(*pl(ret[0], ret[3]))])
        out.append(("ls", np.stack([R, np.roll(R, -1, axis=0)], axis=1), MEDIA))
    secs = []
    for ext, furos in aneis:
        ps = [np.array([q(*p) for p in ext])] + [np.array([q(*p) for p in f]) for f in furos]
        secs.append(ps)
        out.append(("ls", np.concatenate([np.stack([a, np.roll(a, -1, axis=0)], axis=1) for a in ps]), MEDIA))
    if secs:
        hs = [hach(ps) for ps in secs]
        hs = [h for h in hs if len(h)]
        if hs:
            out.append(("ls", np.concatenate(hs), FINA))
    r = nv["d"] / 2 / n
    eixos = []
    for x, y, _c in con["chs"]:
        cx, cy = q(*pl(x, y))
        out.append(("c", cx, cy, r, MEDIA))
        if nv["lig"] == "placa":
            out.append(("c", cx, cy, r + 1.5 / n, FINA))           # furo da placa (d + 3 mm)
        e = r + 1.5
        eixos += [[(cx - e, cy), (cx + e, cy)], [(cx, cy - e), (cx, cy + e)]]
    if eixos:
        out.append(("le", np.array(eixos, float), FINA))
    yb, xl = Y0 + (lo[1] - pc[1]) / n, X0 + (lo[0] - pc[0]) / n
    res = [{"id": f"{v.id}:pa:geo", "tipo": "dgeo", "prims": out, "lado": 0.0, "texto": ""}]
    res += _cotas(v, con, b, m, pl, pc, X0, Y0, (xl, yb), lo)
    res.append({"id": f"{v.id}:pa:tit", "tipo": "dtxt", "lado": 0.0,
                "pos": (X0, yb - 2 * C.PASSO - 9.0), "texto": f"{I.t('CORTE')} {letra(v)}-{letra(v)}"})
    res.append(_marca_corte(m, v, nv, feito))
    return res


def _aneis(m, v, pl) -> list:
    """Seção (anel externo, furos) de cada perna em planta (do sólido da barra, na ponta do apoio)."""
    g = getattr(v, "pernas3d", None)
    if g is None:
        return []
    js = set(v.base_pilar.js)
    out = []
    for k, f in enumerate(g.barras):
        b = m.barras[f]
        if b["i"] not in js and b["j"] not in js:
            continue
        d = np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)
        if abs(d[2]) < 0.7 * float(np.linalg.norm(d)) or g.aneis[k] is None:
            continue                                   # só a perna (barra quase vertical)
        ext = [pl(p[0], p[1]) for p in np.asarray(g.aneis[k], float)]
        furos = [[pl(p[0], p[1]) for p in np.asarray(fu, float)] for fu in (g.furos[k] if k < len(g.furos) else [])]
        out.append((ext, furos))
    return out


def _cotas(v, con, b, m, pl, pc, X0, Y0, canto, lo) -> list[dict]:
    """Cadeias da planta (horizontal embaixo, vertical à esquerda), no sistema da elevação deslocado."""
    from nucleo.detalhe import cotas as C
    n = v.escala
    pos = [pl(x, y) for x, y, _c in con["chs"]] + [pl(*m.juntas[j][:2]) for j in b.js]
    ret = con["ret"]
    if ret is not None:
        pos += [pl(ret[0], ret[1]), pl(ret[2], ret[3])]
    ox, oy = v.cx + X0 * n - pc[0], v.cy + Y0 * n - pc[1]          # planta → coordenadas da elevação
    out = []
    for k, tipo in ((0, "h"), (1, "v")):
        xs = sorted({round(p[k], 1) for p in pos})
        if len(xs) < 2:
            continue
        o = ox if k == 0 else oy
        cs = C._cadeia(f"{v.id}:pa", tipo, [x + o for x in xs], (xs[0] + o, xs[-1] + o), C.PASSO)
        for c in cs:
            c["id"] = c["id"].replace(f":pa:{tipo}", f":pa:p{tipo}")
            c["base"] = canto[1] if tipo == "h" else canto[0]
            perp = (lo[1] + oy) if tipo == "h" else (lo[0] + ox)
            c["pa"] = c["pb"] = float(perp)
        out += cs
    return out


def letra(v) -> str:
    """Letra do corte desta base (única no desenho: nucleo/detalhe/ligacoes.letras_corte)."""
    return str(getattr(v, "letra_corte", None) or "A")


def _prims_marca(v, y: float, L: str) -> list:
    from nucleo.detalhe.primitivas import GROSSA, _seta
    x0 = (v.geo.caixa[0] - v.cx) / v.escala - 3.0
    x1 = (v.geo.caixa[2] - v.cx) / v.escala + 3.0
    out = []
    for x, s in ((x0, 1.0), (x1, -1.0)):
        out += [("l", x, y, x + s * 4.0, y, GROSSA), ("l", x + s * 0.0, y, x, y - 3.0, 0.18),
                _seta(x, y - 3.5, 0.0, -1.0), ("t", x - s * 1.2, y + 0.8, 2.5, L, "db" if s > 0 else "eb", 0.0)]
    return out


def _ocupados(v, feito) -> list:
    """Retângulos do que a elevação já anotou (textos, símbolos de solda) para a marca do corte não cair em cima."""
    from nucleo.detalhe import conferir_textos as CTX
    return [r for c in feito if c.get("tipo") != "dgeo" for r in CTX._caixas_anotacao(v, c) if r is not None]


def _marca_corte(m, v, nv, feito=()) -> dict:
    """Linha de corte na elevação entre o concreto e o 1º nó: traços grossos nas pontas, seta para baixo e a letra,
    na altura em que nada (texto, solda TÍP.) fica embaixo (29/dez: a marca "A" caía sobre o "TÍP. 5")."""
    from nucleo.detalhe import ocupacao as OC
    z0 = nv["topo"] + nv["tp"] + nv["tg"]
    zu = v.el.get("zU")
    z1 = zu if zu is not None else z0 + 300.0
    from nucleo.detalhe import detalhe_lugar as DL
    oc = _ocupados(v, feito)
    ls = [(c["ponta"], c["pos"]) for c in feito if c.get("tipo") in ("drot", "dsolda") and c.get("pos") is not None]
    melhor = None
    for fr in (0.5, 0.35, 0.65, 0.25, 0.75, 0.15, 0.85):
        y = (z0 + fr * (z1 - z0) - v.cy) / v.escala
        ps = _prims_marca(v, y, letra(v))
        rs = [OC.caixa([p]) for p in ps if p[0] in ("t", "l")]
        n = 10 * sum(1 for r in rs for o in oc if r is not None and r.cruza(o, 0.3)) + \
            sum(1 for r in rs for a, b in ls if r is not None and DL.seg_ret(a, b, r))   # nem sob uma chamada
        if melhor is None or n < melhor[0]:
            melhor = (n, ps)
        if not n:
            break
    return {"id": f"{v.id}:pa:marca", "tipo": "dgeo", "prims": melhor[1], "lado": 0.0, "texto": ""}
