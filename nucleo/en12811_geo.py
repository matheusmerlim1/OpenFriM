"""Geometria de um Andaime (feature de nucleo/trelica3d.py) para as cargas da EN 12811-1: eixos da planta (U ao longo
das longarinas, V ao longo das travessas), posições dos montantes, cotas dos níveis e, no modelo (tubos no eixo ou
afastados com abraçadeiras), as barras de cada tubo — travessas de um nível, longarinas e travessas das faces e o
nó de cada montante na altura do nível."""
from __future__ import annotations

import numpy as np

from nucleo import andaime as A
from nucleo import trelica3d as T3

TOL = 1.0


def andaimes(m) -> list[dict]:
    """Features Andaime do modelo."""
    from nucleo.esboco import esboco_do_modelo
    return [t for t in T3.lista(esboco_do_modelo(m)) if t.get("tipo") in ("andaime", "plataforma")]


def contraventamentos(m) -> list[dict]:
    from nucleo.esboco import esboco_do_modelo
    return [t for t in T3.lista(esboco_do_modelo(m)) if t.get("tipo") == "contrav"]


def _unico(vals, tol=TOL) -> list[float]:
    out: list[float] = []
    for v in sorted(vals):
        if not out or v - out[-1] > tol:
            out.append(float(v))
    return out


def geometria(m, t: dict) -> dict:
    """{O, U, V (unitários), xu, xv (posições dos montantes, mm, a partir de O), Lu, Lv, z (cotas dos níveis, mm),
    tubos: [(a_real, b_real, papel, a_eixo, b_eixo, barras)]} da feature. t de tipo "soltos" (tubos sem feature,
    nucleo.en12811_soltos) traz os segmentos (eixos ajustados à grade) e os tubos reais prontos."""
    soltos = t.get("tipo") == "soltos"
    segs = t["segmentos"] if soltos else T3.segmentos(m, t)
    mont = [(np.asarray(a, float), np.asarray(b, float)) for a, b, p in segs if p == "montante"]
    lon = [(np.asarray(a, float), np.asarray(b, float)) for a, b, p in segs if p == "longarina"]
    tra = [(np.asarray(a, float), np.asarray(b, float)) for a, b, p in segs if p == "travessa"]
    if not mont or not lon or not tra:
        raise ValueError(f"{t['nome']}: o andaime precisa de montantes, longarinas e travessas")

    def unit(s):
        d = s[1] - s[0]
        return d / np.linalg.norm(d)
    U, V = unit(lon[0]), unit(tra[0])
    if abs(U[2]) > 1e-3 or abs(V[2]) > 1e-3:
        raise ValueError(f"{t['nome']}: as cargas da EN 12811-1 pedem andaime com níveis horizontais")
    pts = [p for s in mont for p in s]
    p0 = pts[0]
    us = [float((p - p0) @ U) for p in pts]
    vs = [float((p - p0) @ V) for p in pts]
    O = p0 + U * min(us) + V * min(vs)
    O[2] = min(float(p[2]) for p in pts)
    xu = _unico([u - min(us) for u in us])
    xv = _unico([v - min(vs) for v in vs])
    z = _unico([float(a[2]) for a, b in lon + tra])
    from nucleo.andaime_exc import barras_por_tubo
    reais = t["tubos"] if soltos else T3.tubos(m, t)
    grupos = barras_por_tubo(m, [(a, b, p) for a, b, p, _ in reais], t.get("barras", []))
    from nucleo.ligar_tubos import eh_ligacao
    tubos = []
    for (a, b, p, k), fs in zip(reais, grupos):
        ea, eb = A.pontas_da_chave(k)
        tubos.append((np.asarray(a, float), np.asarray(b, float), p, ea, eb, [f for f in fs if not eh_ligacao(m, f)]))
    return {"O": O, "U": U, "V": V, "xu": xu, "xv": xv, "Lu": xu[-1], "Lv": xv[-1], "z": z, "tubos": tubos,
            "nome": t["nome"]}


def coord(geo: dict, p) -> tuple[float, float]:
    """(u, v) do ponto na planta do andaime (mm)."""
    d = np.asarray(p, float) - geo["O"]
    return float(d @ geo["U"]), float(d @ geo["V"])


def travessas(geo: dict, z: float) -> list[tuple[float, list[int]]]:
    """[(u da travessa, barras)] das travessas do nível z, em ordem de u (intermediárias incluídas)."""
    out: dict = {}
    for a, b, p, ea, eb, fs in geo["tubos"]:
        if p == "travessa" and abs(ea[2] - z) <= TOL and abs(eb[2] - z) <= TOL:
            u = round(coord(geo, (ea + eb) / 2)[0], 1)
            out.setdefault(u, []).extend(fs)
    return sorted(out.items())


def face(geo: dict, z: float, papel: str, lado: str) -> list[int]:
    """Barras da longarina (papel "longarina", lado "v0"/"v1") ou da travessa de ponta ("travessa", "u0"/"u1") da
    face externa no nível z."""
    alvo = {"v0": 0.0, "v1": geo["Lv"], "u0": 0.0, "u1": geo["Lu"]}[lado]
    k = 1 if lado[0] == "v" else 0
    out = []
    for a, b, p, ea, eb, fs in geo["tubos"]:
        if p != papel or abs(ea[2] - z) > TOL or abs(eb[2] - z) > TOL:
            continue
        if abs(coord(geo, (ea + eb) / 2)[k] - alvo) <= TOL:
            out += fs
    return out


def nos_montantes(m, geo: dict, z: float, raio: float = 150.0) -> dict:
    """{(i, j): junta} — em cada montante (posição xu[i], xv[j]) o nó do modelo mais perto da cota z (até `raio` mm;
    com tubos afastados é o nó da abraçadeira da longarina)."""
    out = {}
    dist: dict = {}
    for a, b, p, ea, eb, fs in geo["tubos"]:
        if p != "montante":
            continue
        u, v = coord(geo, ea)
        i = min(range(len(geo["xu"])), key=lambda k: abs(geo["xu"][k] - u))
        j = min(range(len(geo["xv"])), key=lambda k: abs(geo["xv"][k] - v))
        if abs(geo["xu"][i] - u) > TOL or abs(geo["xv"][j] - v) > TOL:
            continue
        for f in fs:
            for q in ("i", "j"):
                n = m.barras[f][q]
                d = abs(float(m.juntas[n][2]) - z)
                if d <= raio and d < dist.get((i, j), np.inf):
                    out[(i, j)], dist[(i, j)] = n, d
    return out


def gaiola(geo: dict) -> bool:
    """6.2.2.6 / 6.2.2.4: mais de dois montantes nas duas direções."""
    return len(geo["xu"]) > 2 and len(geo["xv"]) > 2


def montante_central(geo: dict) -> tuple[float, float]:
    """(u, v) do montante interno mais perto do centro da planta (sem interno: o centro)."""
    cu, cv = geo["Lu"] / 2, geo["Lv"] / 2
    us = geo["xu"][1:-1] or [cu]
    vs = geo["xv"][1:-1] or [cv]
    return min(us, key=lambda x: abs(x - cu)), min(vs, key=lambda x: abs(x - cv))


def retangulo_gaiola(geo: dict, area_m2: float) -> tuple[float, float, float, float]:
    """Área de até `area_m2` (6,0 m² — 6.2.2.6) em volta do montante central, dentro da planta: (u0, u1, v0, v1)."""
    Lu, Lv, A_ = geo["Lu"], geo["Lv"], area_m2 * 1e6
    if Lu * Lv <= A_:
        return 0.0, Lu, 0.0, Lv
    su = sv = A_ ** 0.5
    if sv > Lv:
        sv, su = Lv, A_ / Lv
    if su > Lu:
        su, sv = Lu, A_ / Lu
    cu, cv = montante_central(geo)
    u0 = min(max(cu - su / 2, 0.0), Lu - su)
    v0 = min(max(cv - sv / 2, 0.0), Lv - sv)
    return u0, u0 + su, v0, v0 + sv


def retangulo_q2(geo: dict, ap: float) -> tuple[float, float, float, float]:
    """Área parcial de q2 (6.2.2.4, Figura 5): ap × l de cada lado da travessa central, largura toda (Fig. 5c); na
    gaiola, √ap × l por √ap × w nos 4 vãos em volta do montante central (Fig. 5d)."""
    cu, cv = montante_central(geo)
    xu, xv = geo["xu"], geo["xv"]

    def vizinhos(xs, c):
        k = min(range(len(xs)), key=lambda i: abs(xs[i] - c))
        esq = xs[k] - xs[k - 1] if k > 0 else 0.0
        dir_ = xs[k + 1] - xs[k] if k + 1 < len(xs) else 0.0
        return xs[k], esq, dir_
    u, le, ld = vizinhos(xu, cu)
    if not gaiola(geo):
        return u - ap * le, u + ap * ld, 0.0, geo["Lv"]
    r = ap ** 0.5
    v, we, wd = vizinhos(xv, cv)
    return u - r * le, u + r * ld, v - r * we, v + r * wd
