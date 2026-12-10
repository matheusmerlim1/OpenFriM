"""Entidades do esboço: linhas, retângulos, pontos, círculos e arcos (criação)."""
from __future__ import annotations
import math
import numpy as np
from nucleo.esboco import Plano, esboco_do_modelo, nova_linha
from nucleo.esboco_rel import novo_id


TOL = 0.5


def _base(plano: Plano):
    return [plano.origem.copy(), plano.u.copy(), plano.v.copy()]


def _rel(e, tipo, refs, plano: Plano | None = None):
    """Relação criada pela ferramenta (a geometria já a cumpre: não precisa resolver)."""
    e["relacoes"].append({"tipo": tipo, "refs": list(refs), "base": None if plano is None else _base(plano)})


def novo_arco(e, c, a, b, n, plano: str = "", circulo: bool = False, construcao: bool = False) -> dict:
    o = {"id": novo_id(e), "c": np.asarray(c, float).copy(), "a": np.asarray(a, float).copy(),
         "b": np.asarray(b, float).copy(), "n": np.asarray(n, float) / np.linalg.norm(n), "plano": plano,
         "circulo": circulo, "construcao": construcao, "perfil": ""}
    e["arcos"].append(o)
    return o


def novo_ponto(e, p, plano: str = "") -> dict:
    o = {"id": novo_id(e), "p": np.asarray(p, float).copy(), "plano": plano}
    e["pontos"].append(o)
    return o


def _linha(m, plano, a2, b2, construcao=False, centro=False) -> dict | None:
    a, b = plano.para_3d(a2), plano.para_3d(b2)
    if np.linalg.norm(b - a) <= TOL:
        return None
    return nova_linha(esboco_do_modelo(m), a, b, plano.nome, construcao=construcao or centro, centro=centro)


def linha(m, plano: Plano, uv1, uv2, construcao=False, centro=False) -> dict | None:
    return _linha(m, plano, np.asarray(uv1, float), np.asarray(uv2, float), construcao, centro)


def linha_ponto_medio(m, plano: Plano, uv_meio, uv_fim, construcao=False) -> list:
    """1º clique = ponto médio, 2º = uma ponta; a linha sai simétrica e ganha um ponto com relação 'ponto médio'."""
    c, f = np.asarray(uv_meio, float), np.asarray(uv_fim, float)
    ln = _linha(m, plano, 2 * c - f, f, construcao)
    if ln is None:
        return []
    e = esboco_do_modelo(m)
    p = novo_ponto(e, plano.para_3d(c), plano.nome)
    _rel(e, "ponto_medio", [f"P{p['id']}", f"L{ln['id']}"])
    return [ln, p]


def cantos_retangulo_3p(uv1, uv2, uv3):
    """Retângulo inclinado: 1–2 é um lado; a largura é a distância de 3 à reta 1–2 (para o lado de 3)."""
    p1, p2, p3 = (np.asarray(x, float) for x in (uv1, uv2, uv3))
    d = p2 - p1
    if np.linalg.norm(d) < 1e-9:
        raise ValueError("os dois primeiros pontos coincidem")
    d /= np.linalg.norm(d)
    n = np.array([-d[1], d[0]])
    w = (p3 - p1) @ n
    if abs(w) < 1e-9:
        raise ValueError("retângulo sem largura")
    return [p1, p2, p2 + n * w, p1 + n * w]


def cantos_retangulo_centro(uvc, uv_canto):
    c, k = np.asarray(uvc, float), np.asarray(uv_canto, float)
    d = k - c
    if abs(d[0]) < 1e-9 or abs(d[1]) < 1e-9:
        raise ValueError("retângulo sem área")
    return [c - d, np.array([c[0] + d[0], c[1] - d[1]]), c + d, np.array([c[0] - d[0], c[1] + d[1]])]


def _quadrilatero(m, plano, cantos, construcao=False) -> list:
    out = []
    for k in range(4):
        ln = _linha(m, plano, cantos[k], cantos[(k + 1) % 4], construcao)
        if ln is None:
            raise ValueError("retângulo sem área")
        out.append(ln)
    return out


def retangulo_canto(m, plano: Plano, uv1, uv2, construcao=False) -> list:
    (u1, v1), (u2, v2) = uv1, uv2
    if abs(u2 - u1) < 1e-9 or abs(v2 - v1) < 1e-9:
        raise ValueError("retângulo sem área")
    ls = _quadrilatero(m, plano, [np.array(c, float) for c in ((u1, v1), (u2, v1), (u2, v2), (u1, v2))], construcao)
    e = esboco_do_modelo(m)
    for k, t in enumerate(("horizontal", "vertical", "horizontal", "vertical")):
        _rel(e, t, [f"L{ls[k]['id']}"], plano)
    return ls


def retangulo_centro(m, plano: Plano, uvc, uv_canto, construcao=False) -> list:
    cs = cantos_retangulo_centro(uvc, uv_canto)
    ls = _quadrilatero(m, plano, cs, construcao)
    e = esboco_do_modelo(m)
    for k, t in enumerate(("horizontal", "vertical", "horizontal", "vertical")):
        _rel(e, t, [f"L{ls[k]['id']}"], plano)
    d1 = _linha(m, plano, cs[0], cs[2], construcao=True)          # diagonais de construção, como o SOLIDWORKS
    d2 = _linha(m, plano, cs[1], cs[3], construcao=True)
    p = novo_ponto(e, plano.para_3d(np.asarray(uvc, float)), plano.nome)
    _rel(e, "ponto_medio", [f"P{p['id']}", f"L{d1['id']}"])
    _rel(e, "ponto_medio", [f"P{p['id']}", f"L{d2['id']}"])
    return ls + [d1, d2, p]


def retangulo_3pontos(m, plano: Plano, uv1, uv2, uv3, construcao=False) -> list:
    ls = _quadrilatero(m, plano, cantos_retangulo_3p(uv1, uv2, uv3), construcao)
    e = esboco_do_modelo(m)
    _rel(e, "perpendicular", [f"L{ls[0]['id']}", f"L{ls[1]['id']}"], plano)
    _rel(e, "paralela", [f"L{ls[0]['id']}", f"L{ls[2]['id']}"], plano)
    _rel(e, "paralela", [f"L{ls[1]['id']}", f"L{ls[3]['id']}"], plano)
    return ls


def ponto(m, plano: Plano, uv) -> dict:
    return novo_ponto(esboco_do_modelo(m), plano.para_3d(np.asarray(uv, float)), plano.nome)


def circulo(m, plano: Plano, uvc, uv_borda, construcao=False) -> dict:
    c, b = np.asarray(uvc, float), np.asarray(uv_borda, float)
    r = float(np.linalg.norm(b - c))
    if r <= TOL:
        raise ValueError("raio nulo")
    a = plano.para_3d(c + np.array([r, 0.0]))
    return novo_arco(esboco_do_modelo(m), plano.para_3d(c), a, a, plano.normal, plano.nome, True, construcao)


def arco_centro(m, plano: Plano, uvc, uva, uvb, construcao=False) -> dict:
    """Centro, início (dá o raio) e fim (dá o ângulo); sentido anti-horário no plano, como o SOLIDWORKS."""
    c, a, b = (np.asarray(x, float) for x in (uvc, uva, uvb))
    r = float(np.linalg.norm(a - c))
    if r <= TOL or np.linalg.norm(b - c) < 1e-9:
        raise ValueError("raio nulo")
    b = c + (b - c) / np.linalg.norm(b - c) * r
    if np.linalg.norm(b - a) <= TOL:
        raise ValueError("arco sem abertura")
    return novo_arco(esboco_do_modelo(m), plano.para_3d(c), plano.para_3d(a), plano.para_3d(b), plano.normal,
                     plano.nome, False, construcao)


def circuncentro(a, b, c):
    a, b, c = (np.asarray(x, float) for x in (a, b, c))
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-9:
        raise ValueError("os 3 pontos estão alinhados")
    ux = ((a @ a) * (b[1] - c[1]) + (b @ b) * (c[1] - a[1]) + (c @ c) * (a[1] - b[1])) / d
    uy = ((a @ a) * (c[0] - b[0]) + (b @ b) * (a[0] - c[0]) + (c @ c) * (b[0] - a[0])) / d
    return np.array([ux, uy])


def _ang(c, p):
    return math.atan2(p[1] - c[1], p[0] - c[0])


def arco_3pontos(m, plano: Plano, uva, uvb, uvm, construcao=False) -> dict:
    """Início, fim e um ponto do arco (o 3º define a curvatura)."""
    a, b, p = (np.asarray(x, float) for x in (uva, uvb, uvm))
    c = circuncentro(a, b, p)
    ta, tb, tp = _ang(c, a), _ang(c, b), _ang(c, p)
    varre = (tb - ta) % (2 * math.pi)
    if (tp - ta) % (2 * math.pi) > varre:                  # o ponto do meio está no outro lado: inverte o sentido
        a, b = b, a
    return novo_arco(esboco_do_modelo(m), plano.para_3d(c), plano.para_3d(a), plano.para_3d(b), plano.normal,
                     plano.nome, False, construcao)


def arco_tangente(m, plano: Plano, uva, direcao, uvb, linha_ref: str | None = None, construcao=False) -> dict:
    """Arco que sai tangente à direção dada no ponto a (ponta da linha anterior) e termina em b."""
    a, b = np.asarray(uva, float), np.asarray(uvb, float)
    t = np.asarray(direcao, float) / np.linalg.norm(direcao)
    n = np.array([-t[1], t[0]])
    w = b - a
    den = 2 * (w @ n)
    if abs(den) < 1e-9:
        raise ValueError("o fim está na reta da tangente (seria uma linha)")
    s = (w @ w) / den
    c = a + n * s
    e = esboco_do_modelo(m)
    if s > 0:                                              # centro à esquerda: anti-horário de a para b
        o = novo_arco(e, plano.para_3d(c), plano.para_3d(a), plano.para_3d(b), plano.normal, plano.nome, False, construcao)
    else:
        o = novo_arco(e, plano.para_3d(c), plano.para_3d(b), plano.para_3d(a), plano.normal, plano.nome, False, construcao)
    if linha_ref:
        _rel(e, "tangente", [linha_ref, f"A{o['id']}"], plano)
    return o
