"""Emendar barras: junta de volta as duas barras partidas num nó — o inverso de nucleo.edicao.nos_barras.partir_barra
(f1 vai do nó I até o nó, f2 do nó até o fim). Usado pelo Guarda-corpo (22/dez): a viga partida nos pés dos postes
volta a ser uma barra só quando os postes saem (passar para "só como peso", apagar, refazer com outros postes).

Só emenda se: exatamente essas duas barras chegam no nó, na mesma reta, com as mesmas propriedades (seção, inserção,
giro, modificadores…), nos mesmos grupos e nas mesmas features, sem rótula no nó; e o nó não tem mais nada (link,
área, apoio, carga nodal, recalque). As cargas das duas passam para a barra emendada: pontuais e distribuídas são
levadas para a distância nova; a distribuída que chega no nó por um lado tem de continuar do outro com o mesmo valor
(vira um trecho só) — carga diferente nos dois pedaços: não emenda (o motivo volta em texto)."""
from __future__ import annotations

import numpy as np

from nucleo.sap.modelo_sap import CargaBarra

TOL = 1.0                                     # mm: colinearidade
_PROPRIAS = {"i", "j", "rel_i", "rel_j", "t", "off"}


def _inclinacao(t) -> float:
    return (t[5] - t[4]) / (t[3] - t[2]) if t[3] > t[2] else 0.0


def _igual(x: float, y: float) -> bool:
    return abs(float(x) - float(y)) <= 1e-6 * max(1.0, abs(float(x)), abs(float(y)))


def _dir(d) -> tuple:
    return tuple(np.round(np.asarray(d, float), 9))


def motivo(m, n: int) -> str | None:
    """Por que as barras do nó n NÃO podem ser emendadas (None = podem)."""
    fs = [f for f, b in m.barras.items() if n in (b["i"], b["j"])]
    if len(fs) != 2:
        return f"{len(fs)} barra(s) no nó {n}"
    f1 = next((f for f in fs if m.barras[f]["j"] == n), None)
    f2 = next((f for f in fs if m.barras[f]["i"] == n), None)
    if f1 is None or f2 is None or f1 == f2:
        return f"barras do nó {n} em sentidos opostos"
    if n in m.restricoes or any(n in (lk["i"], lk["j"]) for lk in m.links.values()) or \
            any(n in a["nos"] for a in m.areas.values()):
        return f"nó {n} tem apoio, link ou área"
    b1, b2 = m.barras[f1], m.barras[f2]
    if b1.get("rel_j") or b2.get("rel_i"):
        return f"rótula no nó {n}"
    o1, o2 = b1.get("off") or (0.0, 0.0, 0.0), b2.get("off") or (0.0, 0.0, 0.0)
    if o1[1] > 0 or o2[0] > 0 or (o1[0] > 0 and o2[1] > 0 and o1[2] != o2[2]):
        return f"end offset no nó {n}"                   # erros-37: o offset de I fica na 1ª, o de J vem da 2ª
    if any(b1.get(k) != b2.get(k) for k in (set(b1) | set(b2)) - _PROPRIAS):
        return f"barras {f1} e {f2} com propriedades diferentes"
    if any((f1 in g) != (f2 in g) for g in m.grupos.values()):
        return f"barras {f1} e {f2} em grupos diferentes"
    from nucleo.esboco import esboco_do_modelo
    if any((f1 in t.get("barras", [])) != (f2 in t.get("barras", [])) for t in esboco_do_modelo(m).get("trelicas", [])):
        return f"barras {f1} e {f2} em features diferentes"
    pa, pn, pb = (np.asarray(m.juntas[x], float) for x in (b1["i"], n, b2["j"]))
    u = (pb - pa) / np.linalg.norm(pb - pa)
    if np.linalg.norm(np.cross(pn - pa, u)) > TOL or float((pn - pa) @ u) <= 0:
        return f"barras {f1} e {f2} não estão na mesma reta"
    L1 = float(np.linalg.norm(pn - pa))
    for p in m.padroes.values():
        if any(j == n for j, _ in p.nos) or any(j == n for j, _ in p.recalques):
            return f"carga ou recalque no nó {n} (padrão {p.nome})"
        if sorted(e for k, e in p.deformacoes if k == f1) != sorted(e for k, e in p.deformacoes if k == f2):
            return f"deformação imposta diferente nas barras {f1} e {f2} (padrão {p.nome})"
        if any(sorted(c[1:] for c in lst if c[0] == f1) != sorted(c[1:] for c in lst if c[0] == f2)
               for lst in (p.curvaturas, p.distorcoes)) or any(c[0] in (f1, f2) for c in p.curvaturas_var):
            return f"deformação imposta diferente nas barras {f1} e {f2} (padrão {p.nome})"
        if _pares_no_no(p, f1, f2, L1) is None:
            return f"carga distribuída diferente nos dois lados do nó {n} (padrão {p.nome})"
    return None


def _trechos(p, f: int) -> list:
    return [(_dir(c.direcao), c.direcao, a, b, qa, qb) for c in p.barras if c.barra == f for a, b, qa, qb in c.trechos]


def _pares_no_no(p, f1: int, f2: int, L1: float) -> list | None:
    """Pares (i, k) — trecho i de f1 que chega no nó, trecho k de f2 que sai dele — com a mesma direção e o mesmo
    valor no nó; None se sobra algum dos dois lados (a carga muda no nó)."""
    t1s, t2s = _trechos(p, f1), _trechos(p, f2)
    tol = 1e-6 * max(1.0, L1)
    livres = [k for k, t in enumerate(t2s) if abs(t[2]) <= tol]
    pares = []
    for i, t1 in enumerate(t1s):
        if abs(t1[3] - L1) > tol:
            continue
        k = next((k for k in livres if t2s[k][0] == t1[0] and _igual(t1[5], t2s[k][4])), None)
        if k is None:
            return None
        livres.remove(k)
        pares.append((i, k))
    return None if livres else pares


def emendar(m, n: int) -> str | None:
    """Emenda as duas barras do nó n numa só (a 1ª fica, o nó e a 2ª saem). Devolve None se emendou, senão o motivo."""
    por_que = motivo(m, n)
    if por_que:
        return por_que
    from nucleo.modelador import remover_barra, remover_no
    f1 = next(f for f, b in m.barras.items() if b["j"] == n)
    f2 = next(f for f, b in m.barras.items() if b["i"] == n)
    b1, b2 = m.barras[f1], m.barras[f2]
    L1 = float(np.linalg.norm(np.asarray(m.juntas[n], float) - np.asarray(m.juntas[b1["i"]], float)))
    for p in m.padroes.values():
        pares = _pares_no_no(p, f1, f2, L1)
        t1s, t2s = _trechos(p, f1), _trechos(p, f2)
        retos = [(i, k) for i, k in pares if _igual(_inclinacao(t1s[i]), _inclinacao(t2s[k]))]   # 1 trecho só
        usados1, usados2 = {i for i, _ in retos}, {k for _, k in retos}
        novas = [(t1s[i][1], t1s[i][2], L1 + t2s[k][3], t1s[i][4], t2s[k][5]) for i, k in retos]
        novas += [t[1:] for i, t in enumerate(t1s) if i not in usados1]
        novas += [(t[1], L1 + t[2], L1 + t[3], t[4], t[5]) for k, t in enumerate(t2s) if k not in usados2]
        if novas or any(c.barra in (f1, f2) for c in p.barras):
            p.barras = [c for c in p.barras if c.barra not in (f1, f2)]
            p.barras += [CargaBarra(f1, d, [(a, b, qa, qb)]) for d, a, b, qa, qb in novas]
        for c in p.pontos + getattr(p, "momentos", []):
            if c.barra == f2:
                c.barra, c.dist = f1, c.dist + L1
        p.deformacoes = [(k, e) for k, e in p.deformacoes if k != f2]
        p.curvaturas = [c for c in p.curvaturas if c[0] != f2]
        p.distorcoes = [c for c in p.distorcoes if c[0] != f2]
        p.curvaturas_var = [c for c in p.curvaturas_var if c[0] != f2]
    from nucleo.esboco import esboco_do_modelo
    for t in esboco_do_modelo(m).get("trelicas", []):
        if f2 in t.get("barras", []):
            t["barras"].remove(f2)
    b1["j"], b1["rel_j"] = b2["j"], b2["rel_j"]
    o1, o2 = b1.pop("off", None), b2.get("off")
    if o1 or o2:
        b1["off"] = ((o1 or (0.0,))[0], (o2 or (0.0, 0.0))[1], (o1 if o1 and o1[0] > 0 else o2)[2])
    remover_barra(m, f2)
    remover_no(m, n, solto=True)
    return None
