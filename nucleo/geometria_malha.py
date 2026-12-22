"""Geometria da malha de cálculo de uma combinação (Projeto.geometria): nós no sistema do SAP2000, elementos, barra
SAP de cada elemento, seção, apoios e nó da malha de cada junta. Rodada 4 de tempo (22/dez): a conta (laços Python
por nó e por elemento, ~0,1 s no andaime de 7 755 barras) era refeita várias vezes por desenho; agora fica guardada
por combinação enquanto a malha (o mesmo objeto mapa do Projeto) e as juntas do modelo forem as mesmas, e cada
chamada recebe CÓPIAS (quem chama pode mexer no que recebe, como antes)."""
from __future__ import annotations

import numpy as np


def _calcular(proj, combo: str) -> dict:
    mod, mapa = proj.malha_geo(combo), proj.mapa(combo)
    pts = proj.para_sap(combo, np.array([[n.x, n.y, n.z] for n in mod.nos]))
    elem = np.array([[b.ni - 1, b.nj - 1] for b in mod.barras], int)
    barra_de = np.zeros(len(mod.barras), int)
    for f, info in mapa["barras"].items():
        for e in info["elementos"]:
            barra_de[e - 1] = f
    secao = [mod.secoes[b.secao - 1].nome for b in mod.barras]
    apoios = [k for k, n in enumerate(mod.nos) if any(n.restricao)]
    return {"pontos": pts, "elementos": elem, "barra": barra_de, "secao": secao, "apoios": apoios,
            "juntas": {j: mapa["juntas"][j] - 1 for j in proj.sap.juntas}}


def _copia(g: dict) -> dict:
    return {"pontos": g["pontos"].copy(), "elementos": g["elementos"].copy(), "barra": g["barra"].copy(),
            "secao": list(g["secao"]), "apoios": list(g["apoios"]), "juntas": dict(g["juntas"])}


def geometria(proj, combo: str) -> dict:
    """Projeto.geometria(combo), guardada (ver o cabeçalho)."""
    mapa = proj.mapa(combo)
    juntas = tuple(proj.sap.juntas)
    guard = proj.__dict__.setdefault("_geometrias", {})
    g = guard.get(combo)
    if g is None or g[0] is not mapa or g[1] != juntas:
        g = guard[combo] = (mapa, juntas, _calcular(proj, combo))   # o mapa fica preso: a identidade não se repete
    return _copia(g[2])
