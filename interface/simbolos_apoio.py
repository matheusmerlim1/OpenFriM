"""Símbolos de apoio na vista 3D, como nos desenhos de estrutura: o "pezinho" embaixo do nó.

- Engaste: bloco curto sobre a chapa de base, com hachura embaixo.
- Rótula (fixo): triângulo (prisma) com a ponta no nó, sobre a chapa hachurada.
- Rolete Z: triângulo sobre dois roletes e a linha de chão hachurada.
- Garfo (U1 U2 U3 R1): triângulo com a forquilha (duas orelhas) que trava a torção.
- Personalizado: uma seta por translação travada, apontando para o nó, e um anel por rotação travada (como as setas
  do Acessório de fixação do SOLIDWORKS).

O símbolo fica abaixo do nó (−Z, sentido da gravidade). simbolo() devolve (superfícies, linhas) para desenhar com
pyvista; tamanho s ≈ altura do símbolo. As superfícies saem sombreadas e com as arestas vivas contornadas.
"""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo.modelador import APOIOS

COR_APOIO = "#1f4e9c"
COR_HACHURA = "#263238"
COR_PREVIA = "#ff6f00"          # prévia no Acessório de fixação (laranja: distingue dos apoios verdes do SAP)
COR_PREVIA_LINHA = "#1b5e20"


def tipo_apoio(r) -> str:
    r = tuple(bool(x) for x in r)
    for k, v in APOIOS.items():
        if v == r:
            return k
    return "Personalizado"


def _juntar(malhas):
    malhas = [m for m in malhas if m is not None and m.n_points]
    if not malhas:
        return None
    out = malhas[0].copy()
    for m in malhas[1:]:
        out = out.merge(m)
    return out


def _caixa(c, lx, ly, lz):
    return pv.Box(bounds=(c[0] - lx / 2, c[0] + lx / 2, c[1] - ly / 2, c[1] + ly / 2, c[2] - lz / 2, c[2] + lz / 2))


def _prisma(p, s, larg=0.9, prof=0.45):
    """Triângulo de altura s com a ponta no nó, extrudado em Y (lê-se como o triângulo dos desenhos)."""
    x, y, z = p
    pts = []
    for dy in (-prof * s / 2, prof * s / 2):
        pts += [(x, y + dy, z), (x - larg * s / 2, y + dy, z - s), (x + larg * s / 2, y + dy, z - s)]
    faces = [3, 0, 1, 2, 3, 3, 5, 4, 4, 0, 3, 4, 1, 4, 1, 4, 5, 2, 4, 2, 5, 3, 0]
    return pv.PolyData(np.array(pts, float), faces=np.array(faces)).triangulate()


def _chao(c, s, larg=1.3, prof=0.75, chapa=True):
    """Chapa fina (topo em z = c[2]) e hachura: traços inclinados sob as bordas."""
    L, P, e = larg * s, prof * s, 0.07 * s
    sup = _caixa(c - [0, 0, e / 2], L, P, e) if chapa else None
    segs = []
    z0 = c[2] - (e if chapa else 0.0)
    dz = -0.2 * s
    for k in range(8):                                       # traços sob as quatro bordas (a chapa tapa os de trás)
        x = c[0] - L / 2 + L * k / 7
        for y in (c[1] - P / 2, c[1] + P / 2):
            a = np.array([x, y, z0])
            segs += [a, a + [-0.15 * s, 0, dz]]
    for k in range(5):
        y = c[1] - P / 2 + P * k / 4
        for x in (c[0] - L / 2, c[0] + L / 2):
            a = np.array([x, y, z0])
            segs += [a, a + [0, -0.12 * s, dz]]
    return sup, pv.line_segments_from_points(np.array(segs, float))


def simbolo(r, p, s):
    """(superfícies, linhas) do apoio de restrições r no ponto p, altura s."""
    p = np.asarray(p, float)
    tipo = tipo_apoio(r)
    if tipo == "Livre":
        return None, None
    if tipo == "Engaste":
        bloco = _caixa(p - [0, 0, 0.3 * s], 0.55 * s, 0.45 * s, 0.6 * s)
        chapa, hach = _chao(p - [0, 0, 0.6 * s], s)
        return _juntar([bloco, chapa]), hach
    if tipo in ("Rótula (fixo)", "Garfo (U1 U2 U3 R1)"):
        sup = [_prisma(p, s)]
        chapa, hach = _chao(p - [0, 0, s], s)
        sup.append(chapa)
        if tipo.startswith("Garfo"):                         # forquilha: duas orelhas dos lados do nó
            for y in (-0.3 * s, 0.3 * s):
                sup.append(_caixa(p + [0, y, 0.05 * s], 0.35 * s, 0.06 * s, 0.6 * s))
        return _juntar(sup), hach
    if tipo == "Rolete Z":
        h, rr = 0.72 * s, 0.13 * s
        sup = [_prisma(p, h, larg=0.9 * s / h if h else 0.9)]
        for x in (-0.22 * s, 0.22 * s):
            sup.append(pv.Cylinder(center=p + [x, 0, -h - rr], direction=(0, 1, 0), radius=rr, height=0.45 * s,
                                   resolution=24))
        chapa, hach = _chao(p - [0, 0, h + 2 * rr], s)
        sup.append(chapa)
        return _juntar(sup), hach
    # personalizado: setas para o nó nas translações travadas, anéis nas rotações
    sup = []
    for k, eixo in enumerate(np.eye(3)):
        if r[k]:
            sup.append(pv.Cone(center=p - eixo * 0.2 * s, direction=eixo, height=0.4 * s, radius=0.14 * s,
                               resolution=20))
            sup.append(pv.Cylinder(center=p - eixo * 0.65 * s, direction=eixo, radius=0.045 * s, height=0.5 * s,
                                   resolution=12))
        if r[3 + k]:
            sup.append(pv.Disc(center=p - eixo * 0.25 * s, inner=0.28 * s, outer=0.36 * s, normal=eixo, c_res=32))
    return _juntar(sup), None


def desenhar(pl, apoios, s, cor=COR_APOIO, hachura=COR_HACHURA, nome=None, opacidade=1.0):
    """apoios = [(r, p)] → atores (superfícies sombreadas + arestas contornadas, e a hachura). Devolve quantos
    símbolos desenhou."""
    sups, lins = [], []
    for r, p in apoios:
        a, b = simbolo(r, p, s)
        sups.append(a)
        lins.append(b)
    sup, lin = _juntar(sups), _juntar(lins)
    if sup is not None:
        sol = sup.compute_normals(split_vertices=True, feature_angle=30.0, auto_orient_normals=False,
                                  consistent_normals=False)
        pl.add_mesh(sol, color=cor, opacity=opacidade, smooth_shading=True, ambient=0.3, diffuse=0.7,
                    specular=0.15, pickable=False, name=nome)
        ed = sup.extract_feature_edges(feature_angle=30.0, boundary_edges=True, non_manifold_edges=False,
                                       manifold_edges=False)
        if ed.n_points:
            lin = _juntar([lin, ed])
    if lin is not None:
        pl.add_mesh(lin, color=hachura, line_width=1.6, pickable=False, name=(nome + "_hachura") if nome else None)
    return sum(a is not None for a in sups)


# ---- estilo SAP2000 (09/dez: "olhe como fica o apoio de fixação, fica mais simples pode deixar assim") --------------
# Só linhas, verde: pirâmide em arame com a ponta no nó (rótula), tronco de pirâmide com X na base (engaste), pirâmide
# sobre dois roletes (rolete), pirâmide com forquilha (garfo), setas/anéis (personalizado).
COR_SAP = "#22b14c"


def _poli(pontos, fechar=False) -> pv.PolyData:
    pts = np.asarray(pontos, float)
    n = len(pts)
    ids = list(range(n)) + ([0] if fechar else [])
    return pv.PolyData(pts, lines=np.r_[len(ids), ids])


def _segs(pares) -> pv.PolyData | None:
    pares = [np.asarray(a, float) for ab in pares for a in ab]
    if not pares:
        return None
    return pv.line_segments_from_points(np.array(pares))


def _base(c, a):
    return [c + [-a, -a, 0], c + [a, -a, 0], c + [a, a, 0], c + [-a, a, 0]]


def _piramide(p, s, a=0.5):
    b = _base(p - [0, 0, s], a * s)
    meios = [(b[k] + b[(k + 1) % 4]) / 2 for k in range(4)]
    return [_poli(b, True), _segs([(p, q) for q in b] + [(p, q) for q in meios])]


def _circulo(c, r, normal=(0, 1, 0), n=24):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    normal = np.asarray(normal, float) / np.linalg.norm(normal)
    u = np.cross(normal, [0, 0, 1.0]) if abs(normal[2]) < 0.9 else np.array([1.0, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    return _poli([c + r * (np.cos(x) * u + np.sin(x) * v) for x in t], True)


def simbolo_linhas(r, p, s) -> pv.PolyData | None:
    """Símbolo do apoio em linhas (estilo SAP2000) no ponto p, altura s."""
    p = np.asarray(p, float)
    tipo = tipo_apoio(r)
    if tipo == "Livre":
        return None
    if tipo == "Engaste":
        topo, b = _base(p, 0.22 * s), _base(p - [0, 0, s], 0.5 * s)
        partes = [_poli(topo, True), _poli(b, True), _segs([(topo[k], b[k]) for k in range(4)] + [(b[0], b[2]),
                                                                                                    (b[1], b[3])])]
    elif tipo in ("Rótula (fixo)", "Garfo (U1 U2 U3 R1)"):
        partes = _piramide(p, s)
        if tipo.startswith("Garfo"):
            partes.append(_segs([(p + [0, y, -0.2 * s], p + [0, y, 0.45 * s]) for y in (-0.3 * s, 0.3 * s)]
                                + [(p + [0, -0.3 * s, -0.2 * s], p + [0, 0.3 * s, -0.2 * s])]))
    elif tipo == "Rolete Z":
        h, rr = 0.75 * s, 0.12 * s
        partes = _piramide(p, h) + [_circulo(p + [x, 0, -h - rr], rr) for x in (-0.25 * s, 0.25 * s)]
        partes.append(_segs([(p + [-0.55 * s, 0, -h - 2 * rr], p + [0.55 * s, 0, -h - 2 * rr])]))
    else:                                                    # personalizado: seta por translação, anel por rotação
        partes = []
        for k, eixo in enumerate(np.eye(3)):
            if r[k]:
                cauda, ponta = p - eixo * 0.9 * s, p - eixo * 0.08 * s
                lado = np.eye(3)[(k + 1) % 3] * 0.12 * s
                partes.append(_segs([(cauda, ponta), (ponta, ponta - eixo * 0.25 * s + lado),
                                     (ponta, ponta - eixo * 0.25 * s - lado)]))
            if r[3 + k]:
                partes.append(_circulo(p - eixo * 0.3 * s, 0.3 * s, eixo))
    return _juntar(partes)


def simbolos_linhas(apoios, s) -> tuple[pv.PolyData | None, int]:
    """Todos os símbolos [(r, p)] numa malha só: cada tipo de apoio é montado uma vez na origem e transladado (o
    símbolo só depende do nó pela translação) — 544 apoios levavam ~1 s com um merge por símbolo (17/dez). Os pontos
    (base + p, o mesmo número do translate) e as linhas (índices + deslocamento) vão direto para uma PolyData, na
    ordem do pv.merge de antes, sem um translate e um merge por apoio (rodada 9: ~0,15 → 0,02 s no modelo grande).
    Devolve (malha, quantos símbolos)."""
    base: dict[tuple, tuple | None] = {}
    pts, lns, n0 = [], [], 0
    for r, p in apoios:
        ch = tuple(bool(x) for x in r)
        if ch not in base:
            b = simbolo_linhas(ch, (0.0, 0.0, 0.0), s)
            if b is None or not b.n_points:
                base[ch] = None
            else:
                ln = np.asarray(b.lines, dtype=np.int64)
                ind = np.ones(len(ln), bool)                 # posições de índice (não as contagens) no vetor lines
                k = 0
                while k < len(ln):
                    ind[k] = False
                    k += int(ln[k]) + 1
                base[ch] = (np.asarray(b.points, float), ln, ind)
        bb = base[ch]
        if bb is None:
            continue
        P, ln, ind = bb
        pts.append(P + np.asarray(p, float))
        lns.append(np.where(ind, ln + n0, ln))
        n0 += len(P)
    if not pts:
        return None, 0
    return pv.PolyData(np.concatenate(pts), lines=np.concatenate(lns)), len(pts)


def desenhar_sap(pl, apoios, s, cor=COR_SAP, nome=None, largura=1.6) -> int:
    """apoios = [(r, p)] em linhas verdes num ator só; devolve quantos símbolos desenhou."""
    todas, n = simbolos_linhas(apoios, s)
    if todas is not None:
        pl.add_mesh(todas, color=cor, line_width=largura, pickable=False, name=nome)
    return n
