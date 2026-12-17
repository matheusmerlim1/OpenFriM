"""Plataforma de trabalho sobre esboço (pedido de 17/dez: "um botão chamado plataforma... cria o esboço e ele gera uma
plataforma"): o contorno FECHADO do esboço (qualquer polígono, côncavo vale) é a planta; a plataforma de tubo e
abraçadeira fica na altura dada acima do plano do esboço. É a forma "Plataforma sobre esboço" do Andaime (mesma
feature de nucleo/trelica3d.py, tipo "plataforma"): tubos afastados, abraçadeiras, Ajustar/Remover/Incluir tubo, apoios,
.$2k e cargas da EN 12811-1 vêm do andaime.

Planta em coordenadas locais (s, t): s ao longo das longarinas (direção do lado mais comprido do contorno, girada de
`plat_giro`), t ao longo das travessas. Montantes nos cantos, nas linhas de longarina (grade de vãos do andaime:
nucleo.andaime.posicoes nas duas direções, sobre a caixa do contorno) e ao longo dos lados; longarinas internas
(t constante) de lado a lado e uma em cada lado do contorno (lado paralelo a t = travessa de ponta, como no andaime);
travessas (s constante) apoiadas nas longarinas no espaçamento pedido (ou N por vão), com as pontas sobrando além do
lado; níveis intermediários até a plataforma (longarinas e travessas principais), guarda-corpo (corrimão,
travessão intermediário e rodapé em tubo) nos lados e diagonais nas faces externas.

Segmentos (a, b, papel) com os papéis do andaime ("montante", "longarina", "travessa", "diagonal") — os afastamentos e
as abraçadeiras são os do andaime (nucleo.andaime_exc)."""
from __future__ import annotations

import math

import numpy as np

from nucleo import andaime as A

TIPO = "plataforma"
NOMES = {TIPO: "Plataforma"}
CONTINUOS = {TIPO: {"montante"}}
MODOS_TRAV = {"espaco": "Pelo espaçamento máximo", "quantidade": "Quantidade por vão (entre montantes)"}
GUARDA = {"com": "Com guarda-corpo nos lados", "sem": "Sem guarda-corpo"}
PADRAO = dict(plat_giro=0.0, plat_modo_t="espaco", plat_esp_t=1000.0, plat_n_t=1.0, plat_ponta=100.0, plat_gc="com",
              plat_gc_h=1000.0, plat_gc_meio=500.0, plat_rodape=150.0)
NUM = ("plat_giro", "plat_esp_t", "plat_n_t", "plat_ponta", "plat_gc_h", "plat_gc_meio", "plat_rodape")
TXT = ("plat_modo_t", "plat_gc")
TOL = 1.0               # mm
FOLGA = 250.0           # mm: montante da grade a menos disso de um lado não entra (fica o do lado)
EPS = 1e-3              # mm: a reta de corte passa um tiquinho acima (canto e lado sobre a reta)


# ---- planta -------------------------------------------------------------------------------------------------------
def _sem_alinhados(P: list) -> list:
    """Tira os cantos no meio de um lado reto (linhas do esboço partidas)."""
    out = list(P)
    k = 0
    while len(out) > 3 and k < len(out):
        a, b, c = out[k - 1], out[k], out[(k + 1) % len(out)]
        if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) <= TOL * math.dist(a, c):
            out.pop(k)
        else:
            k += 1
    return out


def quadro(cantos, giro: float = 0.0) -> tuple:
    """(O, u, v, n, P2): origem, direção das longarinas u, das travessas v, normal n (para cima) e os cantos em (s, t)
    — u = lado mais comprido girado de `giro` graus em volta de n. Erro se o contorno não é plano."""
    c0 = np.asarray(cantos, float)
    if len(c0) < 3:
        raise ValueError("a plataforma precisa de um contorno fechado com 3 lados ou mais")
    n = A._normal(c0)
    O = c0[0]
    if np.max(np.abs((c0 - O) @ n)) > TOL:
        raise ValueError("o contorno da plataforma não é plano")
    lados = [c0[(i + 1) % len(c0)] - c0[i] for i in range(len(c0))]
    d = max(lados, key=np.linalg.norm)
    d = d - (d @ n) * n
    d /= np.linalg.norm(d)
    g = math.radians(giro)
    u = math.cos(g) * d + math.sin(g) * np.cross(n, d)
    v = np.cross(n, u)
    P2 = _sem_alinhados([(float((p - O) @ u), float((p - O) @ v)) for p in c0])
    return O, u, v, n, P2


def _lados(P2: list) -> list:
    return [(P2[i], P2[(i + 1) % len(P2)]) for i in range(len(P2))]


def cortes(P2: list, k: int, x: float) -> list[tuple[float, float]]:
    """Trechos [(ini, fim)] da reta coordenada k = x (k = 1: t = x, trechos em s; k = 0: s = x, trechos em t) dentro
    do polígono (regra par-ímpar, reta deslocada de EPS para canto/lado sobre ela não contar duas vezes)."""
    o, xe, xs = 1 - k, x + EPS, []
    for p, q in _lados(P2):
        if (p[k] <= xe < q[k]) or (q[k] <= xe < p[k]):
            xs.append(p[o] + (xe - p[k]) * (q[o] - p[o]) / (q[k] - p[k]))
    xs.sort()
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2) if xs[i + 1] - xs[i] > TOL]


def _dist_lado(p, a, b) -> float:
    ab = (b[0] - a[0], b[1] - a[1])
    L2 = ab[0] ** 2 + ab[1] ** 2
    s = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / L2))
    return math.dist(p, (a[0] + s * ab[0], a[1] + s * ab[1]))


def no_contorno(P2: list, p) -> bool:
    return any(_dist_lado(p, a, b) <= TOL for a, b in _lados(P2))


class _Pontos:
    """Montantes em (s, t), sem repetir (até TOL)."""

    def __init__(self):
        self.lst: list = []

    def add(self, p) -> tuple:
        for q in self.lst:
            if math.dist(p, q) <= TOL:
                return q
        p = (float(p[0]), float(p[1]))
        self.lst.append(p)
        return p


def _trav_pos(xs: list, modo: str, esp: float, n: int) -> list[float]:
    """s das travessas: as das linhas de montantes (principais) e as intermediárias de cada vão."""
    out = [xs[0]]
    for x0, x1 in zip(xs[:-1], xs[1:]):
        k = max(0, int(n)) if modo == "quantidade" else max(0, math.ceil((x1 - x0) / esp - 1e-9) - 1)
        out += [x0 + (x1 - x0) * i / (k + 1) for i in range(1, k + 1)] + [x1]
    return out


def planta(P2: list, vao_c: float = 2500.0, vao_l: float = 1200.0, modo_c: str = "iguais", modo_l: str = "iguais",
           vaos_c="", vaos_l="", modo_t: str = "espaco", esp_t: float = 1000.0, n_t: int = 1,
           ponta: float = 100.0) -> dict:
    """Grade em planta: {"mont": [(s, t)], "borda": [montantes nos lados], "long": [((s,t),(s,t))] internas,
    "lados": [(p, q, papel)] por vão de cada lado, "trav": [(s, [(t0, t1)])] por s com os pedaços (pontas sobrando
    `ponta` além do lado), "xs": s das linhas de montantes}."""
    if modo_t == "espaco" and esp_t <= 0:
        raise ValueError("espaçamento das travessas tem de ser maior que zero")
    ss = [p[0] for p in P2]
    tt = [p[1] for p in P2]
    s0, t0 = min(ss), min(tt)
    xs = [s0 + x for x in A.posicoes(max(ss) - s0, modo_c, vao_c, vaos_c)]
    ts = [t0 + x for x in A.posicoes(max(tt) - t0, modo_l, vao_l, vaos_l)]
    pts = _Pontos()
    for p in P2:
        pts.add(p)
    long, linhas = [], []                                      # linhas: (t, [(s0, s1)]) das longarinas internas
    for t in ts:
        if not t0 + TOL < t < max(tt) - TOL:
            continue
        trechos = cortes(P2, 1, t)
        linhas.append((t, trechos))
        for a, b in trechos:
            sl = [a] + [x for x in xs if a + FOLGA < x < b - FOLGA] + [b]
            ps = [pts.add((x, t)) for x in sl]
            long += [(p, q) for p, q in zip(ps[:-1], ps[1:]) if not no_contorno(P2, ((p[0] + q[0]) / 2, t))]
    lados = []
    for a, b in _lados(P2):
        L = math.dist(a, b)
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        par_s, par_t = abs(b[1] - a[1]) <= TOL, abs(b[0] - a[0]) <= TOL
        if par_s:                                              # lado ao longo das longarinas: montantes da grade
            for x in xs:
                c = (x - a[0]) * d[0]
                if FOLGA < c < L - FOLGA:
                    pts.add((x, a[1]))
        us = sorted({round((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1], 3) for p in pts.lst if _dist_lado(p, a, b) <= TOL})
        if not (par_s or par_t):                               # lado inclinado: vãos de no máximo o maior vão
            vmax, novos = max(vao_c, vao_l), [us[0]]
            for c0, c1 in zip(us[:-1], us[1:]):
                k = max(1, math.ceil((c1 - c0) / vmax - 1e-9))
                novos += [c0 + (c1 - c0) * i / k for i in range(1, k + 1)]
            us = novos
        ps = [pts.add((a[0] + c * d[0], a[1] + c * d[1])) for c in us]
        lados += [(p, q, "travessa" if par_t else "longarina") for p, q in zip(ps[:-1], ps[1:])]
    trav = []
    for x in _trav_pos(xs, modo_t, esp_t, n_t):
        if not s0 + TOL < x < max(ss) - TOL:
            continue
        pedacos = []
        for a, b in cortes(P2, 0, x):
            corte = [t for t, tr in linhas if a + TOL < t < b - TOL and any(c - TOL <= x <= e + TOL for c, e in tr)]
            tl = [a - ponta] + corte + [b + ponta]
            pedacos += [(c, e) for c, e in zip(tl[:-1], tl[1:]) if not no_contorno(P2, (x, (c + e) / 2))]
        if pedacos:
            trav.append((x, pedacos))
    borda = [p for p in pts.lst if no_contorno(P2, p)]
    return {"mont": list(pts.lst), "borda": borda, "long": long, "lados": lados, "trav": trav, "xs": xs}


# ---- estrutura ----------------------------------------------------------------------------------------------------
def plataforma(cantos, altura: float, nivel: float = 2000.0, vao_c: float = 2500.0, vao_l: float = 1200.0,
               diagonais: str = "zigue", base: bool = True, modo_c: str = "iguais", modo_l: str = "iguais",
               vaos_c="", vaos_l="", giro: float = 0.0, modo_t: str = "espaco", esp_t: float = 1000.0,
               n_t: int = 1, ponta: float = 100.0, guarda: bool = True, gc_h: float = 1000.0, gc_meio: float = 500.0,
               rodape: float = 150.0) -> list:
    """Segmentos (a, b, papel) da plataforma sobre o contorno `cantos` (3D, plano do esboço) a `altura` acima dele:
    montantes do pé à plataforma (os dos lados sobem até o corrimão se há guarda-corpo), níveis de no máximo `nivel`
    (longarinas e travessas principais; base = também no pé), travessas intermediárias só na plataforma,
    guarda-corpo (corrimão gc_h, intermediário gc_meio e rodapé acima do piso; 0 = sem) e diagonais nas faces."""
    if altura <= 0 or nivel <= 0:
        raise ValueError("altura e altura de cada nível têm de ser maiores que zero")
    if diagonais not in A.DIAGONAIS:
        raise ValueError(f"diagonais '{diagonais}' desconhecidas")
    if guarda and gc_h <= 0:
        raise ValueError("altura do guarda-corpo tem de ser maior que zero")
    O, u, v, n, P2 = quadro(cantos, giro)
    g = planta(P2, vao_c, vao_l, modo_c, modo_l, vaos_c, vaos_l, modo_t, esp_t, n_t, ponta)
    nk = max(1, math.ceil(altura / nivel - 1e-9))
    zs = [altura * k / nk for k in range(nk + 1)]

    def X(p, z):
        return O + u * p[0] + v * p[1] + n * z
    borda = set(g["borda"])
    segs = [(X(p, zs[k]), X(p, zs[k + 1]), "montante") for p in g["mont"] for k in range(nk)]
    if guarda:
        segs += [(X(p, altura), X(p, altura + gc_h), "montante") for p in g["borda"]]
    niveis = zs[0 if base else 1:]
    lon_s = [(X(p, z), X(q, z), "longarina") for z in niveis for p, q in g["long"]]
    lon_s += [(X(p, z), X(q, z), "longarina") for z in niveis for p, q, papel in g["lados"]
              if papel == "longarina" and abs(p[1] - q[1]) <= TOL]
    lon_o = [(X(p, z), X(q, z), "longarina") for z in niveis for p, q, papel in g["lados"]
             if papel == "longarina" and abs(p[1] - q[1]) > TOL]
    trav = [(X(p, z), X(q, z), "travessa") for z in niveis for p, q, papel in g["lados"] if papel == "travessa"]
    principais = {round(x, 3) for x in g["xs"]}
    for x, pedacos in g["trav"]:
        for z in (niveis if round(x, 3) in principais else [altura]):
            trav += [(X((x, a), z), X((x, b), z), "travessa") for a, b in pedacos]
    segs += lon_s + lon_o + trav
    if guarda:
        hs = [h for h in (gc_h, gc_meio, rodape) if 0 < h <= gc_h]
        segs += [(X(p, altura + h), X(q, altura + h), "longarina") for h in dict.fromkeys(hs) for p, q, _ in g["lados"]
                 if p in borda and q in borda]
    if diagonais != "nenhum":
        for i, (p, q, _) in enumerate(g["lados"]):
            for k in range(nk):
                sobe, desce = (X(p, zs[k]), X(q, zs[k + 1]), "diagonal"), (X(q, zs[k]), X(p, zs[k + 1]), "diagonal")
                segs += [sobe, desce] if diagonais == "x" else [sobe if (i + k) % 2 == 0 else desce]
    return segs


def resumo(segs: list) -> dict:
    """{papel: quantidade de tubos}."""
    out: dict = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def area(cantos) -> float:
    """Área da planta (m²) — para o texto do painel."""
    P2 = quadro(cantos)[4]
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in _lados(P2))) / 2e6


def cantos_da_feature(t: dict, ls: list, ks: list) -> list:
    """Cantos do contorno: 1 linha = laço fechado que a contém; 2 a 4 linhas escolhidas = o retângulo delas."""
    from nucleo import trelica_geo as TG
    cantos = TG.contorno_fechado(ls, ks[0]) if len(ks) == 1 else TG.retangulo_de_linhas([ls[k] for k in ks])
    if cantos is None:
        raise ValueError("a plataforma precisa de um contorno FECHADO no esboço — a linha clicada não fecha")
    return cantos


def segmentos(t: dict, ls: list, ks: list) -> list:
    """Segmentos da feature "plataforma" (nucleo.trelica3d.segmentos chama aqui por nucleo.andaime_formas)."""
    return plataforma(cantos_da_feature(t, ls, ks), float(t["altura"]), float(t["nivel"]), float(t["vao_c"]),
                      float(t["vao_l"]), str(t.get("diagonais", "zigue")), bool(t.get("base", True)),
                      t.get("modo_c", "iguais"), t.get("modo_l", "iguais"), t.get("vaos_c", ""), t.get("vaos_l", ""),
                      float(t.get("plat_giro", 0.0)), str(t.get("plat_modo_t", "espaco")),
                      float(t.get("plat_esp_t", 1000.0)), int(t.get("plat_n_t", 1)), float(t.get("plat_ponta", 100.0)),
                      str(t.get("plat_gc", "com")) == "com", float(t.get("plat_gc_h", 1000.0)),
                      float(t.get("plat_gc_meio", 500.0)), float(t.get("plat_rodape", 150.0)))
