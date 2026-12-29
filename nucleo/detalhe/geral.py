"""Prancha geral do detalhamento (folha tipo "geral"): várias vistas numa folha, cada uma com a sua escala, como a
planta de um galpão —

    ┌ OBRA  <nome do projeto> ───────────────────────────────────────────────┐
    │ PÓRTICO — EIXO n (elevação do pórtico)  │  VISTA ISOMÉTRICA              │
    │─────────────────────────────────────────│                                │
    │ VISTA SUPERIOR      │ VISTA LATERAL      │  QUANTIDADES CONSOLIDADAS      │
    │                     │                    │  carimbo                       │
    └──────────────────────────────────────────────────────────────────────────┘

Pórtico = o plano de eixo (perpendicular à direção numerada) com mais barras; empate, o mais perto do meio. Nas
ortogonais: malha de eixos com bolhas, cadeia de vãos + total, níveis com nome (base, topo do pilar, cumeeira); no
pórtico, também a cadeia dos nós do banzo em cima e, com a opção "rotulos", o item e o comprimento de cada barra.
Opção "cores" (estado "opcoes"): perfis coloridos por família (forma da seção), com a cor na tabela de quantidades —
vale para todas as folhas. Títulos em 2 linhas: "VISTA X" / "ESCALA 1:N"."""
from __future__ import annotations

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import cotas as C, eixos as EX, formatos as F, projecao as P, tabela as T

H_OBRA = 14.0                       # mm: faixa "OBRA" no alto da moldura
COLUNAS = ("Perfil", "Comprimento total (m)", "Peso total (kg)")
TITULO_TAB = "QUANTIDADES CONSOLIDADAS"
H_TIT = 6.0
# (esquerda, direita, baixo, cima) em volta de cada vista: cotas, bolhas, níveis com nome e o título em 2 linhas
PAD_ELEV = (22.0, 44.0, 32.0, 22.0)
PAD_SUP = (36.0, 6.0, 32.0, 14.0)
PAD_ISO = (6.0, 6.0, 16.0, 6.0)
MAX_TAB = 0.5                       # fração da altura acima do carimbo que a tabela de quantidades pode ocupar
LARG_MIN_TAB = 90.0                 # mm: largura mínima de cada coluna da tabela de quantidades dividida
MIN_COLUNA = 40.0                   # mm: coluna à esquerda do carimbo mais estreita que isto → faixas (folha em pé)
PALETA = ("#1565c0", "#e65100", "#2e7d32", "#6a1b9a", "#00838f", "#ad1457", "#5d4037", "#9e9d24", "#37474f")
IDS = ("g:portico", "g:iso", "g:superior", "g:lateral")
ESC_MAX_AUTO = 100                  # prancha geral sem formato escolhido: maior 1:n aceito antes de passar a A2/A1
FORMATOS_AUTO = ("A2", "A1")
TIPO_ID = {"g:iso": "iso", "g:superior": "superior", "g:lateral": "lateral"}


def familia(m, secao) -> str:
    from nucleo.lista_material import NOMES_FORMA
    sh = str((m.secoes.get(secao) or {}).get("Shape", "") or "")
    return NOMES_FORMA.get(sh) or sh or "Outros"


def paleta(m) -> dict:
    """Família → cor (na ordem alfabética das famílias do modelo: a mesma cor em todas as folhas)."""
    fams = sorted({familia(m, b.get("secao")) for b in m.barras.values() if b.get("secao") in m.secoes})
    return {f: PALETA[k % len(PALETA)] for k, f in enumerate(fams)}


def cores_barras(m) -> dict:
    """Barra → cor da família do perfil."""
    pal = paleta(m)
    return {f: pal[familia(m, b.get("secao"))] for f, b in m.barras.items() if b.get("secao") in m.secoes}


def quantidades(m, lista) -> list[dict]:
    """Por perfil (seção): comprimento total (m) e peso total (kg); demais peças pelo título (com a quantidade),
    só o peso."""
    por: dict = {}
    for it in lista.itens:
        ps = it.chave.split("|")
        if ps[0] == "perfil":
            s = m.secoes.get(ps[1]) or {}
            from nucleo.detalhe.nominal import nominal              # 'Ø 1" x 3/16"' quando o nome confere
            k = nominal(str(s.get("Shape") or ""), str(s.get("Perfil") or ""), float(s.get("t3") or 0),
                        float(s.get("tw") or 0)) or I.nome(str(s.get("Perfil") or ps[1]))
            fam = familia(m, ps[1])
        else:
            k, fam = it.titulo, None
        q = por.setdefault(k, {"perfil": k, "L": None, "massa": 0.0, "familia": fam, "qtd": 0})
        q["qtd"] += int(it.qtd)
        if it.comprimento is not None and ps[0] == "perfil":
            q["L"] = (q["L"] or 0.0) + it.qtd * float(it.comprimento) / 1000.0
        q["massa"] += float(it.massa_total or 0.0)
    for q in por.values():
        if q["familia"] is None:
            q["perfil"] = f"{q['perfil']} ({q['qtd']} {I.t('pç')})"
    return sorted(por.values(), key=lambda q: (q["L"] is None, q["perfil"]))


def _num(v, casas) -> str:
    return "" if v is None else f"{v:.{casas}f}".replace(".", I.decimal())


def linhas_quantidades(qs: list[dict]) -> list[list[str]]:
    out = [[q["perfil"], _num(q["L"], 2), _num(q["massa"], 1) if q["massa"] or q["L"] else ""] for q in qs]
    if qs:
        out.append([I.t("Total"), _num(sum(q["L"] or 0.0 for q in qs), 2), _num(sum(q["massa"] for q in qs), 1)])
    return out


def portico(m, barras, rot) -> tuple | None:
    """(tipo da vista, barras do plano, rótulo do eixo) — o pórtico com mais barras na direção numerada."""
    if not barras:
        return None
    J = {f: (np.asarray(m.juntas[m.barras[f]["i"]], float), np.asarray(m.juntas[m.barras[f]["j"]], float))
         for f in barras}
    nos = np.array([p for a in J.values() for p in a])
    ext = nos.max(axis=0) - nos.min(axis=0)
    ordem = [rot.get("numeros", "x")] + [k for k in ("x", "y") if k != rot.get("numeros", "x")]
    for k in ordem:
        idx = 0 if k == "x" else 1
        tol = max(C.TOL, 0.06 * float(ext[idx]))
        ps = rot.get(k) or []
        meio = (len(ps) - 1) / 2
        melhor = None
        for n, (p, t) in enumerate(ps):
            fs = [f for f, (a, b) in J.items() if abs(a[idx] - p) <= tol and abs(b[idx] - p) <= tol]
            chave = (len(fs), -abs(n - meio))
            if len(fs) >= 3 and (melhor is None or chave > melhor[0]):
                melhor = (chave, fs, t)
        if melhor is not None:
            return ("lateral" if k == "x" else "frontal"), melhor[1], melhor[2]
    return None


def colunas_tabela(n_lin: int, w: float, h_max: float) -> int:
    """Em quantas colunas lado a lado a tabela de quantidades se divide: a menor que não passa de h_max, com cada
    coluna de pelo menos LARG_MIN_TAB mm (muitos perfis: antes a tabela passava da moldura no A4 deitado e espremia a
    isométrica no A3)."""
    nc = 1
    while (H_TIT + T.H_CAB + -(-n_lin // nc) * T.H_LIN > h_max and nc < n_lin
           and w / (nc + 1) >= LARG_MIN_TAB):
        nc += 1
    return nc


def _celulas(fo, n_lin: int):
    """Retângulos: faixa da obra, tabela de quantidades, pórtico, isométrica, superior e lateral."""
    mod = fo.modelo
    r, c, g = F.moldura(fo.formato, mod), F.carimbo(fo.formato, mod), T.FOLGA
    topo = r.y2 - H_OBRA
    nc = colunas_tabela(n_lin, c.w, MAX_TAB * (topo - c.y2 - 2 * g))
    th = H_TIT + T.H_CAB + -(-n_lin // nc) * T.H_LIN
    tab = F.Ret(c.x, c.y2 + g, c.w, th)
    obra = F.Ret(r.x, topo, r.w, H_OBRA)
    if F.retrato(fo.formato) or c.x - r.x - 2 * g < MIN_COLUNA:
        # folha em pé (carimbo na largura toda): sem coluna à esquerda — faixas da largura toda acima da tabela,
        # pórtico em cima, isométrica no meio, superior e lateral embaixo (erros-44: antes a coluna tinha largura
        # negativa ou de poucos mm e as vistas saíam a 1:1000, umas por cima das outras)
        y0 = tab.y2 + g
        h = max(topo - g - y0, 30.0)
        hp, hi = 0.4 * h, 0.3 * h
        x, w = r.x + g, r.w - 2 * g
        return (obra, tab, F.Ret(x, y0 + h - hp, w, hp), F.Ret(x, y0 + h - hp - hi, w, hi),
                F.Ret(x, y0, w, h - hp - hi))
    base = r.y + g if c.x > r.x + 0.5 * r.w else c.y2 + g
    esq = F.Ret(r.x + g, base, c.x - r.x - 2 * g, topo - base - g)
    iso = F.Ret(c.x, tab.y2 + g, c.w, topo - tab.y2 - 2 * g)
    h1 = esq.h * 0.5
    return (obra, tab, F.Ret(esq.x, esq.y + esq.h - h1, esq.w, h1), iso, F.Ret(esq.x, esq.y, esq.w, esq.h - h1))


def _encaixar(V, tipo, vid, titulo, geo, cel, pad, esc_folha, estilo="geral"):
    pe, pd, pb, pc = pad
    w, h = max(cel.w - pe - pd, 10.0), max(cel.h - pb - pc, 10.0)
    n = esc_folha or F.escala_que_cabe(geo.largura, geo.altura, w, h)
    x0, y0, x1, y1 = geo.caixa
    v = V(tipo, titulo, geo, float(n), (cel.x + pe + w / 2, cel.y + pb + h / 2), (x0 + x1) / 2, (y0 + y1) / 2,
          id=vid)
    v.estilo = estilo
    return v


def _lado_a_lado(cel, a, b, esc_folha=None):
    """Divide a célula em 2 (esquerda, direita) para as vistas a e b ((geo, pad)) caberem na MESMA escala, a menor
    possível; a sobra fica dividida igualmente."""
    def larg(g, pad, n):
        return g.largura / n + pad[0] + pad[1]

    def alt(g, pad, n):
        return g.altura / n + pad[2] + pad[3]
    n = esc_folha
    if not n:
        n = F.AUTO[-1]
        for k in F.AUTO:
            if larg(*a, k) + larg(*b, k) <= cel.w and max(alt(*a, k), alt(*b, k)) <= cel.h:
                n = k
                break
    wa, wb = larg(*a, n), larg(*b, n)
    sobra = max(0.0, cel.w - wa - wb) / 2
    wa = min(cel.w * 0.8, wa + sobra)
    return F.Ret(cel.x, cel.y, wa, cel.h), F.Ret(cel.x + wa, cel.y, cel.w - wa, cel.h)


def compor(fo, m, geos, lista, esc_folha=None):
    """Vistas e blocos da prancha geral (fo.vistas, fo.extras)."""
    from nucleo.detalhe.folha import Vista
    ex = geos.extra                                     # guardados com as projeções (cache do editor)
    rot = ex.get("rotulos")
    if rot is None:
        rot = ex["rotulos"] = EX.rotulos(m, geos.g3d.barras)
    qs = quantidades(m, lista)
    obra, tab, cp, ci, cb = _celulas(fo, len(linhas_quantidades(qs)))
    fo.extras = {"obra": obra, "tabela": tab, "quantidades": qs, "rotulos": rot}
    pt = ex.get("portico")
    if pt is None:
        info = portico(m, geos.g3d.barras, rot)
        pt = ex["portico"] = (info, P.projetar(P.parte(m, geos.g3d, info[1]), info[0]) if info else None)
    if pt[0] is not None:
        tipo, _fs, t = pt[0]
        tit = f"{I.t('PÓRTICO')} — {I.t('EIXO')} {t}"
        fo.vistas.append(_encaixar(Vista, tipo, "g:portico", tit, pt[1], cp, PAD_ELEV, esc_folha))
    fo.vistas.append(_encaixar(Vista, "iso", "g:iso", I.t(P.NOMES["iso"]), geos["iso"], ci, PAD_ISO, esc_folha))
    su, la = geos["superior"], geos["lateral"]
    cs, cl = _lado_a_lado(cb, (su, PAD_SUP), (la, PAD_ELEV), esc_folha)
    fo.vistas.append(_encaixar(Vista, "superior", "g:superior", I.t(P.NOMES["superior"]), su, cs, PAD_SUP, esc_folha))
    fo.vistas.append(_encaixar(Vista, "lateral", "g:lateral", I.t(P.NOMES["lateral"]), la, cl, PAD_ELEV, esc_folha))


def compor_formato(fo, m, geos, lista, esc_folha=None, auto: bool = False):
    """compor; auto (folha sem formato escolhido, sem escala e sem modelo de folha): A3 → A2 → A1, o primeiro em que
    nenhuma vista fica menor que 1:ESC_MAX_AUTO (senão o A1). → a folha composta (outra Folha no formato novo)."""
    from dataclasses import replace
    compor(fo, m, geos, lista, esc_folha)
    if not auto or esc_folha:
        return fo
    for fmt in FORMATOS_AUTO:
        if max((v.escala for v in fo.vistas), default=0) <= ESC_MAX_AUTO:
            break
        fo = replace(fo, formato=fmt, vistas=[], extras={})
        compor(fo, m, geos, lista, esc_folha)
    return fo


def anotar(m, v, lista, est, rot) -> list[dict]:
    """Cotas automáticas de uma vista da prancha geral (ids com o id da vista: não colidem com os da folha 2)."""
    if v.nome == "iso" or not len(v.geo.barras):
        return []
    cs = [dict(c, id=v.id + c["id"][len(v.nome):]) for c in C.cotas_vista(m, v.geo) if c["tipo"] != "el"]
    if v.nome == "superior":
        return cs + EX.grade(v.nome, v.id, rot, 6.0, 26.0)
    cs += EX.niveis(m, v.id, v.geo.barras)
    hs = EX.parciais(m, v.geo, v.id, 6.0) if v.id.endswith("g:portico") else []
    cs += hs + EX.grade(v.nome, v.id, rot, 16.0 if hs else 6.0, 26.0)
    for c in hs:                                        # vão curto demais para o texto: começa oculto
        if abs(c["b"] - c["a"]) / v.escala < 0.62 * 2.5 * len(c["texto"]) + 1.0:
            c["oculta_auto"] = True
    if (est.get("opcoes") or {}).get("rotulos") and v.id.endswith("g:portico"):
        r = EX.rotulos_barras(m, v.geo, v.id, lista.por_barra)
        if r:
            cs.append(r)
    return cs


# ---- primitivas dos blocos da prancha -------------------------------------------------------------------------------
def grupos(fo, pal: dict | None) -> list:
    """Faixa "OBRA" (duplo clique edita o campo Projeto) e a tabela de quantidades consolidadas."""
    from nucleo.detalhe.primitivas import FINA, GROSSA, Grupo
    ex = getattr(fo, "extras", None) or {}
    out = []
    o = ex.get("obra")
    if o is not None:
        nome = fo.campos.get("projeto") or fo.campos.get("titulo") or ""
        pr = [("l", 0, 0, o.w, 0, GROSSA), ("t", 3.0, o.h / 2, 2.5, I.t("OBRA"), "em", 0.0),
              ("l", 18.0, 2.0, 18.0, o.h - 2.0, FINA), ("t", 22.0, o.h / 2, 5.0, nome, "em", 0.0)]
        out.append(Grupo("campo:obra", "CARIMBO", (o.x, o.y), pr, "campo",
                         dados={"chave": "projeto", "w": o.w, "h": o.h}))
    t = ex.get("tabela")
    if t is not None and ex.get("quantidades"):
        out.append(Grupo("tabela:quant", "TABELA", (t.x, t.y), _tabela(t, ex["quantidades"], pal), "tabela"))
    return out


def _tabela(t, qs, pal) -> list:
    """Tabela de quantidades no retângulo t; mais alta que t: em colunas lado a lado (cabeçalho repetido)."""
    from nucleo.detalhe.primitivas import MEDIA
    lin = linhas_quantidades(qs)
    por = max(1, int(round((t.h - H_TIT - T.H_CAB) / T.H_LIN)))
    nc = -(-len(lin) // por)
    w = t.w / nc
    yc = por * T.H_LIN                                  # base do cabeçalho
    pr = [("l", 0, 0, t.w, 0, MEDIA), ("l", 0, t.h, t.w, t.h, MEDIA), ("l", 0, 0, 0, t.h, MEDIA),
          ("l", t.w, 0, t.w, t.h, MEDIA), ("t", t.w / 2, yc + T.H_CAB + H_TIT / 2, 3.0, I.t(TITULO_TAB), "cm", 0.0)]
    for k in range(nc):
        pr += _coluna(k * w, w, yc, lin[k * por:(k + 1) * por], qs[k * por:(k + 1) * por], pal, k == nc - 1,
                      (0.5, 0.75) if nc == 1 else (0.44, 0.74))
    return pr


def _coluna(x, w, yc, lin, qs, pal, ultima, fr) -> list:
    """Uma coluna da tabela (cabeçalho + linhas); fr = frações da largura onde começam Comprimento e Peso."""
    from nucleo.detalhe.primitivas import FINA, MEDIA
    xs = [x, x + w * fr[0], x + w * fr[1], x + w]
    hl, hc = T.H_LIN, T.H_CAB
    pr = [("l", x, 0, x, yc + hc, MEDIA), ("l", x, yc + hc, x + w, yc + hc, MEDIA)]
    pr += [("l", xx, yc - len(lin) * hl, xx, yc + hc, FINA) for xx in xs[1:-1]]
    pr += [("l", x, yc - k * hl, x + w, yc - k * hl, MEDIA if ultima and k == len(lin) - 1 else FINA)
           for k in range(0, len(lin) + 1)]
    for x0, x1, s in zip(xs[:-1], xs[1:], COLUNAS):
        pr.append(("t", (x0 + x1) / 2, yc + hc / 2, T.H_TXT, I.t(s), "cm", 0.0))
    for i, row in enumerate(lin):
        y = yc - (i + 0.5) * hl
        q = qs[i] if i < len(qs) else None
        dx = 0.0
        if pal and q is not None and q.get("familia") in pal:
            pr.append(("lc", np.array([[[x + T.PAD, y], [x + T.PAD + 4.0, y]]]), 2.4, pal[q["familia"]]))
            dx = 6.0
        pr.append(("t", x + T.PAD + dx, y, T.H_TXT, row[0], "em", 0.0))
        pr += [("t", (x0 + x1) / 2, y, T.H_TXT, s, "cm", 0.0) for x0, x1, s in zip(xs[1:-1], xs[2:], row[1:])]
    return pr
