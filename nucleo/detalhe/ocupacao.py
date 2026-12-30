"""Ocupação da folha do detalhamento: retângulos de cada elemento (desenho da vista com as cotas, título da vista,
tabelas, notas, balões, chamadas, carimbo) para colocar o que vem depois num lugar livre e conferir que nada se
sobrepõe (nem cruza a moldura) — a mesma conta serve à colocação automática e aos testes.

Elemento: (tipo, id, Ret, dono) — dono = id da vista a que pertence (o balão e o título não contam como sobreposição
com o desenho da própria vista; chamadas apontam para dentro dos desenhos e só não podem cobrir os demais)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from nucleo.detalhe import formatos as F

LARG = 0.6                  # largura média do caractere / altura do texto
FOLGA = 1.0                 # mm: folga na conferência
_PERMITIDOS = {frozenset(p) for p in (("chamada", "vista"), ("cota", "vista"))}


@dataclass
class El:
    tipo: str               # vista, titulo, tabela, nota, balao, chamada, carimbo, campo
    id: str
    ret: F.Ret
    dono: str | None = None
    segs: list = field(default_factory=list)       # balão: linha de chamada ((x1, y1), (x2, y2))


def caixa_texto(x, y, h, s, al="eb", ang=0.0) -> F.Ret:
    from nucleo.detalhe.largura import largura
    w = max(largura(s, h), LARG * h)                   # largura real (métricas da fonte)
    hz, vt = (al + "eb")[0], (al + "eb")[1]
    x0 = x - (w if hz == "d" else w / 2 if hz == "c" else 0.0)
    y0 = y - (h / 2 if vt == "m" else h if vt == "t" else 0.15 * h)
    if abs(ang % 180 - 90) < 1:                        # texto de pé (cota vertical)
        ya = y - (w if hz == "d" else w / 2 if hz == "c" else 0.0)
        return F.Ret(x - h / 2 if vt == "m" else x - h, ya, h, w)
    return F.Ret(x0, y0, w, h)


def _pontos(p) -> list:
    k = p[0]
    if k == "l":
        return [(p[1], p[2]), (p[3], p[4])]
    if k in ("ls", "lc", "le"):
        a = np.asarray(p[1], float).reshape(-1, 2)
        if not len(a):
            return []
        return [tuple(a.min(axis=0)), tuple(a.max(axis=0))]
    if k == "t":
        r = caixa_texto(p[1], p[2], p[3], p[4], p[5], p[6] if len(p) > 6 else 0.0)
        return [(r.x, r.y), (r.x2, r.y2)]
    if k == "c":
        return [(p[1] - p[3], p[2] - p[3]), (p[1] + p[3], p[2] + p[3])]
    if k == "p":
        return [tuple(q) for q in p[1]]
    if k == "img":
        return [(p[1], p[2]), (p[1] + p[3], p[2] + p[4])]
    return []


def caixa(prims, dx=0.0, dy=0.0) -> F.Ret | None:
    pts = [q for p in prims for q in _pontos(p)]
    if not pts:
        return None
    a = np.asarray(pts, float)
    x0, y0 = a.min(axis=0)
    x1, y1 = a.max(axis=0)
    return F.Ret(float(x0 + dx), float(y0 + dy), float(x1 - x0), float(y1 - y0))


def unir(a: F.Ret | None, b: F.Ret | None) -> F.Ret | None:
    if a is None or b is None:
        return a or b
    x0, y0 = min(a.x, b.x), min(a.y, b.y)
    return F.Ret(x0, y0, max(a.x2, b.x2) - x0, max(a.y2, b.y2) - y0)


def elementos(des, k: int) -> list[El]:
    """Elementos da folha k com os retângulos absolutos no papel."""
    from nucleo.detalhe import primitivas as PR
    fo = des.folhas[k]
    out = [El("carimbo", "carimbo", F.carimbo(fo.formato, fo.modelo))]
    gs = list(PR.absolutas(PR.grupos(des, k)))
    vistas = {}
    for g, (dx, dy) in gs:
        if g.tipo == "vista":
            ntit = len(PR.titulo_vista(_vista(fo, g.dados.get("id"))))
            des_p, tit_p = g.prims[:-ntit], g.prims[-ntit:]
            vid = g.dados.get("id")
            vistas[g.id] = El("vista", g.id, caixa(des_p, dx, dy), vid)
            out.append(El("titulo", "titulo:" + str(vid), caixa(tit_p, dx, dy), vid))
        elif g.tipo == "cota" and g.pai in vistas:
            vistas[g.pai].ret = unir(vistas[g.pai].ret, caixa(g.prims, dx, dy))
        elif g.tipo == "balao":
            b = g.dados
            x, y = b["pos"][0] + dx, b["pos"][1] + dy
            r = 3.5
            out.append(El("balao", g.id, F.Ret(x - r, y - r, 2 * r, 2 * r), vistas[g.pai].dono if g.pai in vistas
                          else None, [((b["ponta"][0] + dx, b["ponta"][1] + dy), (x, y))]))
        elif g.tipo == "chamada":
            out.append(_chamada(g, dx, dy))
        elif g.tipo == "tabela":                      # a tabela pelas linhas (o texto do rodapé é estimado)
            out.append(El("tabela", g.id, caixa([p for p in g.prims if p[0] != "t"], dx, dy)))
        elif g.tipo == "nota" or g.id in ("titulo_lista", "campo:obra"):
            out.append(El("nota" if g.tipo == "nota" else "campo", g.id, caixa(g.prims, dx, dy)))
    out += [e for e in vistas.values() if e.ret is not None]
    return [e for e in out if e.ret is not None]


def _vista(fo, vid):
    return next(v for v in fo.vistas if v.id == vid)


def _chamada(g, dx, dy) -> El:
    d = g.dados
    if d.get("tipo") == "detalhe":                    # só o símbolo e a linha: o círculo fica no desenho da mãe
        x, y = (float(v) for v in d.get("pos") or (0.0, 0.0))
        from nucleo.detalhe.chamadas import R_SIMBOLO as R
        return El("chamada", g.id, F.Ret(x - R + dx, y - R + dy, 2 * R, 2 * R), d.get("vista"))
    return El("chamada", g.id, caixa(g.prims, dx, dy), d.get("vista"))


def _pode(a: El, b: El) -> bool:
    if a.dono is not None and a.dono == b.dono and "vista" in (a.tipo, b.tipo):
        return True
    return frozenset((a.tipo, b.tipo)) in _PERMITIDOS


def sobreposicoes(des, k: int, folga: float = -FOLGA) -> list[tuple[str, str]]:
    """Pares de elementos da folha k que se cobrem (folga < 0 tolera toques) e os que saem da moldura."""
    fo = des.folhas[k]
    r = F.moldura(fo.formato, fo.modelo)
    es = elementos(des, k)
    out = [(e.id, "moldura") for e in es if e.tipo != "carimbo" and not r.contem(e.ret, tol=0.5)]
    out += _titulo_sobre_cota(des, k, es)
    for i, a in enumerate(es):
        for b in es[i + 1:]:
            if not _pode(a, b) and a.ret.cruza(b.ret, folga):
                out.append((a.id, b.id))
    return out


def _titulo_sobre_cota(des, k: int, es: list) -> list[tuple[str, str]]:
    """Título da vista por cima do texto ou da linha de uma cota dela (o título e o desenho da mesma vista podem se
    tocar, mas não o título e as cotas)."""
    from nucleo.detalhe import primitivas as PR
    tit = {e.dono: e for e in es if e.tipo == "titulo"}
    out = []
    for g, (dx, dy) in PR.absolutas(PR.grupos(des, k)):
        if g.tipo != "cota" or not g.pai:
            continue
        t = tit.get(g.pai[len("vista:"):])
        r = caixa([p for p in g.prims if p[0] in ("t", "l")], dx, dy)
        if t is not None and r is not None and t.ret.cruza(r, -FOLGA):
            out.append((t.id, g.id))
    return out


def _cruzam(p, q, a, b) -> bool:
    def lado(o, s, t):
        return (s[0] - o[0]) * (t[1] - o[1]) - (s[1] - o[1]) * (t[0] - o[0])
    d1, d2, d3, d4 = lado(a, b, p), lado(a, b, q), lado(p, q, a), lado(p, q, b)
    return d1 * d2 < -1e-9 and d3 * d4 < -1e-9


def _passa(seg, c, r) -> bool:
    """O segmento passa a menos de r do centro c."""
    (x1, y1), (x2, y2) = seg
    dx, dy = x2 - x1, y2 - y1
    t = max(0.0, min(1.0, ((c[0] - x1) * dx + (c[1] - y1) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(x1 + t * dx - c[0], y1 + t * dy - c[1]) < r


def cruzamentos_baloes(des, k: int) -> list[tuple[str, str]]:
    """Pares de balões cujas linhas de chamada se cruzam, ou cuja linha passa por cima de outro balão."""
    bs = [e for e in elementos(des, k) if e.tipo == "balao"]
    out = []
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            if _cruzam(*a.segs[0], *b.segs[0]):
                out.append((a.id, b.id))
        ca = (a.ret.x + a.ret.w / 2, a.ret.y + a.ret.h / 2)
        out += [(b.id, a.id) for b in bs if b is not a and _passa(b.segs[0], ca, a.ret.w / 2 - 0.3)]
    return out


def baloes_livres(fo, v, bs: list) -> list:
    """Os balões bs (pos relativa ao centro da vista v) que cabem na moldura da folha sem cair em cima do carimbo,
    das tabelas, das notas e das OUTRAS vistas — o Autobalão do usuário numa folha cheia (folha única) não põe
    balão fora da folha nem sobre outra vista."""
    import dataclasses
    from nucleo.detalhe import ampliado as AM, baloes as B
    mol = F.moldura(fo.formato, fo.modelo)
    oc = AM._ocupados(dataclasses.replace(fo, vistas=[x for x in fo.vistas if x is not v]))
    r = B.D_BALAO / 2 + 1.0
    out = []
    for b in bs:
        x, y = v.centro[0] + float(b["pos"][0]), v.centro[1] + float(b["pos"][1])
        q = F.Ret(x - r, y - r, 2 * r, 2 * r)
        if mol.contem(q) and not any(q.cruza(o) for o in oc):
            out.append(b)
    return out


def chamadas(des, k: int) -> list[tuple[str, tuple, tuple]]:
    """Todas as linhas de chamada da folha k, no papel: balões, notas e soldas com chamada e as dos detalhes
    (soldas, rótulos) → [(id, ponta, fim)]."""
    from nucleo.detalhe import primitivas as PR
    out = []
    for g, (dx, dy) in PR.absolutas(PR.grupos(des, k)):
        d = g.dados or {}
        if g.tipo == "balao" or (g.tipo == "chamada" and d.get("tipo") in ("nota", "solda")) or \
                (g.tipo == "cota" and d.get("tipo") in ("dsolda", "drot", "dinc")):
            if not d.get("ponta") or not d.get("pos"):
                continue
            fim = (float(d["pos"][0]) + dx, float(d["pos"][1]) + dy)
            for p in [d["ponta"]] + list(d.get("pontas2") or ()):
                out.append((g.id, (float(p[0]) + dx, float(p[1]) + dy), fim))
    return out


def cruzamentos_chamadas(des, k: int) -> list[tuple[str, str]]:
    """Pares de linhas de chamada (de qualquer tipo) que se cruzam na folha k."""
    cs = chamadas(des, k)
    out = []
    for i, (a, p, q) in enumerate(cs):
        for b, r, s in cs[i + 1:]:
            if a != b and _cruzam(p, q, r, s):
                out.append((a, b))
    return out
