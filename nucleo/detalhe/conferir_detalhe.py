"""Conferências automáticas das vistas de detalhe (checklist do detalhamento, 29/dez — "ficou confuso o detalhamento"):

- chamada_meio: o rótulo de uma peça aponta o MEIO dela (entre 25 % e 75 % do trecho visível), não a ponta nem o nó
  que ela divide com outras;
- chamada_cruza: a chamada do rótulo não cruza outra peça quando há outro ponto do meio da mesma peça com rota livre;
- solda_longa: seta do símbolo de solda até SETA_MAX mm (símbolo junto da junta);
- paralelas: cotas paralelas automáticas a pelo menos PARALELA_MIN mm uma da outra;
- fora: no detalhe com círculo, a junta da solda e o vértice do ângulo ficam dentro dele;
- pecas_do_no: o detalhe só mostra as peças do nó (v.pecas_no: as permitidas, dadas por quem fez o detalhe);
- peca_dentro: nenhuma linha de peça dentro do contorno da peça em que ela chega (aparada na face, rodada 8).
conferir(des) junta tudo (e nucleo/detalhe/conferir_textos e conferir_chamadas): [texto] (vazio = ok)."""
from __future__ import annotations

import math

import numpy as np

SETA_MAX = 25.0
PARALELA_MIN = 6.0
MEIO_TOL = (0.25, 0.75)


def _detalhes(des):
    for fo in des.folhas:
        for v in fo.vistas:
            if getattr(v, "circulo", None) or getattr(v, "anotar", None):
                yield fo, v


def _param(v, f, p) -> tuple[float, float]:
    """(t ao longo do eixo visível da barra f, distância ao eixo) do ponto p (papel, relativo ao centro)."""
    k = list(v.geo.barras).index(f)
    a, b = (np.asarray(v.geo.eixos[k], float) - [v.cx, v.cy]) / v.escala
    d = b - a
    L2 = max(float(d @ d), 1e-12)
    t = float((np.asarray(p, float) - a) @ d / L2)
    q = a + np.clip(t, 0.0, 1.0) * d
    return t, float(np.hypot(*(np.asarray(p, float) - q)))


def chamada_meio(des) -> list[str]:
    out = []
    for fo, v in _detalhes(des):
        for c in v.cotas:
            f = c.get("barra")
            if c.get("tipo") != "drot" or f not in v.geo.barras:
                continue
            k = list(v.geo.barras).index(f)
            a, b = np.asarray(v.geo.eixos[k], float) / v.escala
            if float(np.hypot(*(b - a))) < 6.0:                     # peça vista de topo / curta: sem meio
                continue
            t, _d = _param(v, f, c["ponta"])
            if not MEIO_TOL[0] <= t <= MEIO_TOL[1]:
                out.append(f"folha {fo.numero} {v.titulo}: {c['texto']!r} aponta a {t:.0%} da peça (fora do meio)")
    return out


def chamada_cruza(des) -> list[str]:
    from nucleo.detalhe import detalhe_lugar as DL, chamada_livre as CL
    from nucleo.detalhe.detalhe_rota import sobre_linha
    out = []
    for fo, v in _detalhes(des):
        for c in v.cotas:
            f = c.get("barra")
            if c.get("tipo") != "drot" or f not in v.geo.barras:
                continue
            O = DL._outras(v, f)
            S = DL.segs_geo(v)
            n = int(DL.cruzamentos(c["ponta"], c["pos"], O).sum())
            if not n or CL.encerrada(v, f):                 # peça dentro de outra: cruzar é inevitável (8b)
                continue
            rp = float(getattr(v, "circulo", None) or 0.0) / v.escala or 1e6
            ls = [(o["ponta"], o["pos"]) for o in v.cotas if o is not c and o.get("tipo") in ("drot", "dsolda")
                  and o.get("pos") is not None]             # rota livre = sem peça E sem outra chamada (29/dez)
            livre = [p for p, _t in DL._pontos_barra(v, f, rp) if not DL.cruzamentos(p, c["pos"], O).any()
                     and not (ls and DL.cruzamentos(p, c["pos"], ls).any())
                     and not sobre_linha(p, c["pos"], S)]       # nem correndo sobre uma aresta (pior que cruzar)
            if livre:
                out.append(f"folha {fo.numero} {v.titulo}: {c['texto']!r} cruza {n} peça(s) com rota livre")
    return out


def solda_longa(des, maximo: float = SETA_MAX) -> list[str]:
    out = []
    for fo, v in _detalhes(des):
        for c in v.cotas:
            if c.get("tipo") == "dsolda" and c.get("pos") is not None:
                for p in [c["ponta"]] + list(c.get("pontas2") or ()):
                    L = math.hypot(c["pos"][0] - p[0], c["pos"][1] - p[1])
                    if L > maximo:
                        out.append(f"folha {fo.numero} {v.titulo}: seta de solda com {L:.0f} mm")
    return out


def _linha(c, v):
    """(orientação, posição da linha no papel, faixa) de uma cota h/v automática."""
    from nucleo.detalhe.primitivas import prims_cota
    hw, hh = v.meia
    ls = [p for p in prims_cota(c, hw, hh, v.escala, v.cx, v.cy) if p[0] == "l"]
    k = 1 if c["tipo"] == "h" else 0
    seg = [p for p in ls if abs(p[1 + k] - p[3 + k]) < 1e-9 and abs(p[2 - k] - p[4 - k]) > 1e-6]
    if not seg:
        return None
    p = max(seg, key=lambda p: abs(p[2 - k] - p[4 - k]))
    a, b = sorted((p[2 - k], p[4 - k]))
    return c["tipo"], p[1 + k], (a, b)


def paralelas(des, minimo: float = PARALELA_MIN) -> list[str]:
    out = []
    for fo, v in _detalhes(des):
        ls = [x for x in (_linha(c, v) for c in v.cotas if c.get("tipo") in ("h", "v") and not c.get("oculta"))
              if x is not None]
        for i, (o1, y1, (a1, b1)) in enumerate(ls):
            for o2, y2, (a2, b2) in ls[i + 1:]:
                if o1 == o2 and 1e-6 < abs(y1 - y2) < minimo and min(b1, b2) - max(a1, a2) > 1.0:
                    out.append(f"folha {fo.numero} {v.titulo}: cotas paralelas a {abs(y1 - y2):.1f} mm")
    return out


def fora(des) -> list[str]:
    """Junta da solda e vértice do ângulo dentro do detalhe: do círculo ou, na base típica, da elevação."""
    out = []
    for fo, v in _detalhes(des):
        R = getattr(v, "circulo", None)
        if not R:
            out += _fora_caixa(fo, v) if str(v.id).split("/")[-1].startswith("base:") else []
            continue
        rp = float(R) / v.escala
        for c in v.cotas:
            p = c.get("ponta") if c.get("tipo") == "dsolda" else (c.get("pts") or [None])[0] \
                if c.get("tipo") == "dang" else None
            if p is not None and math.hypot(*p) > rp + 0.5:
                out.append(f"folha {fo.numero} {v.titulo}: {c['tipo']} fora do círculo do detalhe")
    return out


def _fora_caixa(fo, v) -> list[str]:
    x0, y0, x1, y1 = v.geo.caixa
    a, b = v.local(x0, y0), v.local(x1, y1)
    out = []
    for c in v.cotas:
        p = c.get("ponta") if c.get("tipo") == "dsolda" else (c.get("pts") or [None])[0] \
            if c.get("tipo") == "dang" else None
        if p is not None and not (a[0] - 0.5 <= p[0] <= b[0] + 0.5 and a[1] - 0.5 <= p[1] <= b[1] + 0.5):
            out.append(f"folha {fo.numero} {v.titulo}: {c['tipo']} fora do contorno do detalhe")
    return out


def pecas_do_no(des) -> list[str]:
    out = []
    for fo, v in _detalhes(des):
        ok = getattr(v, "pecas_no", None)
        if ok is None:
            continue
        sobra = [f for f in v.geo.barras if f not in ok]
        if sobra:
            out.append(f"folha {fo.numero} {v.titulo}: {len(sobra)} peça(s) de fora do nó")
    return out


def peca_dentro(des) -> list[str]:
    """Linha de uma peça dentro do contorno da peça em que ela chega (nucleo/detalhe/aparar: não aparada no nó)."""
    from nucleo.detalhe.aparar import dentro
    return [f"folha {fo.numero} {v.titulo}: linha da peça {a} dentro da peça {b}"
            for fo, v in _detalhes(des) for a, b in dentro(v.geo)]


def conferir(des) -> list[str]:
    from nucleo.detalhe import conferir_textos as CTX, conferir_chamadas as CCH
    return (chamada_meio(des) + chamada_cruza(des) + solda_longa(des) + paralelas(des) + fora(des)
            + pecas_do_no(des) + peca_dentro(des) + CTX.conferir(des) + CCH.conferir(des))
