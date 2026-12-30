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
PADS = {"g:portico": PAD_ELEV, "g:iso": PAD_ISO, "g:superior": PAD_SUP, "g:lateral": PAD_ELEV}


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
    from nucleo.detalhe.blocos import linha_lista                   # blocos de concreto da base
    bl = [{"perfil": f"{b['espec']} ({b['qtd']} {I.t('pç')})", "L": None, "massa": 0.0, "familia": None,
           "qtd": b["qtd"]} for b in linha_lista(m)]
    return sorted(por.values(), key=lambda q: (q["L"] is None, q["perfil"])) + bl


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


def _fila(cel, itens, esc_folha=None, vertical: bool = False) -> list:
    """Divide a célula em len(itens) lado a lado (vertical: de cima para baixo; itens = [(geo, pad)]) na mesma
    escala, a menor em que todas cabem; a sobra é dividida igualmente. Nenhuma escala serve: tamanhos proporcionais
    à necessidade em 1:1000."""
    def larg(g, pad, n):
        return g.largura / n + pad[0] + pad[1]

    def alt(g, pad, n):
        return g.altura / n + pad[2] + pad[3]
    ao, tr, L = (alt, larg, cel.h) if vertical else (larg, alt, cel.w)
    ns = [esc_folha] if esc_folha else list(F.AUTO)
    n = next((k for k in ns if sum(ao(*a, k) for a in itens) <= L
              and max(tr(*a, k) for a in itens) <= (cel.w if vertical else cel.h)), ns[-1])
    ws = [ao(*a, n) for a in itens]
    tot = sum(ws)
    ws = [w + (L - tot) / len(ws) for w in ws] if tot <= L else [w * L / tot for w in ws]
    if vertical:
        ys = cel.y2 - np.cumsum(ws)
        return [F.Ret(cel.x, float(y), cel.w, h) for y, h in zip(ys, ws)]
    xs = np.cumsum([cel.x] + ws)
    return [F.Ret(float(x), cel.y, w, cel.h) for x, w in zip(xs, ws)]


def compor(fo, m, geos, lista, esc_folha=None, arranjo: str = "coluna"):
    """Vistas e blocos da prancha geral (fo.vistas, fo.extras) no arranjo dado (nucleo/detalhe/arranjo_geral).
    → False se o arranjo não serve nesta folha."""
    from nucleo.detalhe import arranjo_geral as AR
    from nucleo.detalhe.folha import Vista
    ex = geos.extra                                     # guardados com as projeções (cache do editor)
    rot = ex.get("rotulos")
    if rot is None:
        rot = ex["rotulos"] = EX.rotulos(m, geos.g3d.barras)
    qs = quantidades(m, lista)
    pt = ex.get("portico")
    if pt is None:
        info = portico(m, geos.g3d.barras, rot)
        g3 = getattr(geos, "g3d_inteiro", geos.g3d)
        pt = ex["portico"] = (info, P.projetar(P.parte(m, g3, info[1]), info[0]) if info else None)

    def h_min(g, pad):
        return g.altura / F.AUTO[-1] + pad[2] + pad[3]
    gi = getattr(geos, "inteira", geos.__getitem__)          # sem a vista interrompida (nucleo/detalhe/quebra)
    mins = (h_min(pt[1], PAD_ELEV) if pt[0] else 0.0, h_min(gi("iso"), PAD_ISO),
            max(h_min(gi("superior"), PAD_SUP), h_min(gi("lateral"), PAD_ELEV)))
    cel = AR.celulas(fo, len(linhas_quantidades(qs)), arranjo, mins)
    if cel is None:
        return False
    obra, tab, grupos_cel = cel
    fo.vistas, fo.extras = [], {"obra": obra, "tabela": tab, "quantidades": qs, "rotulos": rot, "arranjo": arranjo}
    tits = {"g:iso": I.t(P.NOMES["iso"]), "g:superior": I.t(P.NOMES["superior"]),
            "g:lateral": I.t(P.NOMES["lateral"])}
    geo = {"g:iso": gi("iso"), "g:superior": gi("superior"), "g:lateral": gi("lateral")}
    if pt[0] is not None:
        tits["g:portico"] = f"{I.t('PÓRTICO')} — {I.t('EIXO')} {pt[0][2]}"
        geo["g:portico"] = pt[1]
    lugar = {}
    for ret, ids, vert in grupos_cel:
        ids = [i for i in ids if i in geo]
        if not ids:
            continue
        its = [(geo[i], PADS[i]) for i in ids]
        if len(ids) == 2 and not vert:              # o de sempre (coluna/faixas: superior + lateral)
            rs = _lado_a_lado(ret, *its, esc_folha)
        else:
            rs = [ret] if len(ids) == 1 else _fila(ret, its, esc_folha, vert)
        lugar.update(zip(ids, rs))
    for vid in IDS:
        if vid in lugar:
            tipo = pt[0][0] if vid == "g:portico" else TIPO_ID[vid]
            fo.vistas.append(_encaixar(Vista, tipo, vid, tits[vid], geo[vid], lugar[vid], PADS[vid], esc_folha))
    return True


def _melhor(fo, m, geos, lista, esc_folha):
    """Compõe a folha no 1º arranjo sem cruzamento e sem vista menor que 1:ESC_MAX_AUTO; senão no melhor.
    → a nota do arranjo escolhido (arranjo_geral.nota)."""
    from nucleo.detalhe import arranjo_geral as AR
    melhor = None
    for a in AR.ARRANJOS:
        if not compor(fo, m, geos, lista, esc_folha, a):
            continue
        nt = AR.nota(fo)
        if not nt[0] and nt[1] <= ESC_MAX_AUTO:
            return nt
        if melhor is None or nt < melhor[0]:
            melhor = (nt, a)
    compor(fo, m, geos, lista, esc_folha, melhor[1])
    return melhor[0]


def compor_formato(fo, m, geos, lista, esc_folha=None, auto: bool = False):
    """Prancha geral no melhor arranjo (_melhor); auto (folha sem formato escolhido, sem escala e sem modelo de
    folha): A3 → A2 → A1, o primeiro em que nada se cruza e nenhuma vista fica menor que 1:ESC_MAX_AUTO (senão o
    A1). Formato fixo: muda o arranjo, nunca sobrepõe se algum arranjo couber. → a folha composta (outra Folha no
    formato novo)."""
    from dataclasses import replace
    nt = _melhor(fo, m, geos, lista, esc_folha)
    if not auto or esc_folha:
        return fo
    for fmt in FORMATOS_AUTO:
        if not nt[0] and nt[1] <= ESC_MAX_AUTO:
            break
        fo = replace(fo, formato=fmt, vistas=[], extras={})
        nt = _melhor(fo, m, geos, lista, esc_folha)
    return fo


def anotar(m, v, lista, est, rot) -> list[dict]:
    """Cotas automáticas de uma vista da prancha geral (ids com o id da vista: não colidem com os da folha 2)."""
    if v.nome == "iso" or not len(v.geo.barras):
        return []
    cs = [dict(c, id=v.id + c["id"][len(v.nome):]) for c in C.cotas_vista(m, v.geo)
          if c["tipo"] != "el" and not c.get("fora")]          # fora a fora: só na folha das vistas
    if v.nome == "superior":
        return cs + EX.grade(v.nome, v.id, rot, 6.0, 26.0)
    cs += EX.niveis(m, v.id, v.geo.barras)
    gs = EX.grade(v.nome, v.id, rot, 6.0, 26.0)
    eh = [p for g in gs if g["tipo"] == "gx" for p in g["pos"]]
    hs = EX.parciais(m, v.geo, v.id, 6.0, eixos_h=eh) if v.id.endswith("g:portico") else []
    cs += hs + EX.grade(v.nome, v.id, rot, 16.0 if hs else 6.0, 26.0)
    for c in hs:                       # vão curto para "n × p = L": só "n × p" (o texto encolhe, nunca some)
        if abs(c["b"] - c["a"]) / v.escala < 0.62 * 2.5 * len(c["texto"]) + 1.0 and " = " in c["texto"]:
            c["texto"] = c["texto"].split(" = ")[0]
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
        pr += [("t", (x0 + x1) / 2, y, T.H_TXT, T.celula(s), "cm", 0.0) for x0, x1, s in zip(xs[1:-1], xs[2:],
                                                                                              row[1:])]
    return pr
