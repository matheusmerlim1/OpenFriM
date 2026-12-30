"""Casca-6 (29/dez): no INTELIGENTE automático, QUAIS ligações viram casca.

Antes (casca-5) todas as ligações viravam casca: no galpão de treliças (1 191 ligações) 69 % do comprimento ia para
casca e o automático (47,9 s, 2,1 GB) ficava mais caro que o modelo Cascas (27,5 s, 1,9 GB). Agora:

- até "IntMaxLig" ligações (padrão MAX_LIG = 20; 0 = todas): se o modelo tem mais, entram as de MAIOR razão de
  tensão na 1ª passada em barras — razão da ligação = a maior σ/(0,6·fy) das barras que chegam nela, na estação mais
  perto do nó (σ = |P|/A + |M3|/S33 + |M2|/S22, casca_inteligente.razao_tensao);
- o mesmo teto vale para as barras com razão ≥ o limite (trecho mais tensionado): as de maior razão;
- o aviso diz quantas entraram, de quantas, e as primeiras com a razão e a barra que manda."""
from __future__ import annotations

import numpy as np

from . import casca_config as CC

K_MAXLIG, MAX_LIG = "IntMaxLig", 20


def maximo(m) -> int:
    try:
        return max(int(float(CC._v(m).get(K_MAXLIG, MAX_LIG))), 0)
    except (TypeError, ValueError):
        return MAX_LIG


def definir_maximo(m, n) -> None:
    n = int(n)
    if n < 0:
        raise ValueError("o máximo de ligações em casca não pode ser negativo")
    CC._v(m).pop(K_MAXLIG, None) if n == MAX_LIG else CC._v(m).__setitem__(K_MAXLIG, n)


def razao_juntas(m, razoes: dict, juntas) -> dict:
    """{junta: (razão, barra)} — a maior razão das barras na estação mais perto da junta (pontas e nós no vão)."""
    from .casca_inteligente import _L
    from .sap.geometria import nos_no_meio
    js, out = set(juntas), {}

    def pegar(j, f, x0):
        if f not in razoes:
            return
        x, r = razoes[f]
        if not len(r):
            return
        v = float(r[int(np.argmin(np.abs(np.asarray(x, float) - x0)))])
        if j not in out or v > out[j][0]:
            out[j] = (v, f)
    for f, b in m.barras.items():
        if b["i"] in js:
            pegar(b["i"], f, 0.0)
        if b["j"] in js:
            pegar(b["j"], f, _L(m, f))
    for f, v in nos_no_meio(m).items():
        for x, j in v:
            if j in js:
                pegar(j, f, float(x))
    for j in js:
        out.setdefault(j, (0.0, None))
    return out


def escolher(m, razoes: dict, juntas, n_max: int | None = None) -> tuple[set, list]:
    """(ligações que viram casca, avisos). n_max None = o do modelo."""
    juntas = set(juntas)
    n_max = maximo(m) if n_max is None else n_max
    if not n_max or len(juntas) <= n_max:
        return juntas, []
    rj = razao_juntas(m, razoes, juntas)
    ordem = sorted(juntas, key=lambda j: (-rj[j][0], j))[:n_max]
    det = "; ".join(f"junta {m.nome_junta(j)}: razão {rj[j][0]:.2f} (barra "
                    f"{m.nome_barra(rj[j][1]) if rj[j][1] is not None else '–'})" for j in ordem[:8])
    return set(ordem), [f"Inteligente: {len(ordem)} de {len(juntas)} ligações em casca — as de maior razão de "
                        f"tensão na 1ª passada em barras (máximo {n_max}): {det}"]


def limitar_barras(trechos: dict, razoes: dict, n_max: int) -> dict:
    """As n_max barras de maior razão (trecho mais tensionado); 0 = todas."""
    if not n_max or len(trechos) <= n_max:
        return trechos
    ordem = sorted(trechos, key=lambda f: -float(np.max(razoes[f][1])))[:n_max]
    return {f: trechos[f] for f in ordem}
