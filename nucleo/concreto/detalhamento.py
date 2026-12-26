"""Detalhamento da seção de concreto: o contexto (barras reais, As, ρ, d) e os avisos da norma escolhida
(nucleo.concreto.normas: detalhar_pilar / detalhar_viga), mais as regras geométricas comuns — espaço livre entre
barras, barras que não cabem dentro do estribo e espaçamento máximo entre barras longitudinais."""
from __future__ import annotations

import math

from . import armadura as AR
from .normas import norma
from .normas.comum import aviso


def contexto(s: dict, m=None) -> dict:
    """Tudo o que as regras usam, da seção (dict do SAP2000 com "Concreto") e do modelo (materiais)."""
    from .materiais import fck_de, fyk_de
    c = s["Concreto"]
    forma = str(s.get("Shape", "Rectangular"))
    h = float(s.get("t3", 0) or 0)
    b = float(s.get("t2", 0) or 0) or h
    bs = AR.barras(c, forma, b, h)
    mats = getattr(m, "materiais", {}) if m is not None else {}
    fck = fck_de(m, s["Material"]) if m is not None and s.get("Material") in mats else 25.0
    sup = [q for q in bs if q[0] > 0]
    inf = [q for q in bs if q[0] <= 0]
    Ac = math.pi * h * h / 4 if forma == "Circle" else b * h
    return {"b": b, "h": h, "forma": forma, "barras": bs, "Ac": Ac, "As": AR.area_aco(bs), "conc": c,
            "agregado": float(c.get("agregado", 19.0)), "fck": fck,
            "fyk": fyk_de(m, c.get("aco_long")) if m is not None else 500.0,
            "fywk": fyk_de(m, c.get("aco_estribo")) if m is not None else 500.0,
            "As_inf": AR.area_aco(inf), "As_sup": AR.area_aco(sup),
            "d": AR.altura_util(c, forma, b, h, True), "elemento": c.get("elemento", "pilar")}


def folgas(ctx: dict, horiz, vert, item: str, maximo: float | None) -> list:
    """Espaço livre mínimo entre barras (horiz: mesma linha ou pilar; vert: camadas da viga), barras fora do estribo
    e (pilar) distância máxima entre eixos de barras vizinhas."""
    bs = ctx["barras"]
    out = []
    pilar = ctx.get("elemento") == "pilar"
    pior = None
    for i in range(len(bs)):
        for j in range(i + 1, len(bs)):
            (y1, z1, d1), (y2, z2, d2) = bs[i], bs[j]
            livre = math.hypot(y1 - y2, z1 - z2) - (d1 + d2) / 2
            dm = max(d1, d2)
            precisa = horiz(dm) if (pilar or abs(y1 - y2) < 1.0) else vert(dm)
            if livre < precisa - 1e-6 and (pior is None or livre - precisa < pior[0]):
                pior = (livre - precisa, livre, precisa)
    if pior is not None:
        txt = ("barras sobrepostas" if pior[1] < 0 else
               f"espaço livre entre barras {AR.fmt(round(pior[1], 1))} mm < {AR.fmt(round(pior[2], 1))} mm")
        out.append(aviso("erro", item, txt + " — reduza o nº de barras na camada ou use outra camada"))
    c = ctx["conc"]
    cob = c.get("cobrimento") or {}
    et = float((c.get("estribo") or {}).get("d", 0))
    b, h = ctx["b"], ctx["h"]
    fora = 0
    for y, z, d in bs:
        if ctx["forma"] == "Circle":
            fora += math.hypot(y, z) + d / 2 > h / 2 - float(cob.get("lat", 30)) - et + 0.5
        else:
            lim_y = h / 2 - float(cob.get("sup" if y > 0 else "inf", 30)) - et
            fora += abs(z) + d / 2 > b / 2 - float(cob.get("lat", 30)) - et + 0.5 or abs(y) + d / 2 > lim_y + 0.5
    if fora:
        out.append(aviso("erro", item, f"{fora} barra(s) fora do estribo (respeite o cobrimento)"))
    if maximo and len(bs) > 1:
        viz = max(min(math.hypot(y1 - y2, z1 - z2) for k2, (y2, z2, _) in enumerate(bs) if k2 != k1)
                  for k1, (y1, z1, _) in enumerate(bs))
        if viz > maximo + 1e-6:
            out.append(aviso("erro", item, f"distância entre eixos de barras vizinhas {AR.fmt(round(viz))} mm > "
                                           f"{AR.fmt(round(maximo))} mm"))
    return out


def avisos(s: dict, m=None, nome_norma: str | None = None) -> list:
    """Avisos de detalhamento da seção pela norma (nome_norma; None = a do modelo)."""
    from .normas import norma_do_modelo
    nm = norma(nome_norma or (norma_do_modelo(m) if m is not None else None))
    return avisos_ctx(contexto(s, m), nm)


def avisos_ctx(ctx: dict, nm) -> list:
    """Avisos de um contexto já montado (contexto()) pela norma nm (módulo de nucleo.concreto.normas) — a busca da
    biblioteca monta o contexto 1× por Ø de estribo e só troca o espaçamento em ctx["conc"]["estribo"]["s"]."""
    if not ctx["barras"]:
        return [aviso("erro", "—", "seção sem barras longitudinais")]
    out = nm.detalhar_pilar(ctx) if ctx["elemento"] == "pilar" else nm.detalhar_viga(ctx)
    if ctx["elemento"] == "viga":
        for t in AR.sugerir_camadas(ctx["conc"], ctx["b"]):
            out.append(aviso("aviso", "18.3.2.2" if nm.NOME.startswith("NBR") else "25.2.1", t))
    return out
