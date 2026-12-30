"""Desenho das cotas lineares automáticas h/v (saiu de nucleo/detalhe/primitivas, limite de 400 linhas).

Rodada 8c (29/dez, usuário):
- cadeia curta (66|84|84|66, 41|41 da base): as setas dos pontos internos se fundiam num borrão. Ponto interno de
  uma cadeia leva TRAÇO OBLÍQUO (como no desenho técnico, ISO 129-1) quando um dos trechos vizinhos não tem lugar
  para duas setas; com lugar, setas. Pontas externas: sempre seta (para fora quando o trecho é curto);
- texto que não cabe entre as setas e sai além da ponta externa da cadeia ("100 (hef)" do EC A ficava solto acima
  do EL ±0): a seta daquela ponta sai para fora e a linha de cota continua até passar o texto — o texto fica junto
  e paralelo à sua linha.
Conferências: texto_longe (texto fora da extensão da sua linha de cota ou longe dela) e setas_fundidas (setas de
cotas que se sobrepõem)."""
from __future__ import annotations

import math

H_COTA, SETA = 2.5, 2.5                # iguais aos de primitivas (lá importados daqui não: primitivas é a dona)
TRACO = 0.9                            # mm: meio comprimento do traço oblíquo (não chega ao texto, 0,7 mm acima)
CABE_SETAS = 2 * SETA + 2.5            # mm do papel: trecho com lugar para as duas setas
FOLGA_TRACO = 1.3                      # mm: texto acima da linha de cota que tem traço oblíquo (0,7 com setas)
LONGE = H_COTA + 4.0                   # mm: texto mais longe que isto da linha (perpendicular) = solto


def _traco(x: float, y: float) -> tuple:
    """Traço oblíquo a 45° centrado em (x, y) (polígono cheio fino: no PDF/DXF sai como a seta, mais grosso que a
    linha de cota)."""
    u = (TRACO / math.sqrt(2), TRACO / math.sqrt(2))
    e = 0.15 / math.sqrt(2)
    return ("p", [(x - u[0] - e, y - u[1] + e), (x + u[0] - e, y + u[1] + e),
                  (x + u[0] + e, y + u[1] - e), (x - u[0] + e, y - u[1] - e)], True)


def marcas(c: dict, a: float, b: float, escala: float) -> tuple[str, str]:
    """("seta" | "traco") em a e em b: traço no ponto interno da cadeia quando um dos trechos é curto."""
    viz = tuple(c.get("viz") or (None, None))
    L = abs(b - a)
    out = []
    for n in viz[:2]:
        interno = n is not None
        curto = L < CABE_SETAS or (interno and abs(float(n)) / escala < CABE_SETAS)
        out.append("traco" if interno and curto else "seta")
    return out[0], out[1]


def prims_hv(c: dict, hw: float, hh: float, escala: float, cx: float, cy: float) -> list:
    """Primitivas da cota h (embaixo; "acima": junto da peça de cima) ou v (à esquerda), no papel relativo ao
    centro da vista."""
    from nucleo.detalhe.primitivas import EXT_ALEM, EXT_FOLGA, FINA, _seta
    t = c["texto"]
    lado = float(c["lado"])
    if c["tipo"] == "v":
        a, b = (c["a"] - cy) / escala, (c["b"] - cy) / escala
        pos = float(c.get("base", -hw)) - lado      # base: borda da peça medida (detalhe), senão a da vista
    else:
        a, b = (c["a"] - cx) / escala, (c["b"] - cx) / escala
        pos = float(c.get("base", -hh)) + (lado if c.get("acima") else -lado)     # acima: junto da peça de cima
    m, sobe = meio_texto(c, a, b, escala, t)
    from nucleo.detalhe.largura import largura
    w = largura(t, H_COTA) + 0.6
    lo, hi = min(a, b), max(a, b)
    fora = abs(b - a) < 2.4 * SETA
    marca = marcas(c, a, b, escala)
    l0, l1 = lo, hi                                  # linha de cota: cresce com as setas de fora e o texto de fora
    out = []
    for v, s, ch, mk in ((a, -1.0, "pa", marca[0]), (b, 1.0, "pb", marca[1])):
        alem = (m + w / 2 < v + 0.1) if s < 0 else (m - w / 2 > v - 0.1)     # texto além desta ponta
        sai = mk == "seta" and (fora or (alem and not sobe))
        sd = -s if sai else s
        if sai:
            l0, l1 = min(l0, v - SETA - 1.0), max(l1, v + SETA + 1.0)
        if c["tipo"] == "h" and c.get("acima"):
            y0 = (float(c[ch]) - cy) / escala + EXT_FOLGA if ch in c else hh + 1.0
            out.append(("l", v, min(y0, pos - 1.0), v, pos + EXT_ALEM, FINA))
            ponta = (v, pos, sd, 0.0)
        elif c["tipo"] == "h":                     # extensão: do ponto medido (folga EXT_FOLGA) até além da cota
            y0 = (float(c[ch]) - cy) / escala - EXT_FOLGA if ch in c else -hh - 1.0
            out.append(("l", v, max(y0, pos + 1.0), v, pos - EXT_ALEM, FINA))
            ponta = (v, pos, sd, 0.0)
        else:
            x0 = (float(c[ch]) - cx) / escala - EXT_FOLGA if ch in c else -hw - 1.0
            out.append(("l", max(x0, pos + 1.0), v, pos - EXT_ALEM, v, FINA))
            ponta = (pos, v, 0.0, sd)
        out.append(_traco(*ponta[:2]) if mk == "traco" else _seta(*ponta))
    l0, l1 = min(l0, m - w / 2), max(l1, m + w / 2)   # o texto acompanha a sua linha (ou o prolongamento dela)
    g = FOLGA_TRACO if "traco" in marca else 0.7     # o traço oblíquo não encosta no texto
    if c["tipo"] == "h":
        out += [("l", l0, pos, l1, pos, FINA), ("t", m, pos + g + sobe, H_COTA, t, "cb", 0.0)]
    else:
        out += [("l", pos, l0, pos, l1, FINA), ("t", pos - g - sobe, m, H_COTA, t, "cb", 90.0)]
    return out


def meio_texto(c, a: float, b: float, escala: float, t: str) -> tuple[float, float]:
    """(posição do texto ao longo da cota, quanto sobe): no meio; o texto que não cabe entre as extensões de um
    trecho da cadeia sai para o lado do vizinho grande (antes de a ou depois de b, além da seta) e, entre dois
    vizinhos pequenos, sobe uma linha (29/dez: "41" sobre "41" no detalhe da base)."""
    from nucleo.detalhe.largura import largura
    w = largura(t, H_COTA) + 0.6
    if c.get("tm") is not None and w <= abs(b - a):   # fora do meio (linha do EL no meio — detalhe_rota); só cabe
        return a + float(c["tm"]) * (b - a), 0.0
    if "viz" not in c or w <= abs(b - a):
        return (a + b) / 2, 0.0

    def cabe(n, tv):                              # o vizinho: o texto dele no meio e este ao lado, além da seta
        return n is not None and abs(n) / escala >= 2 * (SETA + 1.0 + w) + largura(tv, H_COTA)
    pv, nx, k, tp, tn = (tuple(c["viz"]) + (0, "", ""))[:5]
    ov = (w - abs(b - a)) / 2                     # quanto o texto centrado passa de cada lado

    def livre(n, tv):                             # folga do vizinho até o texto dele (sem vizinho: à vontade)
        return 1e9 if n is None else (abs(n) / escala - largura(tv, H_COTA)) / 2 - 0.5
    fim = pv is None or nx is None                # ponta da cadeia: sai para fora, junto da seta (8c, "66" da base)
    if not fim and ov <= 0.3 and ov <= livre(pv, tp) and ov <= livre(nx, tn):   # passa quase nada das extensões
        return (a + b) / 2, 0.0                   # (mais, a extensão corta o texto — 29/dez, "41" da base)
    if cabe(pv, tp) or pv is None:                # 1º trecho: além da ponta da cadeia (29/dez, "50" da placa)
        return a - SETA - 0.5 - w / 2, 0.0
    if cabe(nx, tn) or nx is None:
        return b + SETA + 0.5 + w / 2, 0.0
    lado = -1.0 if k % 2 else 1.0                 # vizinhos pequenos: um texto para cada lado do meio
    if c["tipo"] == "h":                          # embaixo da linha de cota, além das extensões (por cima, as
        return (a + b) / 2 + lado * (w / 2 + 0.2), -(H_COTA + 3.0)   # extensões dos vizinhos cortavam — 29/dez)
    return (a + b) / 2 + lado * (w / 2 + 0.2), H_COTA + 1.5


def _linha_texto(ps: list, tipo: str):
    """(linha de cota (x0, y0, x1, y1), caixa do texto) das primitivas de uma cota h/v."""
    from nucleo.detalhe.ocupacao import caixa_texto
    ts = [p for p in ps if p[0] == "t" and str(p[4]).strip()]
    ls = [p for p in ps if p[0] == "l" and ((p[2] == p[4]) if tipo == "h" else (p[1] == p[3]))]
    if not ts or not ls:
        return None, None
    ln = max(ls, key=lambda p: abs(p[3] - p[1]) + abs(p[4] - p[2]))
    p = ts[0]
    return ln[1:5], caixa_texto(p[1], p[2], p[3], p[4], p[5], p[6] if len(p) > 6 else 0.0)


def longe(ps: list, tipo: str) -> bool:
    """O texto da cota não acompanha a sua linha: fora da extensão dela (ao longo) ou longe dela (perpendicular)."""
    ln, r = _linha_texto(ps, tipo)
    if ln is None:
        return False
    if tipo == "h":
        x0, x1, y = min(ln[0], ln[2]), max(ln[0], ln[2]), ln[1]
        ao_longo = min(r.x2, x1) - max(r.x, x0)                 # sobreposição do texto com a linha
        perp = max(r.y - y, y - r.y2, 0.0)
        return ao_longo < 0.5 * (r.x2 - r.x) or perp > LONGE
    y0, y1, x = min(ln[1], ln[3]), max(ln[1], ln[3]), ln[0]
    ao_longo = min(r.y2, y1) - max(r.y, y0)
    perp = max(r.x - x, x - r.x2, 0.0)
    return ao_longo < 0.5 * (r.y2 - r.y) or perp > LONGE


def _setas(ps: list) -> list:
    return [p[1] for p in ps if p[0] == "p" and len(p[1]) == 3]


def _caixa(t) -> tuple:
    xs, ys = [q[0] for q in t], [q[1] for q in t]
    return min(xs), min(ys), max(xs), max(ys)


def fundidas(listas: list) -> int:
    """Pares de setas (triângulos) de cotas h/v que se sobrepõem (área comum das caixas > 25 % da seta): o borrão
    das cadeias curtas. listas = primitivas de cada cota da vista."""
    ts = [_caixa(t) for ps in listas for t in _setas(ps)]
    n = 0
    for i in range(len(ts)):
        for j in range(i + 1, len(ts)):
            a, b = ts[i], ts[j]
            if a == b:
                continue
            w = min(a[2], b[2]) - max(a[0], b[0])
            h = min(a[3], b[3]) - max(a[1], b[1])
            if w > 0 and h > 0 and w * h > 0.25 * min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])):
                n += 1
    return n


def conferir(des) -> list[str]:
    """Todas as folhas: texto de cota longe da sua linha e setas fundidas. [texto] (vazio = ok)."""
    from nucleo.detalhe.primitivas import prims_cota
    out = []
    for fo in des.folhas:
        for v in fo.vistas:
            hw, hh = v.meia
            cs = [c for c in v.cotas if c.get("tipo") in ("h", "v") and not c.get("oculta") and not c.get("usuario")]
            ls = [prims_cota(c, hw, hh, v.escala, v.cx, v.cy) for c in cs]
            for c, ps in zip(cs, ls):
                if longe(ps, c["tipo"]):
                    out.append(f"folha {fo.numero} {v.titulo}: texto {c['texto']!r} longe da sua cota")
            for tipo in ("h", "v"):
                n = fundidas([ps for c, ps in zip(cs, ls) if c["tipo"] == tipo])
                if n:
                    out.append(f"folha {fo.numero} {v.titulo}: {n} par(es) de setas fundidas nas cotas {tipo}")
    return out
