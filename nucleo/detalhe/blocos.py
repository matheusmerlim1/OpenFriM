"""Bloco de concreto na base dos pilares no detalhamento (pedido do usuário 29/dez: "os pilares nascem em EL +300
sobre blocos de concreto, mas o programa não os desenha").

UM só dado: o RESSALTO de concreto do chumbador do apoio (m.chumbadores[j] com ligacao "ressalto", nucleo/
chumbadores_geom — bx × by em planta, altura hp acima do piso, f'c, excentricidade ex/ey da barra) é o mesmo que a
verificação dos chumbadores usa (bordas, ψ) e o que se desenha aqui: topo = Z do apoio, fundo = topo − hp; o centro
do bloco fica em (x − ex, y − ey). Ressalto comum a vários apoios (grupo, "pontos"): um bloco por apoio.

- vistas (projecao.Geo3D.blocos → VistaGeo.blocos): contorno do bloco e, nas ortogonais, hachura de concreto
  (NBR 6492 / ISO 128: linhas a 45° + pontos), entrando na caixa da vista;
- detalhe ampliado da base (cotas_detalhe): largura do bloco, cotas das peças passam para baixo dele, EL do fundo
  (o do topo é o do apoio); um detalhe típico "BASE — n LOCAIS" com chumbadores e embutimento fica na fila;
- lista consolidada: "Bloco de concreto bx × by × hp — f'c … MPa — V m³" com a quantidade e "-" no resto."""
from __future__ import annotations

import numpy as np

from nucleo import idioma as I

PASSO_HACH = 3.0            # mm do papel entre as linhas da hachura de concreto


def _ressalto(ch) -> bool:
    """Bloco sob o apoio: o ressalto ou a placa de base com "Base sobre: bloco" (nucleo/chumbadores_base)."""
    from nucleo.chumbadores_base import base_sobre
    return isinstance(ch, dict) and ch.get("ligacao", "placa") in ("ressalto", "placa") and \
        base_sobre(ch) == "bloco" and float(ch.get("bx") or 0) > 0 and float(ch.get("by") or 0) > 0 and \
        float(ch.get("hp") or 0) > 0


def blocos(m, barras=None) -> list[dict]:
    """[{"j", "c" (x, y), "z" topo, "bx", "by", "h", "fc", "ch"}] dos apoios com bloco (só os dos nós das barras):
    ressalto ou placa sobre bloco (topo = sob a placa e o graute); placa sobre a sapata da aba 4 (bloco da sapata)."""
    from nucleo.chumbadores_base import base_sobre, topo_concreto
    chs = getattr(m, "chumbadores", None) or {}
    nos = None if barras is None else {m.barras[f][k] for f in barras if f in m.barras for k in ("i", "j")}
    out = []
    for j, ch in sorted(chs.items()):
        if j not in m.juntas or (nos is not None and j not in nos) or not isinstance(ch, dict):
            continue
        x, y, z = (float(v) for v in m.juntas[j])
        sp = (getattr(m, "sapatas", None) or {}).get(j) if base_sobre(ch) == "sapata" else None
        if sp:
            out.append({"j": j, "c": (x, y), "z": topo_concreto(ch, z), "bx": float(sp.get("A") or 0),
                        "by": float(sp.get("B") or 0), "h": float(sp.get("h") or 0),
                        "fc": float(sp.get("fck") or 0), "ch": ch, "sapata": True})
            continue
        if not _ressalto(ch):
            continue
        out.append({"j": j, "c": (x - float(ch.get("ex") or 0.0), y - float(ch.get("ey") or 0.0)),
                    "z": topo_concreto(ch, z), "bx": float(ch["bx"]), "by": float(ch["by"]), "h": float(ch["hp"]),
                    "fc": float(ch.get("fc") or 0), "ch": ch})
    return _juntar(out)


def _juntar(bs: list) -> list[dict]:
    """Ressalto comum a vários apoios (pilar treliçado com um chumbador por perna): os blocos de mesmo tamanho e
    topo cujos centros caem a menos de 1/4 do lado são o MESMO bloco — um só, no centro médio ("js" = apoios)."""
    out: list = []
    for b in bs:
        for o in out:
            if (o["bx"], o["by"], o["h"], round(o["z"], 3)) == (b["bx"], b["by"], b["h"], round(b["z"], 3)) and \
                    np.hypot(o["c"][0] - b["c"][0], o["c"][1] - b["c"][1]) < 0.25 * min(b["bx"], b["by"]):
                n = len(o["js"])
                o["c"] = tuple((o["c"][k] * n + b["c"][k]) / (n + 1) for k in (0, 1))
                o["js"].append(b["j"])
                break
        else:
            out.append(dict(b, js=[b["j"]]))
    return out


def chave(m) -> str:
    return repr([(b["j"], b["c"], b["z"], b["bx"], b["by"], b["h"]) for b in blocos(m)])


def cantos(b) -> np.ndarray:
    (x, y), z = b["c"], b["z"]
    hx, hy = b["bx"] / 2, b["by"] / 2
    return np.array([(x + sx * hx, y + sy * hy, zz) for sx in (-1, 1) for sy in (-1, 1) for zz in (z - b["h"], z)])


def _giro(a, b, c) -> float:
    return float((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))


def _casco(p: np.ndarray) -> np.ndarray:
    """Casco convexo 2D (monotone chain)."""
    p = np.unique(np.round(p, 6), axis=0)
    if len(p) < 3:
        return p
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def meia(pts):
        h: list = []
        for q in pts:
            while len(h) >= 2 and _giro(h[-2], h[-1], q) <= 0:
                h.pop()
            h.append(q)
        return h
    lo, hi = meia(p), meia(p[::-1])
    return np.array(lo[:-1] + hi[:-1])


def projetar(bs: list, R: np.ndarray) -> list[np.ndarray]:
    """Polígono (k, 2) de cada bloco na vista (R = base da vista (3, 2)); blocos que se sobrepõem na vista (o mesmo
    bloco visto de lado, ressaltos encostados) viram um só contorno."""
    grupos: list = []
    for b in bs:
        p = cantos(b) @ R
        lo, hi = p.min(axis=0), p.max(axis=0)
        for g in grupos:
            if (lo <= g[2] + 1e-6).all() and (hi >= g[1] - 1e-6).all():
                g[0].append(p)
                g[1], g[2] = np.minimum(g[1], lo), np.maximum(g[2], hi)
                break
        else:
            grupos.append([[p], lo, hi])
    return [_casco(np.concatenate(g[0])) for g in grupos]


def prims(polys, cx, cy, n, hachura: bool, abertos=()) -> list:
    """Contorno (média) e hachura de concreto (fina, 45° + pontos) dos blocos, no papel relativo ao centro. Os de
    índice em `abertos` (a laje, que continua além do detalhe — 29/dez, coordenador: "laje desenhada como retângulo
    fechado") têm só o topo e o fundo cheios e, nas pontas, a linha de interrupção com o zigue-zague."""
    from nucleo.detalhe.primitivas import FINA, MEDIA
    out = []
    for k, P in enumerate(polys):
        q = (np.asarray(P, float) - [cx, cy]) / n
        if len(q) < 3:
            continue
        if k in abertos:
            (x0, y0), (x1, y1) = q.min(axis=0), q.max(axis=0)
            out.append(("ls", np.array([[(x0, y0), (x1, y0)], [(x0, y1), (x1, y1)]], float), MEDIA))
            out += [p for x in (x0, x1) for p in interrupcao(x, y0, y1, FINA)]
        else:
            out.append(("ls", np.stack([q, np.roll(q, -1, axis=0)], axis=1), MEDIA))
        if hachura:
            out += _hachura(q, FINA)
    return out


def interrupcao(x: float, y0: float, y1: float, esp: float, a: float = 1.2) -> list:
    """Linha de interrupção vertical (NBR 8403, longa): passa 1,5 mm além das faces, zigue-zague no meio."""
    ym = (y0 + y1) / 2
    pts = [(x, y0 - 1.5), (x, ym - a), (x + a, ym - a / 3), (x - a, ym + a / 3), (x, ym + a), (x, y1 + 1.5)]
    return [("l", pa[0], pa[1], pb[0], pb[1], esp) for pa, pb in zip(pts[:-1], pts[1:])]


def _hachura(q: np.ndarray, esp: float) -> list:
    """Linhas a 45° a cada PASSO_HACH e um ponto no meio de cada vão (concreto), recortadas no retângulo de q."""
    x0, y0 = q.min(axis=0)
    x1, y1 = q.max(axis=0)
    segs, pts = [], []
    k = x0 - (y1 - y0)
    while k < x1:
        a = max(0.0, x0 - k)
        b = min(y1 - y0, x1 - k)
        if b > a:
            segs.append(((k + a, y0 + a), (k + b, y0 + b)))
            m_ = (a + b) / 2
            pts.append((k + m_ + PASSO_HACH / 2, y0 + m_))
        k += PASSO_HACH
    out = [("ls", np.array(segs, float).reshape(-1, 2, 2), esp)] if segs else []
    r = 0.12
    for x, y in pts:
        if x0 + r < x < x1 - r and y0 + r < y < y1 - r:
            out.append(("c", float(x), float(y), r, esp))
    return out


def linha_lista(m) -> list[dict]:
    """Itens da lista consolidada: um por tamanho de bloco (quantidade e volume)."""
    por: dict = {}
    for b in blocos(m):
        k = (b["bx"], b["by"], b["h"], b["fc"])
        por.setdefault(k, []).append(b)
    out = []
    for (bx, by, h, fc), bs in sorted(por.items()):
        v = len(bs) * bx * by * h / 1e9
        dim = " × ".join(f"{d:.0f}" for d in (bx, by, h))
        vol = f"{v:.2f}".replace(".", I.decimal())
        esp = " — ".join([I.t("Bloco de concreto") + " " + dim, "f'c " + f"{fc:g}" + " MPa", vol + " m³"])
        out.append({"espec": esp, "L": None, "material": "", "massa": None, "qtd": len(bs), "perfil": False})
    return out


def cotas_detalhe(v, cad: list, x_el: float | None) -> list[dict]:
    """No detalhe com bloco: a linha das cotas horizontais passa para baixo do bloco, a largura do bloco numa cota
    à parte e o EL do fundo do bloco (o do topo é o do apoio)."""
    from nucleo.detalhe import cotas as C
    polys = [np.asarray(b, float) for b in getattr(v.geo, "blocos", None) or ()]
    if not polys:
        return []
    fundo = min(float(P[:, 1].min()) for P in polys)
    base = (fundo - v.cy) / v.escala
    hs = [c for c in cad if c["tipo"] == "h"]
    for c in hs:
        c["base"] = min(float(c.get("base", base)), base)
    out: list = []
    lado = max([float(c["lado"]) for c in hs] + [0.0]) + C.PASSO
    vistos, els = set(), set()
    for k, P in enumerate(polys):
        x0, x1, z0 = float(P[:, 0].min()), float(P[:, 0].max()), float(P[:, 1].min())
        if (round(x0), round(x1)) not in vistos:           # mesma largura vista de vários blocos: uma cota
            vistos.add((round(x0), round(x1)))
            out.append({"id": f"{v.id}:bl:h:{k}", "tipo": "h", "a": x0, "b": x1, "pa": z0, "pb": z0,
                        "lado": lado + C.PASSO * (len(vistos) - 1), "base": base, "texto": f"{x1 - x0:.0f}"})
        if round(z0) not in els:                           # um EL por fundo distinto
            els.add(round(z0))
            q = v.local(x0, z0)
            out.append({"id": f"{v.id}:bl:el:{k}", "tipo": "del", "texto": C.texto_el(z0), "ponta": tuple(q),
                        "x": x_el if x_el is not None else q[0] - 6.0, "lado": 0.0})
    return out
