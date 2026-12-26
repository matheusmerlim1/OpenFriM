"""Abraçadeira que gira (hipótese padrão, nucleo.abracadeira_giro) no arquivo para o SAP2000 (erros-10, 25/dez).

Até aqui o .$2k "limpo" levava a barra da abraçadeira rígida (seção maciça, sem liberações) e o SAP2000 dava o
andaime rígido (reações até 43 % e torção dos tubos ≠ 0 contra o programa) — só havia um aviso. Agora o arquivo leva
o mesmo modelo que o programa analisa (abracadeira_giro.aplicar, na malha), escrito com o que o SAP2000 tem:
- cada abraçadeira que gira é partida no meio (nó novo); o 1º trecho com o eixo local 2 no tubo 1 e o momento M2
  liberado na ponta i, o 2º com o eixo 2 no tubo 2 e M2 liberado na ponta j (paralela: na direção que falta) — a
  abraçadeira não torce os tubos;
- torção quase nula nos dois trechos (JMod = EPS): o momento cruciforme também não passa;
- o estabilizador (mesmas pontas, todos os modificadores EPS, massa e peso EPS) para o tubo sem nada que trave o giro
  no próprio eixo;
- as rótulas de ponta de tubo nos nós dessas abraçadeiras saem (abracadeira_giro.liberacoes: seriam rótula dupla).
As que ficam rígidas (o tubo só se prende nelas) continuam como antes. Só no arquivo para o SAP2000 (escrever_s2k
limpo / exportar_sap): o modelo do programa e o .$2k do próprio programa não mudam. Os trechos e estabilizadores vão
no grupo GRUPO: o arquivo aberto de novo no OpenFriM já tem o giro escrito e é lido com abraçadeiras rígidas
(lido_com_giro) — senão o giro seria aplicado duas vezes."""
from __future__ import annotations

import copy

import numpy as np

from nucleo import abracadeira_giro as AG

GRUPO = "ABRACADEIRAS QUE GIRAM (OpenFriM)"
TODOS = ("AMod", "A2Mod", "A3Mod", "JMod", "I2Mod", "I3Mod", "MMod", "WMod")


def _angulo(xi, xj, e2) -> float:
    """Ângulo (graus, SAP2000) que leva o eixo local 2 da barra para e2 (⟂ à barra)."""
    from nucleo.trelica_orientar import _angulo as ang
    return ang(np.asarray(xi, float), np.asarray(xj, float), e2=np.asarray(e2, float))


def para_sap(m):
    """Cópia do modelo com as abraçadeiras que giram escritas como acima; o próprio m se não há nenhuma."""
    giro = AG.preparar(m)
    if not giro or not giro["giram"]:
        return m
    m = copy.deepcopy(m)
    from nucleo.abracadeiras import eh_tubo
    from nucleo.edicao.nos_barras import adicionar_barra, dividir_barra
    for g, b in m.barras.items():                          # tubos: sem rótula nos nós das abraçadeiras que giram
        if g in giro["barras"] or not eh_tubo(m, g) or m.secoes.get(b["secao"], {}).get("Shape") != "Pipe":
            continue
        for q in ("i", "j"):
            if b[q] in giro["nos"] and b[f"rel_{q}"]:
                b[f"rel_{q}"] = tuple(r for r in b[f"rel_{q}"] if r[:2] not in ("M2", "M3"))
    for f in giro["giram"]:
        u1, u2 = AG._direcoes(giro, f)
        i0, j0 = m.barras[f]["i"], m.barras[f]["j"]
        a, c = dividir_barra(m, f, 2)
        for g, u, q in ((a, u1, "i"), (c, u2, "j")):
            b = m.barras[g]
            b["ang"] = _angulo(m.juntas[b["i"]], m.juntas[b["j"]], u)
            b[f"rel_{q}"] = (f"M2{q.upper()}",)            # = Ligacao(ky=0) de abracadeira_giro.aplicar
            b["mod"] = {**(b.get("mod") or {}), "JMod": (b.get("mod") or {}).get("JMod", 1.0) * AG.EPS}
        e = adicionar_barra(m, i0, j0, m.barras[a]["secao"])
        m.barras[e].update(ang=m.barras[a]["ang"], mod={k: AG.EPS for k in TODOS})
        m.grupos.setdefault(GRUPO, []).extend([a, c, e])
    return m


def lido_com_giro(m) -> None:
    """Arquivo exportado para o SAP2000 com o giro escrito (grupo GRUPO), aberto no programa: abraçadeiras rígidas."""
    if GRUPO in (getattr(m, "grupos", None) or {}):
        m.abracadeiras_rigidas = True
