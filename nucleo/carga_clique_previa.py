"""Cargas e fixações por clique (nucleo/carga_clique): conferência do que foi digitado antes de aplicar e prévia
(setas com o valor, antes de confirmar) — separadas do arquivo que grava no modelo (r22). carga_clique é lido na
hora (ele reexporta estas funções)."""
from __future__ import annotations

import numpy as np


def avisos_parametros(tipo: str, par: dict) -> list[str]:
    """Problemas do que foi digitado antes de aplicar: valor zero, valor acima do plausível (unidade trocada?)."""
    from nucleo import carga_clique as CC
    if tipo == "apoio":
        av = [] if any(CC.restricao(par)) else ["nenhum grau de liberdade preso: o apoio será RETIRADO dos nós"]
        return av + (["μ tem de ser maior que zero"] if par.get("atrito") and not CC._f(par, "mu") > 0 else [])
    if tipo == "sapata":                         # dados conferidos por nucleo/sapatas_dados.normalizar
        try:
            from nucleo.sapatas_dados import normalizar
            normalizar(par.get("sapata"))
        except ValueError as e:
            return [str(e)]
        return []
    if tipo in CC.NORMA and par.get("norma"):
        return []
    if CC._modo(par) == "comp" and tipo in CC.COMPONENTES:
        return [] if any(CC._f(par, k) for k in CC.COMPONENTES[tipo]) else ["todos os componentes são zero"]
    out = []
    v = CC._f(par, "valor")
    if v == 0 and not (tipo == "dist" and par.get("variavel") and CC._f(par, "valor_fim")):
        out.append("valor zero")
    vmax = max(abs(v), abs(CC._f(par, "valor_fim")) if par.get("variavel") else 0.0)
    if vmax > CC.LIMITE[tipo] and par.get("reparte") != "pressao":
        out.append(f"{vmax:g} {CC.UNIDADE[tipo]} é muito alto — unidade trocada (N em vez de kN)?")
    if tipo == "ponto" and par.get("medida") == "rel" and not 0 <= CC._f(par, "dist") <= 1:
        out.append("distância relativa fora de 0–1")
    if tipo == "dist" and par.get("reparte") == "pressao" and not CC._f(par, "area") > 0:
        out.append("área carregada zero")
    return out


def _seta(ponto, d, valor, comp, texto, **extra) -> dict:
    """Seta com a ponta no ponto, no sentido d × sinal do valor, de comprimento comp."""
    s = d * (np.sign(valor) or 1.0)
    return {"ponto": ponto - s * comp, "vetor": s * comp, "texto": texto, **extra}


def previa(m, tipo: str, sel, par: dict, tam: float = 1000.0) -> list[dict]:
    """O que seria aplicado: [{"ponto", "vetor" (comprimento de desenho), "texto", "no"/"barra"}]. tam = tamanho
    do modelo (escala das setas). Apoio: [{"no", "restricao"}]. Entidades que não existem mais ficam de fora."""
    from nucleo import carga_clique as CC
    if tipo == "sapata":                         # prévia da sapata: sólidos (interface/janela/sapata_vista)
        return []
    if tipo == "apoio":
        r = CC.restricao(par)
        return [{"no": j, "ponto": np.asarray(m.juntas[j], float), "restricao": r} for j in sel if j in m.juntas]
    comp = 0.12 * tam
    if tipo in ("no", "momento"):
        nos = [j for j in sel if j in m.juntas]
        F = CC.forca_no(tipo, nos, par)
        forca = bool(np.any(F[:3]))
        V = F[:3] / 1e3 if forca else F[3:] / 1e6
        mod = float(np.linalg.norm(V))
        if not mod:
            return []
        txt = f"{CC._fmt(mod)} {'kN' if forca else 'kN·m'}"
        return [_seta(np.asarray(m.juntas[j], float), V / mod, 1.0, comp, txt, no=j, momento=not forca)
                for j in nos]
    from nucleo.carga_direcoes import entradas
    out = []
    for e in entradas(m, tipo, sel, par):
        f = e[1]
        b = m.barras[f]
        pi, pj = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        u = (pj - pi) / (float(np.linalg.norm(pj - pi)) or 1.0)
        if e[0] == "pontual":
            x, P = e[3], e[4] / 1e3
            out.append(_seta(pi + u * x, e[2], P, comp, f"{CC._fmt(abs(P))} kN @ {CC._fmt(x, 0)} mm", barra=f))
            continue
        a, bb, qa, qb = e[3]
        mesmo = qa * qb >= 0                       # mesmo sinal: o valor sem sinal (a seta já dá o sentido)
        va, vb = (abs(qa), abs(qb)) if mesmo else (qa, qb)
        for k, x in enumerate(np.linspace(a, bb, 5)):
            q = qa + (qb - qa) * (x - a) / max(bb - a, 1e-9)
            cq = (0.05 + 0.05 * abs(q) / max(abs(qa), abs(qb), 1e-9)) * tam
            txt = (f"{CC._fmt(va)}" + (f" a {CC._fmt(vb)}" if qb != qa else "") + " kN/m") if k == 2 else ""
            out.append(_seta(pi + u * x, e[2], q, cq, txt, barra=f))
    return out
