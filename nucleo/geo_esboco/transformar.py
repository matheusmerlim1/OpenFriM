"""Deslocar, espelhar, padrões linear e circular, converter e geometria de construção."""
from __future__ import annotations
import math
import numpy as np
from nucleo.esboco import Plano, esboco_do_modelo, nova_linha
from nucleo.geo_esboco.entidades import TOL, _linha, _rel, novo_arco, novo_ponto


def deslocar(m, plano: Plano, refs: list[str], distancia: float, inverter: bool = False, bidirecional: bool = False,
             construcao_original: bool = False) -> list[str]:
    """Deslocar entidades (offset) no plano. Linhas encadeadas: os cantos do contorno deslocado são unidos (como o
    SOLIDWORKS); arcos mudam de raio. Lado: à esquerda do sentido da 1ª linha (inverter = direita)."""
    from nucleo.esboco_rel import entidade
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
    from nucleo.esboco_rel import entidade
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
    from nucleo.esboco_rel import entidade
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
        from nucleo.esboco_rel import limpar_referencias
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
    from nucleo.esboco_rel import entidade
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
