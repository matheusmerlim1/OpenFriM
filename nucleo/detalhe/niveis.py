"""Níveis com nome da prancha geral (nucleo/detalhe/eixos): o nome vem da peça que está no nível.

- BASE DOS PILARES: os apoios (sem apoio, BASE DA ESTRUTURA: o ponto mais baixo);
- TOPO DO PILAR: a ponta de cima de cada pilar (pilha de barras verticais que sobe de um pé);
- BANZO SUP. / BANZO INF. TRELIÇA: nível com barras horizontais cujos nós recebem barras de alma (diagonais e
  montantes que não são pilar) quase toda para baixo (superior) ou para cima (inferior);
- CUMEEIRA: o ponto mais alto acima do topo dos pilares; sem pilar, TOPO DA ESTRUTURA.
Níveis com mais de uma peça juntam os nomes ("TOPO DO PILAR / BANZO SUP. TRELIÇA")."""
from __future__ import annotations

import numpy as np

from nucleo.detalhe import cotas as C

BASE, TOPO, BSUP, BINF, CUME, ALTO = ("BASE DOS PILARES", "TOPO DO PILAR", "BANZO SUP. TRELIÇA",
                                      "BANZO INF. TRELIÇA", "CUMEEIRA", "TOPO DA ESTRUTURA")
BASE_EST = "BASE DA ESTRUTURA"
NIVEIS = (BASE, BASE_EST, TOPO, BSUP, BINF, CUME, ALTO)


def _xy(p) -> tuple:
    return round(float(p[0])), round(float(p[1]))


def _banzos(m, barras, pes: set) -> dict:
    """Z → BSUP/BINF dos níveis de banzo de treliça."""
    hz: dict = {}
    for f in barras:
        b = m.barras[f]
        a, c = m.juntas[b["i"]], m.juntas[b["j"]]
        if abs(float(a[2]) - float(c[2])) < C.TOL and np.hypot(float(a[0] - c[0]), float(a[1] - c[1])) > C.TOL:
            hz.setdefault(round(float(a[2])), set()).update((b["i"], b["j"]))
    por_no: dict = {}
    for f in barras:
        b = m.barras[f]
        for n, o in ((b["i"], b["j"]), (b["j"], b["i"])):
            por_no.setdefault(n, []).append(o)
    out = {}
    for z, nos in hz.items():
        if len(nos) < 3:
            continue
        cima = baixo = 0
        for n in nos:
            for o in por_no.get(n, ()):
                p, q = m.juntas[n], m.juntas[o]
                dz = float(q[2]) - float(p[2])
                if abs(dz) < C.TOL or _xy(p) in pes or _xy(q) in pes:     # horizontal, pilar ou mão francesa
                    continue
                cima += dz > 0
                baixo += dz < 0
        if cima + baixo >= 2 and max(cima, baixo) >= 2 * min(cima, baixo):     # a alma vai quase toda p/ um lado
            out[z] = BSUP if baixo > cima else BINF
    return out


def nomeados(m, barras) -> list[tuple[float, str]]:
    """(Z, nome) dos níveis, do mais baixo ao mais alto."""
    nos = {n for f in barras for n in (m.barras[f]["i"], m.barras[f]["j"])}
    if not nos:
        return []
    z = {n: float(m.juntas[n][2]) for n in nos}
    sup = [n for n, r in (getattr(m, "restricoes", None) or {}).items() if n in nos and any(r)]
    base = min(z[n] for n in sup) if sup else min(z.values())
    pes = {_xy(p) for p in C.pontos_eixo(m, barras)}
    topos: dict = {}
    for f in C._verticais(m, barras):
        b = m.barras[f]
        k = _xy(m.juntas[b["i"]])
        if k in pes:
            topos[k] = max(topos.get(k, -1e18), z[b["i"]], z[b["j"]])
    nomes: dict = {round(base): [BASE if sup else BASE_EST]}
    tz = C._agrupar([t for t in topos.values() if t - base > C.TOL], 5.0)
    for t in tz:
        nomes.setdefault(round(t), []).append(TOPO)
    for zb, nm in _banzos(m, barras, pes).items():
        nomes.setdefault(zb, []).append(nm)
    alto = max(z.values())
    if tz and alto - tz[-1] > 50.0 and round(alto) not in nomes:
        nomes[round(alto)] = [CUME]
    elif not tz and alto - base > C.TOL and round(alto) not in nomes:
        nomes[round(alto)] = [ALTO]
    return [(float(k), " / ".join(v)) for k, v in sorted(nomes.items())]
