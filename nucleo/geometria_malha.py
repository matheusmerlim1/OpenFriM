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
    elem = np.array([[b.ni - 1, b.nj - 1] for b in mod.barras], int).reshape(-1, 2)   # (0, 2) sem barras (r54:
    #                                                         modelo todo em CASCAS — a deformada caía no hstack)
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


MAX_MALHAS = 4                  # geometrias guardadas por malha (molde) — as combinações do mesmo molde dividem


def _da_malha(proj, combo: str, mapa: dict, juntas: tuple) -> dict:
    """_calcular, dividido entre as combinações da MESMA malha (rodada 6 de tempo, 23/dez): na malha leve
    (nucleo.sap.malha_leve) todas as combinações de um molde têm o mesmo Modelo de geometria e os mesmos dicts
    barras/juntas do mapa (cópia rasa do mapa do molde) — a conta dava o mesmo resultado em cada troca de combinação
    (~0,2 s no andaime de 17 mil barras). Vale só com os mesmos OBJETOS (identidade) e a mesma origem e juntas."""
    import weakref
    mod = proj.malha_geo(combo)
    ch = (mapa.get("barras"), mapa.get("juntas"), tuple(mapa.get("origem") or ()), juntas)
    lista = proj.__dict__.setdefault("_geometrias_malha", [])
    for ref, c, g in lista:
        if ref() is mod and c[0] is ch[0] and c[1] is ch[1] and c[2:] == ch[2:]:
            return g
    g = _calcular(proj, combo)
    # o Modelo por referência fraca (não segura a malha velha na memória); os dicts do mapa ficam presos — a
    # identidade deles não se repete enquanto a entrada existir
    lista.append((weakref.ref(mod), ch, g))
    del lista[:-MAX_MALHAS]
    return g


def geometria(proj, combo: str) -> dict:
    """Projeto.geometria(combo), guardada (ver o cabeçalho)."""
    mapa = proj.mapa(combo)
    juntas = tuple(proj.sap.juntas)
    guard = proj.__dict__.setdefault("_geometrias", {})
    g = guard.get(combo)
    if g is None or g[0] is not mapa or g[1] != juntas:
        g = guard[combo] = (mapa, juntas, _da_malha(proj, combo, mapa, juntas))   # o mapa fica preso
    return _copia(g[2])
