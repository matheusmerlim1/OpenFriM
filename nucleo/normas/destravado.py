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

from bisect import bisect_left, bisect_right
from collections import defaultdict


ALINHADO = 0.9998           # cos 1,15°: barra que continua o membro
SENO_MIN = 0.1 ** 0.5       # (dir·d)² ≥ 0,1: componente ≥ 0,316 (18,4°) — medido no SAP2000 26 (20/dez: 0,316 não
                            # trava, 0,3165 trava; mão-francesa com 0,10 não trava o banzo)


AVISO = ("Lb pelo próprio objeto (regra do SAP2000: o membro não tem nó travado de um dos lados) — a estrutura "
         "real pode estar sem travamento nesse trecho; conferir")


def fatores(sap, pelo_objeto: set | None = None) -> dict:
    """{barra: (kx, ky, kz)} de todas as barras do modelo ({} se o modelo não tem eixos locais: fator 1,0).
    pelo_objeto (opcional) recebe as barras de membros com mais de 1 objeto em que algum eixo ficou sem nó travado de
    um lado — o SAP2000 usa o comprimento do objeto, o que pode ser contra a segurança (aviso na verificação).
    Tempo r60: o travamento dos nós de todos os membros em lote (nucleo.normas.destravado_lote); a norma de cada barra
    uma vez (direção e comprimento); o mesmo resultado bit a bit da conta barra a barra."""
    if not hasattr(sap, "eixos"):
        return {}
    from .destravado_lote import direcoes, travados
    J, barras = sap.juntas, sap.barras
    fs = list(barras)
    D, comp_v = direcoes(J, barras)
    nos = defaultdict(list)                         # nó → [(índice da barra, ±1: direção saindo do nó)]
    for k, b in enumerate(barras.values()):
        nos[b["i"]].append((k, 1.0))
        nos[b["j"]].append((k, -1.0))
    secs = [b["secao"] for b in barras.values()]
    pi = [b["i"] for b in barras.values()]
    pj = [b["j"] for b in barras.values()]

    def seguinte(k, no, d, sinal, ponta):
        """Barra que continua k além do nó (mesmo perfil, alinhada, mesmo sentido: o nó é a `ponta` dela) ou None.
        Duas barras que saem do mesmo nó em sentidos opostos (as duas com i ali) o SAP2000 não junta num membro."""
        sec = secs[k]
        for g, sg in nos[no]:
            if g != k and secs[g] == sec and ponta[g] == no:
                dg = D[g] if sg > 0 else -D[g]
                if float(dg @ (d if sinal > 0 else -d)) >= ALINHADO:
                    return g
        return None

    membros, feito = [], set()
    for k0, f0 in enumerate(fs):
        if f0 in feito:
            continue
        d1 = D[k0]
        cadeia = [(k0, pi[k0], pj[k0])]               # membro: barras alinhadas do mesmo perfil, em ordem
        na = {k0}
        k, no = k0, pj[k0]
        while (g := seguinte(k, no, d1, 1, pi)) is not None and g not in na:
            cadeia.append((g, no, pj[g]))
            na.add(g)
            k, no = g, pj[g]
        k, no = k0, pi[k0]
        while (g := seguinte(k, no, d1, -1, pj)) is not None and g not in na:
            cadeia.insert(0, (g, pi[g], no))
            na.add(g)
            k, no = g, pi[g]
        feito.update(fs[c[0]] for c in cadeia)
        membros.append((k0, cadeia, [cadeia[0][1]] + [c[2] for c in cadeia], sap.eixos(f0)))
    trav = travados(membros, nos, D, getattr(sap, "restricoes", {}), ALINHADO, SENO_MIN)
    out = {}
    for (k0, cadeia, juntas, _), (tx, ty) in zip(membros, trav):
        pos = [0.0]
        for g, _, _ in cadeia:
            pos.append(pos[-1] + comp_v[g])
        for k, (g, _, _) in enumerate(cadeia):
            Lg = comp_v[g] or 1.0
            ks = []
            for t in (tx, ty):
                a = t[bisect_right(t, k) - 1] if t and t[0] <= k else None
                i = bisect_left(t, k + 1)
                c = t[i] if i < len(t) else None
                # sem ponto travado de um dos lados, o SAP2000 usa o comprimento do próprio objeto
                ks.append(1.0 if a is None or c is None else (pos[c] - pos[a]) / Lg)
                if (a is None or c is None) and len(cadeia) > 1 and pelo_objeto is not None:
                    pelo_objeto.add(fs[g])
            out[fs[g]] = (ks[0], ks[1], ks[1])
    return out


def resumo_aviso(res: dict) -> str:
    """Linha do registro depois da verificação ("" se nenhuma barra tem o aviso)."""
    n = sum(1 for r in res.values() if r.get("aviso"))
    return (f"Atenção: {n} barra(s) com Lb pelo próprio objeto (regra do SAP2000, sem nó travado de um lado) — "
            "conferir o travamento real (Detalhes da barra).") if n else ""
