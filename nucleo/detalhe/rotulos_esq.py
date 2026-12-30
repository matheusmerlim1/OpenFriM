"""Rótulos à esquerda do detalhe (rodada 8, 29/dez — "Item 1 cruza os dois tubos verticais e o nó").

A coluna de rótulos fica à direita do círculo; a peça que só se alcança pela esquerda (o tubo horizontal à esquerda
do montante: da direita a chamada atravessa o montante) ganha o rótulo numa coluna à ESQUERDA, além das cotas
desse lado. A chamada chega na peça pelo lado livre, sem cruzar outra peça, outra chamada nem as linhas das cotas.

precisa(geo, centro, R): a vista tem peça assim (decidido antes de empacotar a folha: ligacoes._pad abre o espaço
da esquerda); para_esquerda(v, rots, sols, ocup, linhas): no fim do lugar dos rótulos (detalhe_auto.anotar), leva
para a esquerda cada rótulo cuja chamada ainda cruza outra peça, se lá ela fica livre."""
from __future__ import annotations

import numpy as np

from nucleo.detalhe import detalhe_lugar as DL

ESQ_X = 8.0            # mm do papel além do círculo (ou da cota mais à esquerda)
OMBRO_TXT = 5.0        # do ponto da chamada ao fim do texto (chamadas.OMBRO + 1)
MEIO = DL.MEIO
TOL_ARESTA = 0.01      # fração do raio do círculo: ponto da peça tão perto da aresta de outra está nela


def _pontos(geo, k, c, R) -> list:
    """Pontos das arestas da barra k no MEIO do eixo, dentro de 0,9 R do centro c (mm do modelo)."""
    cont = np.asarray(geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(geo.dono, int)
    a, b = np.asarray(geo.eixos[k], float)
    d = b - a
    L2 = float(d @ d)
    if L2 < 1e-6 or len(dono) != len(cont):
        return []
    out = []
    for p, q in cont[dono == k]:
        if float(np.hypot(*(q - p))) < 0.5 * np.sqrt(L2):
            continue
        for u in np.linspace(0.0, 1.0, 11):
            x = p + u * (q - p)
            t = float((x - a) @ d / L2)
            if MEIO[0] <= t <= MEIO[1] and float(np.hypot(*(x - c))) < 0.9 * R:
                out.append(x)
    return out


def precisa(geo, centro, R: float) -> bool:
    """Alguma peça da vista só se alcança, na horizontal, pela esquerda (da direita cruza outra peça)."""
    cont = np.asarray(geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(geo.dono, int)
    if len(dono) != len(cont):
        return False
    c = np.asarray(centro, float)
    from nucleo.detalhe.chamada_livre import dist_segs
    for k in range(len(geo.barras)):
        O = cont[dono != k]
        # 30/dez (basket E): o ponto na aresta de outra peça (a diagonal toca o banzo) "passava" rente a ela
        ps = [p for p in _pontos(geo, k, c, R) if not len(O) or dist_segs(p, O).min() > TOL_ARESTA * R]
        if not ps or any(not DL.cruzamentos(p, (c[0] + R, p[1]), O).any() for p in ps):
            continue
        if any(not DL.cruzamentos(p, (c[0] - R, p[1]), O).any() for p in ps):
            return True
    return False


def _caixas(x, y, texto) -> list:
    return [DL.caixa_texto(x - OMBRO_TXT, y + 1.0 - k * DL.ESP_LINHA, t, "db", 2.5)
            for k, t in enumerate(str(texto).split("\n"))]


def _contorno_outras(v, f) -> np.ndarray:
    c = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
    dono = np.asarray(v.geo.dono, int)
    k = list(v.geo.barras).index(f)
    return (c[dono != k] - [v.cx, v.cy]) / v.escala if len(dono) == len(c) else np.zeros((0, 2, 2))


def para_esquerda(v, rots: list, sols: list, ocup: list, linhas=()) -> None:
    """Rótulo com chamada que cruza outra peça → coluna da esquerda, onde a chamada fica livre (v.rot_esq)."""
    from nucleo.detalhe.detalhe_rota import rasante, sobre_linha
    from nucleo.detalhe.chamada_livre import cascos, por_dentro
    if not getattr(v, "rot_esq", False):
        return
    rp = float(getattr(v, "circulo", None) or 0.0) / v.escala
    if rp <= 0:
        return
    S = DL.segs_geo(v)
    esq = [r.x for r in ocup if r.x2 < -rp + 1.0]
    x = min([-rp - ESQ_X] + [e - 3.0 for e in esq])
    L = np.asarray([tuple(map(tuple, s)) for s in linhas], float).reshape(-1, 2, 2)
    for c in rots:
        f = c.get("barra")
        if f not in v.geo.barras or c.get("pos") is None:
            continue
        O = _contorno_outras(v, f)
        Q = cascos(v, f)
        if not DL.cruzamentos(c["ponta"], c["pos"], O).any():
            continue
        ch = [(tuple(o["ponta"]), tuple(o["pos"])) for o in rots + sols if o is not c and o.get("pos") is not None]
        ch += [(tuple(p), tuple(o["pos"])) for o in sols for p in o.get("pontas2") or ()]
        txt = [r for o in rots if o is not c and o.get("pos") is not None and o["pos"][0] < 0
               for r in _caixas(o["pos"][0], o["pos"][1], o["texto"])]
        melhor = None
        for p, dm in DL._pontos_barra(v, f, rp):
            for y in np.arange(rp - 2.0, -rp + 2.0, -DL.ESP_ROT / 2):
                if DL.cruzamentos(p, (x, y), O).any() or por_dentro(p, (x, y), Q):   # nem por dentro (8b, K)
                    continue
                bx = _caixas(x, y, c["texto"])
                if any(b.cruza(r, 0.3) for b in bx for r in ocup + txt):
                    continue
                n = int(DL.cruzamentos(p, (x, y), ch).sum()) if ch else 0
                n += int(DL.cruzamentos(p, (x, y), L).sum()) if len(L) else 0
                n += sum(DL.seg_ret(p, (x, y), r) for r in ocup)            # nem sobre símbolo/texto
                ruim = sobre_linha(p, (x, y), S) + rasante(p, (x, y), S)
                chave = (n, ruim, round(dm, 2), abs(y - p[1]))
                if melhor is None or chave < melhor[0]:
                    melhor = (chave, p, float(y))
        if melhor is None or melhor[0][0]:
            continue
        c["ponta"], c["pos"] = tuple(melhor[1]), (x, melhor[2])
        ocup += _caixas(x, melhor[2], c["texto"])
