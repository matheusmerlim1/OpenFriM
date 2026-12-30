"""Conferências das chamadas e dos textos do detalhe (rodada 8b, 29/dez — coordenador, nos recortes ampliados: "Item 1"
do CT D/G atravessando o tubo e o nó, seta do "Item 43" na ponta do arco 54,5°, "156" do basket E sobre o círculo):

- chamada_cruza_peca: a chamada do "Item N" cruza a aresta de outra peça ou passa por um nó, havendo rota livre da
  peça até a coluna do rótulo (a peça toda dentro de outra — tubo de topo no montante — ou cercada por outras do
  lado da coluna fica de fora);
- seta_perto: a seta do rótulo a menos de 3 mm de um nó, de um canto (aresta de uma peça encontrando a de outra ou a
  perna de um ângulo ou o eixo de outra peça), do arco/setas/texto de um ângulo ou de outra seta, ou em cima da
  aresta de outra peça — só os rótulos de peças (barras) da vista;
- texto_sobre_linha: texto de cota, de ângulo ou de EL em cima (ou encostado, < FOLGA mm) de uma linha da vista —
  aresta, linha de centro, borda do bloco — ou do círculo do detalhe.
conferir(des) junta as três: [texto] (vazio = ok)."""
from __future__ import annotations

import math

import numpy as np

from nucleo.detalhe import chamada_livre as CL, chamada_livrar as CLV

FOLGA = 0.3                 # mm: texto a menos disto da linha "encosta"
TIPOS_TEXTO = ("h", "v", "dang", "del")


def _detalhes(des):
    from nucleo.detalhe.conferir_detalhe import _detalhes as D
    yield from D(des)


def _nome(fo, v) -> str:
    return f"folha {fo.numero} {v.titulo}"


def ang_linhas(v) -> np.ndarray:
    """Arco, setas e caixa do texto dos ângulos da vista (sem a perna que sai do vértice)."""
    from nucleo.detalhe.conferir_textos import _prims, _segs, _caixas
    out = []
    for c in v.cotas:
        if c["tipo"] != "dang" or c.get("oculta"):
            continue
        o = c["pts"][0]
        ps = [p for p in _prims(v, c) if not (p[0] == "l" and math.hypot(p[1] - o[0], p[2] - o[1]) < 1e-6)]
        out += [tuple(map(tuple, s)) for s in _segs([p for p in ps if p[0] != "t"])]
        for r in _caixas(ps):
            out += [((r.x, r.y), (r.x2, r.y)), ((r.x2, r.y), (r.x2, r.y2)), ((r.x2, r.y2), (r.x, r.y2)),
                    ((r.x, r.y2), (r.x, r.y))]
    return np.asarray(out, float).reshape(-1, 2, 2)


def _ang_setas(v) -> list:
    from nucleo.detalhe.conferir_textos import _prims
    return [tuple(p[1][0]) for c in v.cotas if c["tipo"] == "dang" and not c.get("oculta")
            for p in _prims(v, c) if p[0] == "p"]


def chamada_cruza_peca(des) -> list[str]:
    """Só quando há rota livre da peça até a coluna do rótulo (a qualquer altura dela)."""
    out = []
    for fo, v in _detalhes(des):
        rots = [c for c in v.cotas if c["tipo"] == "drot" and not c.get("oculta") and c.get("pos") is not None
                and c.get("barra") in v.geo.barras]
        if not rots:
            continue
        X = CLV._Ctx(v, rots, [c for c in v.cotas if c["tipo"] == "dsolda" and not c.get("oculta")], None)
        for c in rots:
            if CL.cruza_pecas(v, c, c["ponta"], c["pos"]) and X.livre(c):
                out.append(f"{_nome(fo, v)}: chamada de {str(c['texto'])[:24]!r} cruza outra peça ou o nó")
    return out


def seta_perto(des, tol: float = CL.PERTO) -> list[str]:
    out = []
    for fo, v in _detalhes(des):
        rots = [c for c in v.cotas if c["tipo"] == "drot" and not c.get("oculta")]
        sols = [c for c in v.cotas if c["tipo"] == "dsolda" and not c.get("oculta")]
        base = (CL.nos(v), np.concatenate([CL.cantos(v), CL.cantos_pernas(v, v.cotas)]))
        A = ang_linhas(v)
        for c in rots:
            if c.get("barra") not in v.geo.barras:       # placa, chumbador, bloco (desenho da base): outro módulo
                continue
            pts, _s = CL.perigos(v, c, rots, sols, base)
            pts = np.concatenate([pts, np.asarray(_ang_setas(v), float).reshape(-1, 2)])
            O = CL.outras(v, c.get("barra"))                 # nem em cima da aresta de outra peça (ambíguo)
            if CL.perto(c["ponta"], (pts, A), tol) or (c.get("barra") in v.geo.barras and len(O)
                                                        and CL.dist_segs(c["ponta"], O).min() < 0.3):
                out.append(f"{_nome(fo, v)}: seta de {str(c['texto'])[:24]!r} a menos de {tol:g} mm de nó, canto, "
                           f"ângulo ou outra seta")
    return out


def circulo(v, n: int = 96) -> np.ndarray:
    """O círculo do detalhe como segmentos (papel, relativo ao centro)."""
    R = getattr(v, "circulo", None)
    if not R:
        return np.zeros((0, 2, 2))
    r = float(R) / v.escala
    t = np.linspace(0.0, 2 * math.pi, n + 1)
    p = np.stack([r * np.cos(t), r * np.sin(t)], axis=1)
    return np.stack([p[:-1], p[1:]], axis=1)


def linhas_vista(v) -> np.ndarray:
    """Linhas da vista em que texto nenhum pode ficar: peças, linhas de centro, blocos e o círculo do detalhe."""
    from nucleo.detalhe.detalhe_lugar import segs_geo
    return np.concatenate([segs_geo(v) if getattr(v, "geo", None) is not None else np.zeros((0, 2, 2)), circulo(v)])


def textos_sobre(v, c, L, folga: float = FOLGA) -> bool:
    """Algum texto da anotação c (cota, ângulo, EL) em cima de uma das linhas L (ou a menos de folga mm)."""
    from nucleo.detalhe.conferir_textos import _prims, _caixas
    from nucleo.detalhe.detalhe_lugar import ret_segs
    from nucleo.detalhe.formatos import Ret
    return any(ret_segs(Ret(r.x - folga, r.y - folga, r.w + 2 * folga, r.h + 2 * folga), L)
               for r in _caixas(_prims(v, c)))


def texto_sobre_linha(des) -> list[str]:
    out = []
    for fo, v in _detalhes(des):
        L = linhas_vista(v)
        for c in v.cotas:
            if c["tipo"] in TIPOS_TEXTO and not c.get("oculta") and not c.get("usuario") and textos_sobre(v, c, L):
                out.append(f"{_nome(fo, v)}: texto {str(c.get('texto'))[:16]!r} ({c['tipo']}) sobre uma linha")
    return out


def conferir(des) -> list[str]:
    return chamada_cruza_peca(des) + seta_perto(des) + texto_sobre_linha(des)
