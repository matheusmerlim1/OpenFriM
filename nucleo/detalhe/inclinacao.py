"""Inclinação das diagonais do detalhe como nota com seta (saiu de nucleo/detalhe/detalhe_lugar, rodada 8)."""
from __future__ import annotations

import numpy as np


def notas_inclinacao(v, angs: list) -> list[dict]:
    """Inclinação de cada diagonal com ângulo cotado, como nota com seta apontando a barra ("Inclinação 100 : 67"),
    na coluna dos rótulos (29/dez, usuário: "algumas cotas estão soltas" — o triângulo 100/67 junto do nó era só
    número com traço, sem setas nem extensões, amontoado sobre as peças). Inclinações iguais = uma nota."""
    from nucleo import idioma as I
    out, vistos = [], set()
    for k, a in enumerate(angs):
        f = a.get("barra")
        if f is None or f not in v.geo.barras:
            continue
        o, _r, b = (np.asarray(p, float) for p in a["pts"])
        d = np.abs(b - o)
        outro = 100.0 * float(d.min()) / max(float(d.max()), 1e-9)
        t = f"{I.t('Inclinação')} 100 : {outro:.0f}"
        if t in vistos:
            continue
        vistos.add(t)
        out.append({"id": f"{v.id}:inc:{k}", "tipo": "dinc", "texto": t, "barra": f, "lado": 0.0,
                    "ponta": tuple(o)})
    return out
