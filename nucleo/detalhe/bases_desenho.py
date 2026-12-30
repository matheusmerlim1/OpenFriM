"""Geometria do detalhe típico da BASE DO PILAR (nucleo/detalhe/bases): concreto, placa, graute e chumbadores na
elevação e na planta (corte A-A), em mm do modelo e no papel.

Níveis (z do apoio = pé do pilar):
- "placa": placa de base B × L × tp (nucleo/chumbadores_base: os dados da janela do chumbador) sob o pé do pilar,
  graute se ch["graute"], e embaixo o que "Base sobre" diz: bloco/sapata (+ laje) ou concreto ha; chumbadores
  atravessam a placa (porca + arruela acima);
- "ressalto": bloco hp (nucleo/detalhe/blocos) com topo no apoio e a laje ch["laje"] embaixo; chumbadores
  soldados na perna (comprimento de solda ch["solda_lw"]);
- "laje": a perna apoia direto na laje ch["laje"]; chumbadores soldados como no ressalto.
O chumbador desce hef (ch["hef"]) a partir do topo do concreto."""
from __future__ import annotations

import numpy as np

LAJE_MARGEM = 150.0          # mm de laje mostrados além do bloco / dos chumbadores
D_PADRAO = 16.0


def d_mm(ch) -> float:
    from nucleo.chumbadores_dados import diametro
    try:
        return float(diametro(str(ch.get("d")))[0])
    except (ValueError, KeyError, TypeError):
        return D_PADRAO


def chumbadores(m, b) -> list[tuple[float, float, dict]]:
    """(x, y, configuração) de cada chumbador da base b (posições de nucleo/chumbadores_geom em volta de cada perna)."""
    from nucleo import chumbadores_geom as CG
    out = []
    for j in b.js:
        ch = (getattr(m, "chumbadores", None) or {}).get(j)
        if not isinstance(ch, dict) or j not in m.juntas:
            continue
        x, y = (float(v) for v in m.juntas[j][:2])
        try:
            P = CG.posicoes(ch)
        except (KeyError, ValueError, TypeError):
            continue
        out += [(x + float(p[0]), y + float(p[1]), ch) for p in np.asarray(P, float).reshape(-1, 2)]
    return out


def niveis(b) -> dict:
    """Cotas verticais (mm do modelo) da base: topo/fundo do concreto, interface bloco–laje, placa e graute."""
    ch, z = b.ch, b.z
    lig = ch.get("ligacao", "placa")
    tp = tg = bloco = 0.0
    if lig == "placa":                                # placa e graute sobre o concreto (nucleo/chumbadores_base)
        from nucleo.chumbadores_base import TG, base_sobre, placa
        tp = placa(ch)[2]
        tg = TG if ch.get("graute") else 0.0
        topo = z - tp - tg
        sob = base_sobre(ch)
        if b.bloco:                                   # bloco ou sapata sob a placa
            bloco = float(b.bloco["h"])
            laje = 0.0 if b.bloco.get("sapata") else float(ch.get("laje") or 0.0)
        else:
            laje = float((ch.get("laje") if sob == "laje" else None) or ch.get("ha") or 300.0)
    elif lig == "ressalto":
        topo = z
        bloco = float(b.bloco["h"]) if b.bloco else float(ch.get("hp") or 0.0)
        laje = float(ch.get("laje") or 0.0)
    else:
        topo = z
        laje = float(ch.get("laje") or ch.get("ha") or 150.0)
    hef = float(ch.get("hef") or 0.0)
    soldado = lig in ("ressalto", "laje")
    d = d_mm(ch)
    sobe = float(ch.get("solda_lw") or 100.0) if soldado else tp + tg + 2.5 * d
    return {"lig": lig, "z": z, "tp": tp, "tg": tg, "topo": topo, "meio": topo - bloco, "fundo": topo - bloco - laje,
            "bloco": bloco, "laje": laje, "hef": hef, "d": d, "soldado": soldado, "ponta": topo - hef,
            "alto": topo + sobe}


def planta_ret(m, b, chs) -> tuple:
    """(x0, y0, x1, y1) em planta do bloco (ressalto) ou da placa (placa); None na laje."""
    lig = b.ch.get("ligacao", "placa")
    if lig == "ressalto" and b.bloco:
        (cx, cy), bx, by = b.bloco["c"], float(b.bloco["bx"]), float(b.bloco["by"])
        return cx - bx / 2, cy - by / 2, cx + bx / 2, cy + by / 2
    if lig == "placa":                                # placa centrada no apoio (dimensões de chumbadores_base)
        from nucleo.chumbadores_base import placa
        bx, by, _tp = placa(b.ch)
        x, y = (float(v) for v in m.juntas[b.js[0]][:2])
        return x - bx / 2, y - by / 2, x + bx / 2, y + by / 2
    return None


def faixa(nome: str, ret, pts) -> tuple[float, float]:
    """Faixa horizontal da vista (mm) de um retângulo em planta ou, sem ele, dos pontos (x, y)."""
    from nucleo.detalhe import projecao as P
    q = [(ret[0], ret[1]), (ret[2], ret[1]), (ret[2], ret[3]), (ret[0], ret[3])] if ret else list(pts)
    hs = [P.ponto_vista(nome, (x, y, 0.0))[0] for x, y in q]
    return min(hs), max(hs)


def _ret(h0, h1, y0, y1) -> np.ndarray:
    return np.array([(h0, y0), (h1, y0), (h1, y1), (h0, y1)], float)


def concreto(m, b, nome: str, pernas_h: list) -> dict:
    """Polígonos (coordenadas da vista) do concreto ("polys": bloco e laje, hachurados), da placa e do graute, com
    os níveis e as posições horizontais dos chumbadores (únicas)."""
    from nucleo.detalhe import projecao as P
    nv = niveis(b)
    chs = chumbadores(m, b)
    hs = sorted({round(P.ponto_vista(nome, (x, y, 0.0))[0], 1) for x, y, _c in chs})
    ret = planta_ret(m, b, chs)
    nucleo_h = list(hs) + list(pernas_h)
    h0, h1 = faixa(nome, ret, []) if ret else (min(nucleo_h), max(nucleo_h))
    polys, placa, graute, ret_bloco = [], None, None, None
    if nv["lig"] == "ressalto":
        polys.append(_ret(h0, h1, nv["meio"], nv["topo"]))
    elif nv["lig"] == "placa":
        placa = _ret(h0, h1, nv["z"] - nv["tp"], nv["z"])
        if nv["tg"]:
            graute = _ret(h0, h1, nv["topo"], nv["topo"] + nv["tg"])
        if b.bloco:                                   # bloco/sapata sob a placa: a laje acompanha o bloco
            (cx, cy), hx, hy = b.bloco["c"], b.bloco["bx"] / 2, b.bloco["by"] / 2
            ret_bloco = (cx - hx, cy - hy, cx + hx, cy + hy)
            h0, h1 = faixa(nome, ret_bloco, [])
            polys.append(_ret(h0, h1, nv["meio"], nv["topo"]))
    if nv["laje"] > 0:
        margem = max(LAJE_MARGEM, 0.25 * (h1 - h0)) if nv["lig"] != "placa" else LAJE_MARGEM
        polys.append(_ret(h0 - margem, h1 + margem, nv["fundo"], nv["meio"]))
    abertos = (len(polys) - 1,) if nv["laje"] > 0 else ()          # a laje continua: pontas interrompidas
    return {"abertos": abertos, "nv": nv, "chs": chs, "hs": hs, "ret": ret, "faixa": (h0, h1), "polys": polys,
            "placa": placa,
            "graute": graute, "ret_bloco": ret_bloco}


def prims_chumbadores(con, cx, cy, n) -> list:
    """Chumbadores na elevação (papel relativo ao centro): linha de centro traço-ponto em todo o comprimento, o
    contorno tracejado dentro do concreto (oculto) e cheio acima dele; na placa, porca + arruela."""
    from nucleo.detalhe.ocultas import tracejar
    from nucleo.detalhe.primitivas import FINA, MEDIA
    nv = con["nv"]
    r = nv["d"] / 2

    def q(h, y):
        return ((h - cx) / n, (y - cy) / n)
    eixos, ocultas, vistas, out = [], [], [], []
    for h in con["hs"]:
        eixos.append([q(h, nv["ponta"] - 0.5 * nv["d"]), q(h, nv["alto"] + 0.5 * nv["d"])])
        for s in (-r, r):
            ocultas.append([q(h + s, nv["ponta"]), q(h + s, nv["topo"])])
            vistas.append([q(h + s, nv["topo"]), q(h + s, nv["alto"])])
        ocultas.append([q(h - r, nv["ponta"]), q(h + r, nv["ponta"])])
        if nv["lig"] == "placa":                                   # porca sobre a placa
            y0, a = nv["z"], 0.8 * nv["d"]
            out.append(("ls", np.array([[q(h - 1.6 * r, y0), q(h + 1.6 * r, y0)],
                                        [q(h - 1.6 * r, y0 + a), q(h + 1.6 * r, y0 + a)],
                                        [q(h - 1.6 * r, y0), q(h - 1.6 * r, y0 + a)],
                                        [q(h + 1.6 * r, y0), q(h + 1.6 * r, y0 + a)]], float), MEDIA))
    if eixos:
        out.append(("le", np.array(eixos, float), FINA))
        out.append(("ls", tracejar(np.array(ocultas, float)), FINA))
        out.append(("ls", np.array(vistas, float), FINA))
    for P, esp in ((con["placa"], MEDIA), (con["graute"], FINA)):
        if P is not None:
            Q = (np.asarray(P, float) - [cx, cy]) / n
            out.append(("ls", np.stack([Q, np.roll(Q, -1, axis=0)], axis=1), esp))
    return out


def prims_quebras(cortes, nome, cx, cy, n, meia: float = 2.5) -> list:
    """Símbolo de interrupção (zigue-zague fino) onde a peça foi cortada no alto do detalhe."""
    from nucleo.detalhe import projecao as P
    from nucleo.detalhe.primitivas import FINA
    out = []
    for p, d, _f in cortes:
        x, y = P.ponto_vista(nome, p)
        dv = np.array(P.ponto_vista(nome, np.asarray(p) + np.asarray(d))) - (x, y)
        L = float(np.hypot(*dv))
        if L < 1e-9:
            continue
        t = dv / L
        u = np.array((-t[1], t[0]))
        o = np.array(((x - cx) / n, (y - cy) / n))
        ks = [(-1.0, 0.0), (-0.2, 0.0), (-0.1, 0.6), (0.1, -0.6), (0.2, 0.0), (1.0, 0.0)]
        pts = [o + meia * a * u + b * t for a, b in ks]
        out += [("l", float(a[0]), float(a[1]), float(c[0]), float(c[1]), FINA) for a, c in zip(pts[:-1], pts[1:])]
    return out
