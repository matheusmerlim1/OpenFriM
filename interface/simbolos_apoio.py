"""Símbolos de apoio na vista 3D, como nos desenhos de estrutura: o "pezinho" embaixo do nó.

- Engaste: chapa de base com hachura embaixo.
- Rótula (fixo): triângulo (pirâmide) com a ponta no nó, sobre a base hachurada.
- Rolete Z: triângulo sobre roletes (cilindros) e linha de base.
- Garfo (U1 U2 U3 R1): triângulo com a forquilha (duas orelhas) que trava a torção.
- Personalizado: uma seta por translação travada, apontando para o nó, e um anel por rotação travada (como as setas
  do Acessório de fixação do SOLIDWORKS).

O símbolo fica abaixo do nó (−Z, sentido da gravidade). simbolo() devolve (superfícies, linhas) para desenhar com
pyvista; tamanho s ≈ altura do símbolo.
"""
from __future__ import annotations

import numpy as np
import pyvista as pv

from nucleo.modelador import APOIOS

COR_APOIO = "#1f4e9c"
COR_HACHURA = "#263238"
COR_PREVIA = "#2e7d32"          # prévia no Acessório de fixação (verde, como no SOLIDWORKS)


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


def _base_hachurada(c, s, larg=1.5):
    """Chapa de base no plano z = c[2] (topo da chapa) + hachura de traços inclinados embaixo."""
    L, e = larg * s, 0.12 * s
    chapa = pv.Cube(center=c - [0, 0, e / 2], x_length=L, y_length=L, z_length=e)
    segs = []
    n = 6
    for k in range(n + 1):
        x = -L / 2 + L * k / n
        for y in (-L / 2, L / 2):                            # hachura nas duas faces visíveis (frente e trás)
            a = c + [x, y, -e]
            segs += [a, a + [-0.25 * s, 0, -0.25 * s]]
        for x2 in (-L / 2, L / 2):
            a = c + [x2, -L / 2 + L * k / n, -e]
            segs += [a, a + [0, -0.25 * s, -0.25 * s]]
    return chapa, pv.line_segments_from_points(np.array(segs, float))


def _piramide(p, s):
    """Pirâmide de base quadrada com a ponta no nó e altura s."""
    return pv.Cone(center=p - [0, 0, s / 2], direction=(0, 0, 1), height=s, radius=0.55 * s, resolution=4,
                   capping=True)


def simbolo(r, p, s):
    """(superfícies, linhas) do apoio de restrições r no ponto p, altura s."""
    p = np.asarray(p, float)
    tipo = tipo_apoio(r)
    if tipo == "Livre":
        return None, None
    if tipo == "Engaste":
        bloco = pv.Cube(center=p - [0, 0, 0.3 * s], x_length=0.7 * s, y_length=0.7 * s, z_length=0.6 * s)
        chapa2, hach2 = _base_hachurada(p - [0, 0, 0.6 * s], s, larg=1.5)
        return _juntar([bloco, chapa2]), hach2
    if tipo in ("Rótula (fixo)", "Garfo (U1 U2 U3 R1)"):
        sup = [_piramide(p, s)]
        chapa, hach = _base_hachurada(p - [0, 0, s], s)
        sup.append(chapa)
        if tipo.startswith("Garfo"):                         # forquilha: duas orelhas dos lados do nó
            for y in (-0.35 * s, 0.35 * s):
                sup.append(pv.Cube(center=p + [0, y, 0.1 * s], x_length=0.5 * s, y_length=0.08 * s,
                                   z_length=0.7 * s))
        return _juntar(sup), hach
    if tipo == "Rolete Z":
        h = 0.75 * s
        sup = [_piramide(p, h)]
        rr = 0.12 * s
        for x in (-0.35 * s, 0.0, 0.35 * s):
            sup.append(pv.Cylinder(center=p + [x, 0, -h - rr], direction=(0, 1, 0), radius=rr, height=1.1 * s,
                                   resolution=16))
        base = pv.Cube(center=p - [0, 0, h + 2 * rr + 0.03 * s], x_length=1.5 * s, y_length=1.5 * s,
                       z_length=0.06 * s)
        sup.append(base)
        return _juntar(sup), None
    # personalizado: setas para o nó nas translações travadas, anéis nas rotações
    sup = []
    for k, eixo in enumerate(np.eye(3)):
        if r[k]:
            sup.append(pv.Cone(center=p - eixo * 0.45 * s, direction=eixo, height=0.5 * s, radius=0.16 * s,
                               resolution=16))
            sup.append(pv.Cylinder(center=p - eixo * 0.95 * s, direction=eixo, radius=0.05 * s, height=0.5 * s,
                                   resolution=12))
        if r[3 + k]:
            sup.append(pv.Disc(center=p - eixo * 0.25 * s, inner=0.28 * s, outer=0.36 * s, normal=eixo, c_res=32))
    return _juntar(sup), None


def desenhar(pl, apoios, s, cor=COR_APOIO, hachura=COR_HACHURA, nome=None, opacidade=1.0):
    """apoios = [(r, p)] → atores (superfícies juntas e linhas da hachura). Devolve quantos símbolos desenhou."""
    sups, lins = [], []
    for r, p in apoios:
        a, b = simbolo(r, p, s)
        sups.append(a)
        lins.append(b)
    sup, lin = _juntar(sups), _juntar(lins)
    if sup is not None:
        pl.add_mesh(sup, color=cor, opacity=opacidade, smooth_shading=False, pickable=False, name=nome)
    if lin is not None:
        pl.add_mesh(lin, color=hachura, line_width=1.5, pickable=False, name=(nome + "_hachura") if nome else None)
    return sum(a is not None for a in sups)
