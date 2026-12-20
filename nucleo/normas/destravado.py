"""Comprimentos destravados automáticos, como o Steel Frame Design do SAP2000 (19–20/dez).

O SAP2000 não usa o comprimento de cada barra (objeto) para a flambagem: segue as barras alinhadas do mesmo perfil
(o "membro") e só considera travado o nó onde outra peça chega com componente na direção em que o membro
flambaria. Conferido no SAP2000 26 (galpão, 2 310 barras, todas iguais; banzo de U 3" × 1/8" em pedaços de 243 mm):
XLMajor = 24,69 (6 000 mm entre colunas — nada trava o banzo fora do plano da treliça), XLMinor = XLLTB = 2,0
(486 mm entre nós K — as diagonais travam no plano). Com isso Pc = 11,66 kN, igual ao do SAP2000.

Por barra: (kx, ky, kz) = comprimento destravado ÷ comprimento da barra
- kx: flambagem em torno do eixo forte 3 (deslocamento ao longo do eixo local 2);
- ky: em torno do eixo fraco 2 (deslocamento ao longo do eixo local 3);
- kz: torção, flexo-torção e flambagem lateral com torção = ky (como o XLLTB do SAP2000).
Travamento num nó, para a direção d: outra barra (não alinhada) com |direção·d| ≥ SENO_MIN, ou apoio com o
deslocamento nessa direção impedido. Link NÃO trava (nem a ponta do membro). O membro só junta barras de
mesmo sentido (j de uma = i da seguinte). Cada eixo vale por si (também no tubo).
Se de um dos lados da barra não há nó travado (ex.: banzo de treliça apoiada na outra só por link), o SAP2000 usa o
comprimento do próprio objeto (fator 1,0) — fica do lado contra a segurança; o relatório deve avisar.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

ALINHADO = 0.9998           # cos 1,15°: barra que continua o membro
SENO_MIN = 0.1 ** 0.5       # (dir·d)² ≥ 0,1: componente ≥ 0,316 (18,4°) — medido no SAP2000 26 (20/dez: 0,316 não
                            # trava, 0,3165 trava; mão-francesa com 0,10 não trava o banzo)


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


AVISO = ("Lb pelo próprio objeto (regra do SAP2000: o membro não tem nó travado de um dos lados) — a estrutura "
         "real pode estar sem travamento nesse trecho; conferir")


def fatores(sap, pelo_objeto: set | None = None) -> dict:
    """{barra: (kx, ky, kz)} de todas as barras do modelo ({} se o modelo não tem eixos locais: fator 1,0).
    pelo_objeto (opcional) recebe as barras de membros com mais de 1 objeto em que algum eixo ficou sem nó travado de
    um lado — o SAP2000 usa o comprimento do objeto, o que pode ser contra a segurança (aviso na verificação)."""
    if not hasattr(sap, "eixos"):
        return {}
    J = sap.juntas
    nos = defaultdict(list)                         # nó → [(barra, direção saindo do nó)]
    for f, b in sap.barras.items():
        d = _unit(np.asarray(J[b["j"]], float) - np.asarray(J[b["i"]], float))
        nos[b["i"]].append((f, d))
        nos[b["j"]].append((f, -d))
    restr = getattr(sap, "restricoes", {})
    comp = {f: float(np.linalg.norm(np.asarray(J[b["j"]], float) - np.asarray(J[b["i"]], float)))
            for f, b in sap.barras.items()}

    def seguinte(f, no, d, ponta):
        """Barra que continua f além do nó (mesmo perfil, alinhada, mesmo sentido: o nó é a `ponta` dela) ou None.
        Duas barras que saem do mesmo nó em sentidos opostos (as duas com i ali) o SAP2000 não junta num membro."""
        sec = sap.barras[f]["secao"]
        for g, dg in nos[no]:
            if g != f and sap.barras[g]["secao"] == sec and sap.barras[g][ponta] == no and float(dg @ d) >= ALINHADO:
                return g
        return None

    def travado(no, membro, d1, direcao):
        r = restr.get(no)
        if r is not None and any(r[k] and abs(direcao[k]) >= SENO_MIN for k in range(3)):
            return True
        for g, dg in nos[no]:
            if g in membro:
                continue
            if abs(float(dg @ d1)) >= ALINHADO:     # outra peça alinhada (outro perfil): continua o eixo, não trava
                continue
            if abs(float(dg @ direcao)) >= SENO_MIN:
                return True
        return False

    out, feito = {}, set()
    for f0 in sap.barras:
        if f0 in feito:
            continue
        b0 = sap.barras[f0]
        d1 = _unit(np.asarray(J[b0["j"]], float) - np.asarray(J[b0["i"]], float))
        # membro: cadeia de barras alinhadas do mesmo perfil, em ordem
        cadeia = [(f0, b0["i"], b0["j"])]
        f, no = f0, b0["j"]
        while (g := seguinte(f, no, d1, "i")) is not None and g not in {c[0] for c in cadeia}:
            bg = sap.barras[g]
            prox = bg["j"]
            cadeia.append((g, no, prox))
            f, no = g, prox
        f, no = f0, b0["i"]
        while (g := seguinte(f, no, -d1, "j")) is not None and g not in {c[0] for c in cadeia}:
            bg = sap.barras[g]
            ant = bg["i"]
            cadeia.insert(0, (g, ant, no))
            f, no = g, ant
        membro = {c[0] for c in cadeia}
        feito |= membro
        x1, e2, e3 = sap.eixos(f0)
        pos = [0.0]
        for g, _, _ in cadeia:
            pos.append(pos[-1] + comp[g])
        juntas = [cadeia[0][1]] + [c[2] for c in cadeia]
        trav = {}
        for nome, direcao in (("x", e2), ("y", e3)):
            t = [k for k, no in enumerate(juntas) if travado(no, membro, d1, direcao)]
            trav[nome] = t
        for k, (g, _, _) in enumerate(cadeia):
            Lg = comp[g] or 1.0
            ks = []
            for nome in ("x", "y"):
                t = trav[nome]
                a = max((p for p in t if p <= k), default=None)
                c = min((p for p in t if p >= k + 1), default=None)
                # sem ponto travado de um dos lados, o SAP2000 usa o comprimento do próprio objeto
                ks.append(1.0 if a is None or c is None else (pos[c] - pos[a]) / Lg)
                if (a is None or c is None) and len(cadeia) > 1 and pelo_objeto is not None:
                    pelo_objeto.add(g)
            out[g] = (ks[0], ks[1], ks[1])
    return out


def resumo_aviso(res: dict) -> str:
    """Linha do registro depois da verificação ("" se nenhuma barra tem o aviso)."""
    n = sum(1 for r in res.values() if r.get("aviso"))
    return (f"Atenção: {n} barra(s) com Lb pelo próprio objeto (regra do SAP2000, sem nó travado de um lado) — "
            "conferir o travamento real (Detalhes da barra).") if n else ""
