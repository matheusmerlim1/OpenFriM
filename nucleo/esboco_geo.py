"""Ferramentas de esboço do SOLIDWORKS sobre o esboço do modelo (m.esboco):

Desenhar: linha de centro / de construção, linha a partir do ponto médio, retângulo de canto / pelo centro / por 3
pontos, ponto, círculo, arco pelo centro, arco por 3 pontos, arco tangente.
Editar: aparar (aparo inteligente: clica no trecho que sai), estender (até a próxima entidade), deslocar entidades
(offset, com cantos unidos), espelhar (com relação simétrica), padrão linear e circular, converter entidades
(barras do modelo / linhas de outro plano projetadas no plano), alternar construção.

As relações que o SOLIDWORKS cria sozinho também são criadas (retângulo: horizontais/verticais; 3 pontos:
perpendicular/paralelas; ponto médio; tangente; simétrica no espelho).
Coordenadas 2D (u, v) no plano do esboço; tudo é gravado em 3D.
"""
from __future__ import annotations

import math

import numpy as np

from .esboco import Plano, esboco_do_modelo, intersecao_2d, nova_linha
from .esboco_rel import novo_id

TOL = 0.5


# ---------------------------------------------------------------- entidades novas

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


# ---------------------------------------------------------------- geometria de arcos

def eixos_arco(o):
    n = np.asarray(o["n"], float)
    u = np.asarray(o["a"], float) - np.asarray(o["c"], float)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def varredura(o) -> float:
    """Ângulo do arco (rad), de a até b no sentido anti-horário em torno de n; círculo = 2π."""
    if o.get("circulo"):
        return 2 * math.pi
    u, v = eixos_arco(o)
    d = np.asarray(o["b"], float) - np.asarray(o["c"], float)
    return math.atan2(d @ v, d @ u) % (2 * math.pi) or 2 * math.pi


def pontos_arco(o, passo_graus: float = 5.0) -> np.ndarray:
    u, v = eixos_arco(o)
    r = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
    th = varredura(o)
    n = max(2, int(math.ceil(math.degrees(th) / passo_graus)) + 1)
    t = np.linspace(0, th, n)
    return np.asarray(o["c"], float) + r * (np.outer(np.cos(t), u) + np.outer(np.sin(t), v))


def ponto_no_arco(o, ang: float) -> np.ndarray:
    u, v = eixos_arco(o)
    r = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
    return np.asarray(o["c"], float) + r * (math.cos(ang) * u + math.sin(ang) * v)


def angulo_no_arco(o, p) -> float:
    u, v = eixos_arco(o)
    d = np.asarray(p, float) - np.asarray(o["c"], float)
    return math.atan2(d @ v, d @ u) % (2 * math.pi)


# ---------------------------------------------------------------- interseções no plano

def _no_plano(plano: Plano, *P) -> bool:
    return all(abs(plano.distancia(q)) < 1.0 for q in P)


def _entidades_plano(m, plano: Plano, excluir: str | None = None):
    e = esboco_do_modelo(m)
    out = []
    for o in e["linhas"]:
        if f"L{o['id']}" != excluir and _no_plano(plano, o["a"], o["b"]):
            out.append(("L", o))
    for o in e["arcos"]:
        if f"A{o['id']}" != excluir and _no_plano(plano, o["c"], o["a"]):
            out.append(("A", o))
    return out


def _inter_reta_circ(a2, b2, c2, r):
    """Parâmetros t (reta a + t(b − a), sem limitar) onde a reta corta o círculo."""
    d = b2 - a2
    f = a2 - c2
    A, B, C = d @ d, 2 * (f @ d), f @ f - r * r
    disc = B * B - 4 * A * C
    if disc < 0 or A < 1e-12:
        return []
    s = math.sqrt(disc)
    return [(-B - s) / (2 * A), (-B + s) / (2 * A)]


def _inter_circ_circ(c1, r1, c2, r2):
    d = float(np.linalg.norm(c2 - c1))
    if d < 1e-9 or d > r1 + r2 + 1e-9 or d < abs(r1 - r2) - 1e-9:
        return []
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))
    p = c1 + a * (c2 - c1) / d
    q = np.array([-(c2 - c1)[1], (c2 - c1)[0]]) / d
    return [p + h * q, p - h * q]


def _no_arco2(plano, o, p2) -> bool:
    if o.get("circulo"):
        return True
    return angulo_no_arco(o, plano.para_3d(p2)) <= varredura(o) + 1e-9


def cortes_linha(m, plano: Plano, ln: dict, prolongar: bool = False) -> list[float]:
    """Parâmetros t (0–1 dentro da linha) onde as outras entidades do plano cortam a linha."""
    a2, b2 = plano.para_2d(ln["a"]), plano.para_2d(ln["b"])
    ts = []
    for k, o in _entidades_plano(m, plano, f"L{ln['id']}"):
        if k == "L":
            c2, d2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
            d1, dd = b2 - a2, d2 - c2
            den = d1[0] * dd[1] - d1[1] * dd[0]
            if abs(den) < 1e-12:
                continue
            w = c2 - a2
            t = (w[0] * dd[1] - w[1] * dd[0]) / den
            s = (w[0] * d1[1] - w[1] * d1[0]) / den
            if -1e-9 <= s <= 1 + 1e-9:
                ts.append(t)
        else:
            c2 = plano.para_2d(o["c"])
            r = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
            for t in _inter_reta_circ(a2, b2, c2, r):
                if _no_arco2(plano, o, a2 + t * (b2 - a2)):
                    ts.append(t)
    if not prolongar:
        ts = [t for t in ts if -1e-9 <= t <= 1 + 1e-9]
    return sorted(ts)


def cortes_arco(m, plano: Plano, o: dict) -> list[float]:
    """Ângulos (rad, a partir de a, 0–varredura) onde as outras entidades cortam o arco."""
    c2 = plano.para_2d(o["c"])
    r = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
    pts = []
    for k, x in _entidades_plano(m, plano, f"A{o['id']}"):
        if k == "L":
            a2, b2 = plano.para_2d(x["a"]), plano.para_2d(x["b"])
            pts += [a2 + t * (b2 - a2) for t in _inter_reta_circ(a2, b2, c2, r) if -1e-9 <= t <= 1 + 1e-9]
        else:
            r2 = float(np.linalg.norm(np.asarray(x["a"]) - np.asarray(x["c"])))
            pts += [p for p in _inter_circ_circ(c2, r, plano.para_2d(x["c"]), r2) if _no_arco2(plano, x, p)]
    th = varredura(o)
    return sorted({round(a, 12) for a in (angulo_no_arco(o, plano.para_3d(p)) for p in pts) if a <= th + 1e-9})


# ---------------------------------------------------------------- aparar / estender

def aparar(m, plano: Plano, ref: str, q3) -> str:
    """Aparo inteligente: tira o trecho da entidade (entre cruzamentos) onde se clicou. Sem cruzamento, apaga a
    entidade inteira. Devolve o que foi feito."""
    from .esboco_rel import entidade, limpar_referencias
    e = esboco_do_modelo(m)
    o = entidade(e, ref)
    if o is None:
        raise ValueError("entidade não encontrada")
    if o.get("perfil"):
        raise ValueError(f"{ref} já é membro — apare antes de virar barra")
    if ref[0] == "L":
        a2, b2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
        d = b2 - a2
        t0 = float(np.clip((plano.para_2d(q3) - a2) @ d / (d @ d), 0, 1))
        ts = [t for t in cortes_linha(m, plano, o) if 1e-6 < t < 1 - 1e-6]
        antes = max([t for t in ts if t < t0], default=None)
        depois = min([t for t in ts if t > t0], default=None)
        if antes is None and depois is None:
            e["linhas"].remove(o)
            limpar_referencias(e)
            return "apagada"
        if antes is not None and depois is not None:
            nv = nova_linha(e, plano.para_3d(a2 + depois * d), o["b"], o["plano"], construcao=o.get("construcao", False),
                            centro=o.get("centro", False))
            o["b"] = plano.para_3d(a2 + antes * d)
            from .esboco_rel import ao_dividir_linha
            ao_dividir_linha(e, o["id"], nv["id"])
            return "trecho do meio retirado"
        if antes is not None:
            o["b"] = plano.para_3d(a2 + antes * d)
        else:
            o["a"] = plano.para_3d(a2 + depois * d)
        e["cotas"] = [c for c in e["cotas"] if ref not in c["refs"]]
        return "ponta aparada"
    # arco / círculo
    ang = angulo_no_arco(o, q3)
    cs = [a for a in cortes_arco(m, plano, o)]
    if o.get("circulo"):
        if len(cs) < 2:
            e["arcos"].remove(o)
            limpar_referencias(e)
            return "apagado"
        antes = max([a for a in cs if a < ang], default=cs[-1])
        depois = min([a for a in cs if a > ang], default=cs[0])
        o["a"], o["b"], o["circulo"] = ponto_no_arco(o, depois), ponto_no_arco(o, antes), False
        return "círculo virou arco"
    cs = [a for a in cs if 1e-6 < a < varredura(o) - 1e-6]
    antes = max([a for a in cs if a < ang], default=None)
    depois = min([a for a in cs if a > ang], default=None)
    if antes is None and depois is None:
        e["arcos"].remove(o)
        limpar_referencias(e)
        return "apagado"
    if antes is not None and depois is not None:
        novo_arco(e, o["c"], ponto_no_arco(o, depois), o["b"], o["n"], o["plano"], False, o.get("construcao", False))
        o["b"] = ponto_no_arco(o, antes)
        return "trecho do meio retirado"
    if antes is not None:
        o["b"] = ponto_no_arco(o, antes)
    else:
        o["a"] = ponto_no_arco(o, depois)
    return "ponta aparada"


def estender(m, plano: Plano, ref: str, q3) -> bool:
    """Estende a ponta da linha mais perto do clique até a próxima entidade na direção dela."""
    from .esboco_rel import entidade
    e = esboco_do_modelo(m)
    o = entidade(e, ref)
    if o is None or ref[0] != "L":
        raise ValueError("estender: escolha uma linha")
    if o.get("perfil"):
        raise ValueError(f"{ref} já é membro")
    a2, b2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
    q2 = plano.para_2d(q3)
    lado_b = np.linalg.norm(q2 - b2) <= np.linalg.norm(q2 - a2)
    ts = cortes_linha(m, plano, o, prolongar=True)
    if lado_b:
        cand = [t for t in ts if t > 1 + 1e-6]
        if not cand:
            return False
        o["b"] = plano.para_3d(a2 + min(cand) * (b2 - a2))
    else:
        cand = [t for t in ts if t < -1e-6]
        if not cand:
            return False
        o["a"] = plano.para_3d(a2 + max(cand) * (b2 - a2))
    e["cotas"] = [c for c in e["cotas"] if ref not in c["refs"]]
    return True


# ---------------------------------------------------------------- deslocar / espelhar / padrões

def deslocar(m, plano: Plano, refs: list[str], distancia: float, inverter: bool = False, bidirecional: bool = False,
             construcao_original: bool = False) -> list[str]:
    """Deslocar entidades (offset) no plano. Linhas encadeadas: os cantos do contorno deslocado são unidos (como o
    SOLIDWORKS); arcos mudam de raio. Lado: à esquerda do sentido da 1ª linha (inverter = direita)."""
    from .esboco_rel import entidade
    if distancia <= 0:
        raise ValueError("distância tem de ser positiva")
    e = esboco_do_modelo(m)
    ents = [(r, entidade(e, r)) for r in refs]
    if any(o is None for _, o in ents):
        raise ValueError("entidade não encontrada")
    lados = [1.0, -1.0] if bidirecional else [-1.0 if inverter else 1.0]
    novas = []
    linhas = [o for r, o in ents if r[0] == "L"]
    cadeia = _ordenar_cadeia(linhas)
    for lado in lados:
        segs = []
        for o, inv in cadeia:
            a2, b2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
            if inv:
                a2, b2 = b2, a2
            d = (b2 - a2) / np.linalg.norm(b2 - a2)
            n = np.array([-d[1], d[0]]) * lado * distancia
            segs.append([a2 + n, b2 + n])
        fechada = len(cadeia) > 2 and _fechada(cadeia, plano)
        for k in range(len(segs) - (0 if fechada else 1)):          # une os cantos
            s1, s2 = segs[k], segs[(k + 1) % len(segs)]
            p = _inter_retas(s1[0], s1[1], s2[0], s2[1])
            if p is not None:
                s1[1], s2[0] = p, p.copy()
        for (o, _), s in zip(cadeia, segs):
            ln = _linha(m, plano, s[0], s[1])
            if ln is not None:
                novas.append(f"L{ln['id']}")
        for r, o in ents:
            if r[0] == "A":
                rr = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
                k = (rr + lado * distancia) / rr
                if k <= 0:
                    raise ValueError(f"deslocar {r}: raio ficaria negativo")
                c = np.asarray(o["c"], float)
                x = novo_arco(e, c, c + (np.asarray(o["a"]) - c) * k, c + (np.asarray(o["b"]) - c) * k, o["n"],
                              o["plano"], o.get("circulo", False))
                _rel(e, "concentrica", [r, f"A{x['id']}"], plano)
                novas.append(f"A{x['id']}")
    if construcao_original:
        alternar_construcao(m, refs, True)
    return novas


def _fechada(cadeia, plano) -> bool:
    (o0, i0), (o1, i1) = cadeia[0], cadeia[-1]
    ini = o0["b"] if i0 else o0["a"]
    fim = o1["a"] if i1 else o1["b"]
    return np.linalg.norm(np.asarray(ini) - np.asarray(fim)) <= TOL


def _inter_retas(a1, b1, a2, b2):
    d1, d2 = b1 - a1, b2 - a2
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-12:
        return None
    w = a2 - a1
    return a1 + d1 * ((w[0] * d2[1] - w[1] * d2[0]) / den)


def _ordenar_cadeia(linhas: list[dict]) -> list[tuple[dict, bool]]:
    """Ordena as linhas em sequência ponta com ponta; (linha, invertida)."""
    if not linhas:
        return []
    resto = list(linhas)
    cad = [(resto.pop(0), False)]
    mudou = True
    while resto and mudou:
        mudou = False
        fim = cad[-1][0]["a"] if cad[-1][1] else cad[-1][0]["b"]
        ini = cad[0][0]["b"] if cad[0][1] else cad[0][0]["a"]
        for o in list(resto):
            if np.linalg.norm(np.asarray(o["a"]) - fim) <= TOL:
                cad.append((o, False))
            elif np.linalg.norm(np.asarray(o["b"]) - fim) <= TOL:
                cad.append((o, True))
            elif np.linalg.norm(np.asarray(o["b"]) - ini) <= TOL:
                cad.insert(0, (o, False))
            elif np.linalg.norm(np.asarray(o["a"]) - ini) <= TOL:
                cad.insert(0, (o, True))
            else:
                continue
            resto.remove(o)
            mudou = True
            break
    return cad + [(o, False) for o in resto]


def _copiar(m, ref, f, plano: Plano) -> str | None:
    """Cópia da entidade com os pontos levados por f (3D → 3D)."""
    from .esboco_rel import entidade
    e = esboco_do_modelo(m)
    o = entidade(e, ref)
    if ref[0] == "L":
        ln = nova_linha(e, f(o["a"]), f(o["b"]), plano.nome, construcao=o.get("construcao", False),
                        centro=o.get("centro", False))
        return f"L{ln['id']}"
    if ref[0] == "A":
        c = f(o["c"])
        a, b = f(o["a"]), f(o["b"])
        n = np.asarray(o["n"], float)
        nn = f(np.asarray(o["c"]) + n) - c
        x = novo_arco(e, c, a, b, nn, plano.nome, o.get("circulo", False), o.get("construcao", False))
        return f"A{x['id']}"
    if ref[0] == "P":
        return f"P{novo_ponto(e, f(o['p']), plano.nome)['id']}"
    return None


def espelhar(m, plano: Plano, refs: list[str], eixo: str, copiar: bool = True) -> list[str]:
    """Espelha em torno da linha 'eixo' (de preferência linha de centro). As cópias ganham relação simétrica nas
    pontas (como o SOLIDWORKS). copiar=False: move em vez de copiar."""
    from .esboco_rel import entidade
    e = esboco_do_modelo(m)
    ax = entidade(e, eixo)
    if ax is None or eixo[0] != "L":
        raise ValueError("escolha uma linha (de centro) como eixo do espelho")
    a = np.asarray(ax["a"], float)
    d = np.asarray(ax["b"], float) - a
    d /= np.linalg.norm(d)
    n = np.cross(d, plano.normal)                          # normal do plano de espelhamento
    n /= np.linalg.norm(n)

    def f(p):
        p = np.asarray(p, float)
        return p - 2 * ((p - a) @ n) * n
    novas = []
    for r in refs:
        if r == eixo:
            continue
        x = _copiar(m, r, f, plano)
        if x is None:
            continue
        novas.append(x)
        o, c = entidade(e, r), entidade(e, x)
        if r[0] == "L":
            for p in ("a", "b"):
                if np.linalg.norm(np.asarray(o[p]) - np.asarray(c[p])) > TOL:
                    _rel(e, "simetrica", [f"{r}.{p}", f"{x}.{p}", eixo], plano)
        if r[0] == "A" and not o.get("circulo"):
            c["a"], c["b"] = c["b"].copy(), c["a"].copy()      # espelho inverte o sentido do arco
            c["n"] = np.asarray(o["n"], float).copy()
    if not copiar:
        from .esboco_rel import limpar_referencias
        for r in refs:
            if r == eixo:
                continue
            o = entidade(e, r)
            lista = {"L": "linhas", "A": "arcos", "P": "pontos"}[r[0]]
            e[lista].remove(o)
        limpar_referencias(e)
    return novas


def padrao_linear(m, plano: Plano, refs: list[str], direcao, passo: float, n: int, direcao2=None,
                  passo2: float = 0.0, n2: int = 1) -> list[str]:
    """Cópias espaçadas de 'passo' na direção (2D no plano), n instâncias (contando o original); 2ª direção opcional."""
    if n < 1 or n2 < 1:
        raise ValueError("número de instâncias tem de ser ≥ 1")
    d1 = np.asarray(direcao, float)
    d1 = plano.u * d1[0] + plano.v * d1[1]
    d1 /= np.linalg.norm(d1)
    d2 = None
    if direcao2 is not None:
        d2 = np.asarray(direcao2, float)
        d2 = plano.u * d2[0] + plano.v * d2[1]
        d2 /= np.linalg.norm(d2)
    novas = []
    for i in range(n):
        for j in range(n2 if d2 is not None else 1):
            if i == 0 and j == 0:
                continue
            desl = d1 * passo * i + (d2 * passo2 * j if d2 is not None else 0.0)
            for r in refs:
                x = _copiar(m, r, lambda p, s=desl: np.asarray(p, float) + s, plano)
                if x:
                    novas.append(x)
    return novas


def padrao_circular(m, plano: Plano, refs: list[str], centro_uv, n: int, angulo_total: float = 360.0) -> list[str]:
    """n instâncias igualmente espaçadas em angulo_total (360° = volta inteira, sem repetir a última)."""
    if n < 2:
        raise ValueError("número de instâncias tem de ser ≥ 2")
    c = plano.para_3d(np.asarray(centro_uv, float))
    k = plano.normal
    passo = math.radians(angulo_total) / (n if abs(angulo_total - 360.0) < 1e-9 else n - 1)
    novas = []
    for i in range(1, n):
        t = passo * i
        R = (math.cos(t) * np.eye(3) + math.sin(t) * np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
             + (1 - math.cos(t)) * np.outer(k, k))
        for r in refs:
            x = _copiar(m, r, lambda p, R=R: c + R @ (np.asarray(p, float) - c), plano)
            if x:
                novas.append(x)
    return novas


def converter_entidades(m, plano: Plano, barras: list[int] = (), linhas: list[int] = ()) -> list[str]:
    """Converter entidades: barras do modelo e/ou linhas de outros planos projetadas no plano do esboço."""
    e = esboco_do_modelo(m)

    def proj(p):
        p = np.asarray(p, float)
        return p - plano.distancia(p) * plano.normal
    novas = []
    pares = [(m.juntas[m.barras[f]["i"]], m.juntas[m.barras[f]["j"]]) for f in barras] + \
            [(e["linhas"][k]["a"], e["linhas"][k]["b"]) for k in linhas]
    for a, b in pares:
        pa, pb = proj(a), proj(b)
        if np.linalg.norm(pb - pa) <= TOL:
            continue
        ln = nova_linha(e, pa, pb, plano.nome)
        novas.append(f"L{ln['id']}")
    return novas


def alternar_construcao(m, refs: list[str], valor: bool | None = None) -> int:
    """Geometria de construção (não vira membro; tracejada). valor None = inverte."""
    from .esboco_rel import entidade
    e = esboco_do_modelo(m)
    n = 0
    for r in refs:
        o = entidade(e, r)
        if o is None or r[0] == "P":
            continue
        if o.get("perfil"):
            raise ValueError(f"{r} já é membro — não pode ser de construção")
        o["construcao"] = (not o.get("construcao")) if valor is None else valor
        if not o["construcao"]:
            o["centro"] = False
        n += 1
    return n


def segmentos_arco_membro(o, passo_graus: float = 10.0) -> list[tuple[np.ndarray, np.ndarray]]:
    """Arco → segmentos retos para virar barras (membro curvo discretizado)."""
    P = pontos_arco(o, passo_graus)
    return [(P[k], P[k + 1]) for k in range(len(P) - 1)]


def membro_arcos(m, indices: list[int], perfil: str, passo_graus: float = 10.0, cardinal: int | None = None,
                 ang: float | None = None) -> list[int]:
    """Arcos/círculos do esboço → barras retas (segmentos de no máximo passo_graus) com o perfil."""
    from .modelador import catalogo, importar_linhas, secao_catalogo
    e = esboco_do_modelo(m)
    if perfil not in m.secoes:
        if perfil not in catalogo():
            raise ValueError(f"perfil '{perfil}' não existe no modelo nem no catálogo")
        m.secoes[perfil] = secao_catalogo(perfil, "A36" if "A36" in m.materiais else next(iter(m.materiais)))
    segs = []
    for k in indices:
        o = e["arcos"][k]
        if o.get("construcao"):
            raise ValueError(f"A{o['id']} é de construção — não vira membro")
        segs += segmentos_arco_membro(o, passo_graus)
        o["perfil"] = perfil
    novas = importar_linhas(m, segs, perfil, tol=1.0) if segs else []
    from .esboco import alinhar_barras
    alinhar_barras(m, novas, cardinal, ang)
    return novas
