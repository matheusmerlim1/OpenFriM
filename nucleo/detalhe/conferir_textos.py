"""Conferências de texto das vistas de detalhe (29/dez, usuário: "algumas cotas estão soltas"; coordenador: marca
do corte A sobre o símbolo de solda "TÍP. 5", cotas 100/35/67 amontoadas sobre as peças no detalhe K):

- cota_solta: número sozinho (sem setas) numa anotação que não é cota, solda nem tabela; cota h/v do detalhe sem
  as 2 setas, sem as 2 linhas de extensão ou sem o ponto medido (pa/pb: a extensão sai da peça); texto de cota
  sobre a linha de uma peça; a mesma cota repetida no detalhe;
- texto_sobre_texto: dentro do detalhe, texto (ou símbolo de solda, marca de corte) de uma anotação por cima do
  texto de outra.
- texto_minimo: altura de texto de anotação abaixo do mínimo do formato (2,0 mm).
- chamada_na_peca: a chamada do "Item N" termina na aresta da peça que nomeia (pela barra).
- chamada_sobre_linha: chamada (rótulo, solda) correndo por cima de uma aresta ou eixo (> 4 mm a < 0,3 mm).
- seta_sobre_seta: a seta do rótulo termina na ponta da seta de uma solda ou de um ângulo (< 1,5 mm).
- linha_sobre_texto: linha/seta de uma anotação (cota, chamada) passando pelo texto ou símbolo de solda de outra;
  texto do ângulo sobre a linha de uma peça.
conferir(des) junta tudo: [texto] (vazio = ok)."""
from __future__ import annotations

import re

import numpy as np

SEM_NUMERO = ("dsolda", "dtab", "dmarca", "dang", "h", "v", "el", "del")
NUMERO = re.compile(r"^\s*[\d.,]+\s*$")
FOLGA = 0.3                   # mm: toque de borda não conta


def _detalhes(des):
    from nucleo.detalhe.conferir_detalhe import _detalhes as D
    yield from D(des)


def _prims(v, c) -> list:
    from nucleo.detalhe.primitivas import prims_cota
    hw, hh = v.meia
    return prims_cota(c, hw, hh, v.escala, v.cx, v.cy)


def _caixas(ps) -> list:
    from nucleo.detalhe.ocupacao import caixa_texto
    return [caixa_texto(p[1], p[2], p[3], p[4], p[5], p[6] if len(p) > 6 else 0.0) for p in ps
            if p[0] == "t" and str(p[4]).strip()]


def _pecas(v) -> np.ndarray:
    """Linhas das peças (contorno) no papel relativo ao centro."""
    c = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
    return (c - [v.cx, v.cy]) / v.escala if len(c) else np.zeros((0, 2, 2))


def cota_solta(des) -> list[str]:
    from nucleo.detalhe import detalhe_lugar as DL
    out = []
    for fo, v in _detalhes(des):
        S = _pecas(v)
        vistas = set()
        for c in v.cotas:
            if c.get("oculta") or c.get("usuario"):
                continue
            ps = _prims(v, c)
            nome = f"folha {fo.numero} {v.titulo}"
            if c["tipo"] in ("h", "v"):
                n_seta = sum(1 for p in ps if p[0] == "p")
                n_lin = sum(1 for p in ps if p[0] == "l")
                if n_seta < 2 or n_lin < 3 or "pa" not in c or "pb" not in c:
                    out.append(f"{nome}: cota {c['texto']!r} sem setas/extensões até a peça")
                chave = (c["tipo"], round(float(c["a"]), 0), round(float(c["b"]), 0), str(c["texto"]))
                if chave in vistas:
                    out.append(f"{nome}: cota {c['texto']!r} repetida")
                vistas.add(chave)
                if any(DL.ret_segs(r, S) for r in _caixas(ps)):
                    out.append(f"{nome}: texto da cota {c['texto']!r} sobre a linha de uma peça")
            elif c["tipo"] not in SEM_NUMERO and not any(p[0] == "p" for p in ps):
                soltos = [p[4] for p in ps if p[0] == "t" and NUMERO.match(str(p[4]))]
                if soltos:
                    out.append(f"{nome}: número solto {soltos[0]!r} ({c['tipo']}) sem linha de cota")
    return out


def _caixas_anotacao(v, c) -> list:
    """Retângulos que a anotação ocupa: os textos; a solda inteira (símbolo + texto, sem a seta)."""
    from nucleo.detalhe import ocupacao as OC
    ps = _prims(v, c)
    if c["tipo"] == "dsolda":
        r = OC.caixa([p for p in ps if p[0] != "p" and not (p[0] == "l" and _toca(p, c.get("ponta")))])
        return [r] if r is not None else []
    return _caixas(ps)


def _toca(p, ponta) -> bool:
    if ponta is None:
        return False
    return min(np.hypot(p[1] - ponta[0], p[2] - ponta[1]), np.hypot(p[3] - ponta[0], p[4] - ponta[1])) < 0.5


def texto_sobre_texto(des) -> list[str]:
    out = []
    for fo, v in _detalhes(des):
        cs = [(c, _caixas_anotacao(v, c)) for c in v.cotas if not c.get("oculta")]
        for i, (a, ra) in enumerate(cs):
            for b, rb in cs[i + 1:]:
                if any(x.cruza(y, -FOLGA) for x in ra for y in rb):
                    out.append(f"folha {fo.numero} {v.titulo}: {a['tipo']} {str(a.get('texto'))[:20]!r} sobre "
                               f"{b['tipo']} {str(b.get('texto'))[:20]!r}")
    return out


H_MIN: dict = {}            # mm do papel por formato ("A1": …) quando um pedir mais; os demais: H_MIN_PADRAO
H_MIN_PADRAO = 2.0          # tabelas da lista e cotas já usam 2,0–2,5 mm em todos os formatos


def texto_minimo(des) -> list[str]:
    """Texto de anotação (vistas, cotas, notas, tabelas) mais baixo que o mínimo do formato; o carimbo tem os rótulos
    dos campos pequenos por norma e fica de fora (29/dez, coordenador: nomes dos níveis bem menores que o EL)."""
    from nucleo.detalhe import primitivas as P
    out = []
    for k, fo in enumerate(des.folhas):
        hm = H_MIN.get(str(fo.formato).upper()[:2], H_MIN_PADRAO)
        for g in P.grupos(des, k):
            if g.camada == "CARIMBO":
                continue
            for p in g.prims:
                if p[0] == "t" and str(p[4]).strip() and float(p[3]) < hm - 1e-6:
                    out.append(f"folha {fo.numero}: texto {str(p[4])[:20]!r} com {float(p[3]):g} mm < {hm:g} mm")
    return out


TOL_PECA = 0.3              # mm do papel: a ponta da chamada fica na aresta da peça


def _dist_segs(p, S) -> float:
    p = np.asarray(p, float)
    a, b = S[:, 0], S[:, 1]
    d = b - a
    L2 = np.maximum((d * d).sum(1), 1e-12)
    t = np.clip(((p - a) * d).sum(1) / L2, 0.0, 1.0)
    return float(np.hypot(*(a + t[:, None] * d - p).T).min())


def _segs(ps) -> np.ndarray:
    """Linhas e setas (contorno do triângulo) das primitivas, (n, 2, 2)."""
    out = [((p[1], p[2]), (p[3], p[4])) for p in ps if p[0] == "l"]
    for p in ps:
        if p[0] == "p":
            q = [tuple(x) for x in p[1]] if len(p) > 1 and hasattr(p[1], "__len__") and len(p[1]) > 2 else []
            out += [(q[k], q[(k + 1) % len(q)]) for k in range(len(q))]
        elif p[0] == "ls":
            out += [tuple(map(tuple, s)) for s in np.asarray(p[1], float).reshape(-1, 2, 2)]
    return np.asarray(out, float).reshape(-1, 2, 2)


def linha_sobre_texto(des) -> list[str]:
    """Linha ou seta de uma anotação passando pelo texto/símbolo de outra (29/dez: no detalhe F a seta da cota "25"
    sobre o "3" da solda); o texto do ângulo sobre a linha de uma peça ("48,7°" na aresta do tubo)."""
    from nucleo.detalhe import detalhe_lugar as DL
    from nucleo.detalhe.formatos import Ret
    out = []
    for fo, v in _detalhes(des):
        cs = [c for c in v.cotas if not c.get("oculta")]
        cx = {id(c): [Ret(r.x + FOLGA, r.y + FOLGA, r.w - 2 * FOLGA, r.h - 2 * FOLGA)
                      for r in _caixas_anotacao(v, c) if r.w > 2 * FOLGA and r.h > 2 * FOLGA] for c in cs}
        sg = {id(c): _segs(_prims(v, c)) for c in cs}
        S = _pecas(v)
        for a in cs:
            if a["tipo"] == "dang" and any(DL.ret_segs(r, S) for r in cx[id(a)]):
                out.append(f"folha {fo.numero} {v.titulo}: ângulo {str(a.get('texto'))!r} sobre a linha de uma peça")
            for b in cs:
                if a is not b and any(DL.ret_segs(r, sg[id(a)]) for r in cx[id(b)]):
                    out.append(f"folha {fo.numero} {v.titulo}: linha de {a['tipo']} {str(a.get('texto'))[:16]!r} "
                               f"sobre {b['tipo']} {str(b.get('texto'))[:16]!r}")
    return out


def seta_sobre_seta(des, tol: float = 1.5) -> list[str]:
    """Duas setas no mesmo ponto (29/dez, detalhe J: "Item 44" e a seta da solda no mesmo canto) — ambíguo."""
    out = []
    for fo, v in _detalhes(des):
        hw, hh = v.meia
        pontas = [tuple(x) for c in v.cotas if c["tipo"] == "dsolda" and not c.get("oculta")
                  for x in [c["ponta"]] + list(c.get("pontas2") or ())]
        pontas += [tuple(p[1][0]) for c in v.cotas if c["tipo"] == "dang" and not c.get("oculta")
                   for p in _prims(v, c) if p[0] == "p"]
        for c in v.cotas:
            if c["tipo"] == "drot" and not c.get("oculta") and any(
                    float(np.hypot(c["ponta"][0] - q[0], c["ponta"][1] - q[1])) < tol for q in pontas):
                out.append(f"folha {fo.numero} {v.titulo}: seta de {str(c['texto'])[:24]!r} sobre outra seta")
        ls = [(c, np.asarray(c["ponta"], float), np.asarray(c["pos"], float)) for c in v.cotas
              if c["tipo"] in ("drot", "dsolda") and not c.get("oculta") and c.get("pos") is not None]
        for c, p, _q in ls:                       # a seta na linha de outra chamada (29/dez, detalhe G: "Item 1")
            if c["tipo"] == "drot" and any(o is not c and na_chamada(p, a, b) for o, a, b in ls):
                out.append(f"folha {fo.numero} {v.titulo}: seta de {str(c['texto'])[:24]!r} sobre outra chamada")
    return out


def na_chamada(p, a, b, tol: float = 0.8) -> bool:
    """A ponta p fica sobre a chamada a→b (longe da ponta a dela, onde as setas da mesma junta se encontram)."""
    from nucleo.detalhe.detalhe_lugar import _dist
    p, a, b = (np.asarray(x, float) for x in (p, a, b))
    return _dist(p, a, b) < tol and float(np.hypot(*(p - a))) > tol


def chamada_sobre_linha(des) -> list[str]:
    """Chamada que corre por cima de uma linha da peça (29/dez: no detalhe D o "Item 1" ia pela aresta de baixo do
    tubo horizontal — não se via onde apontava)."""
    from nucleo.detalhe.detalhe_lugar import segs_geo
    from nucleo.detalhe.detalhe_rota import sobre_linha
    out = []
    for fo, v in _detalhes(des):
        S = segs_geo(v)
        for c in v.cotas:
            if c["tipo"] in ("drot", "dsolda", "dinc") and not c.get("oculta") and c.get("pos") is not None \
                    and sobre_linha(c["ponta"], c["pos"], S):
                out.append(f"folha {fo.numero} {v.titulo}: chamada de {str(c['texto'])[:24]!r} sobre uma linha")
    return out


def chamada_na_peca(des) -> list[str]:
    """A chamada do rótulo "Item N" termina na aresta (contorno) da peça que ele nomeia, pela barra — nem na linha de
    centro, nem na aresta de outra peça (29/dez, coordenador: no detalhe B o "Item 4" apontava a borda do tubo
    horizontal e o "Item 2" a linha de centro). Peça sem contorno desenhado: o eixo dela."""
    out = []
    for fo, v in _detalhes(des):
        dono = np.asarray(getattr(v.geo, "dono", ()), int)
        C = np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)
        for c in v.cotas:
            f = c.get("barra")
            if c["tipo"] != "drot" or c.get("oculta") or f not in v.geo.barras:
                continue
            k = list(v.geo.barras).index(f)
            S = C[dono == k] if len(dono) == len(C) and (dono == k).any() else \
                np.asarray(v.geo.eixos, float)[k].reshape(-1, 2, 2)
            if _dist_segs(c["ponta"], (S - [v.cx, v.cy]) / v.escala) > TOL_PECA:
                out.append(f"folha {fo.numero} {v.titulo}: {str(c['texto'])[:24]!r} não termina na peça dele")
    return out


def conferir(des) -> list[str]:
    return cota_solta(des) + texto_sobre_texto(des) + texto_minimo(des) + chamada_na_peca(des) + \
        chamada_sobre_linha(des) + linha_sobre_texto(des) + seta_sobre_seta(des)
