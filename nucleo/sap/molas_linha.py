"""Mola de linha da barra (Line Spring do SAP2000: FRAME SPRING ASSIGNMENTS), erros-38.

Antes a tabela era ignorada sem aviso: a viga sobre base elástica (Winkler) ficava sem apoio — mecanismo ou
resultados sem relação com os do SAP2000. Como o SAP2000 26 com a malha automática de 500 mm (a das baterias,
sap_rodar_norma.MALHA_MM, igual ao trecho máximo da malha do programa; medido em testes/bateria_sap_erros38
"mola_linha_*": barras de 1 000, 2 600, 3 000 e 9 000 mm): a barra é dividida em n = ⌈L/500⌉ trechos IGUAIS e a
mola vira molas de nó concentradas nos nós da malha — k·L/n nos pontos internos e k·L/(2n) em cada ponta (nas
juntas, somadas às das barras vizinhas); as reações saem também nas juntas das pontas sem apoio, como no SAP2000.
Arquivo do SAP2000 SEM malha automática na barra: o SAP2000 concentra a mola só nas pontas (k·L/2); o programa
continua com os trechos de 500 mm (mais perto da base elástica contínua) — diferença conhecida.
- barra["mola_linha"] = [(direção, k)]: direção 1, 2, 3 (eixos locais da barra; o sinal não muda a rigidez),
  k em N/mm/mm; só Type=Simple e Dir1Type="Object Axes" (os demais: aviso, ignorada);
- "Compression Only"/"Tension Only" (não linear no SAP2000): lida como tração e compressão, com aviso;
- malha: os pontos da divisão entram nos cortes da barra (cortes); a mola em direção alinhada com um eixo global
  vai para mod.molas (todos os motores); em direção inclinada, mola acoplada a um nó auxiliar preso
  (nucleo/molas_par, solver interno), sem reação na tabela."""
from __future__ import annotations

import math

import numpy as np

TABELA = "FRAME SPRING ASSIGNMENTS"
TRECHO = 500.0                 # mm: tamanho máximo dos trechos iguais (medido no SAP2000 26)
LINEAR = "Tension and Compression"


def ler(T: dict, barras: dict, rf, fF: float, fL: float, aviso) -> None:
    """barra["mola_linha"] pela tabela do SAP2000."""
    for r in T.get(TABELA, []) or []:
        try:
            f = rf(r["Frame"])
        except (KeyError, ValueError, TypeError):
            continue
        if f not in barras:
            continue
        if str(r.get("Type", "Simple")) != "Simple" or str(r.get("Dir1Type", "Object Axes")) != "Object Axes":
            aviso(f"mola de linha da barra {r['Frame']} ({r.get('Type')}, {r.get('Dir1Type')}) ignorada: só a "
                  f"simples nos eixos da barra")
            continue
        if str(r.get("SimpleType", LINEAR)) != LINEAR:
            aviso(f"mola de linha da barra {r['Frame']} '{r.get('SimpleType')}' lida como tração e compressão")
        d, k = int(abs(float(r.get("Dir", 2) or 2))), float(r.get("Stiffness", 0.0) or 0.0) * fF / fL ** 2
        if k and d in (1, 2, 3):
            barras[f].setdefault("mola_linha", []).append((d, k))


def linhas_s2k(m, F) -> list[dict]:
    return [dict(Frame=F(f), Type="Simple", Stiffness=float(k), SimpleType=LINEAR, Dir1Type="Object Axes", Dir=d)
            for f, b in sorted(m.barras.items()) for d, k in b.get("mola_linha") or ()]


def divisao(L: float) -> list[float]:
    """Pontos da divisão em trechos iguais (0 e L inclusive)."""
    n = max(1, math.ceil(L / TRECHO - 1e-9))
    return [L * k / n for k in range(n + 1)]


def cortes(L: float, cs: list) -> list:
    """cs (cortes ordenados da barra) com os pontos da divisão."""
    out = sorted(set(cs) | set(divisao(L)[1:-1]))
    return [c for k, c in enumerate(out) if k == 0 or c - out[k - 1] > 1e-6]


def juntas(m) -> set:
    """Juntas das pontas das barras com mola de linha (entram na tabela de reações)."""
    return {b[p] for b in m.barras.values() if b.get("mola_linha") for p in ("i", "j")}


def aplicar(m, mod, mapa: dict, plano: dict, novo_no) -> None:
    """Molas de nó da malha: plano = {barra: (elementos, R, cortes, nós)} de montar_mastan."""
    from nucleo.molas_par import adicionar, matriz
    from nucleo.sap.constantes import SAP_PARA_MASTAN
    if getattr(mod, "molas", None) is None:
        mod.molas = []
    for f, b in sorted(m.barras.items()):
        if not b.get("mola_linha") or f not in plano:
            continue
        _, _, cs, nos = plano[f]
        xs = divisao(cs[-1])
        dx = cs[-1] / (len(xs) - 1)
        eixos = m.eixos_sap(f)
        for x in xs:
            n = nos[int(np.argmin([abs(c - x) for c in cs]))]
            peso = dx / 2 if x in (xs[0], xs[-1]) else dx
            for d, k in b["mola_linha"]:
                e, kk = SAP_PARA_MASTAN @ np.asarray(eixos[d - 1], float), k * peso
                g = int(np.argmax(np.abs(e)))
                if abs(abs(e[g]) - 1.0) > 1e-9:            # direção inclinada: mola acoplada a um nó preso
                    aux = novo_no(np.zeros(3))
                    mod.nos[aux - 1].restricao = (True,) * 6
                    adicionar(mod, n, aux, matriz([e, e, e], [kk, 0, 0, 0, 0, 0]))
                elif not mod.nos[n - 1].restricao[g]:      # no GDL preso a mola não age (como o SAP2000)
                    mod.molas.append((n, g, kk))
                    ms = mapa.setdefault("molas", {}).setdefault(n, [])
                    j = next((t for t, (gg, _) in enumerate(ms) if gg == g), None)
                    if j is None:
                        ms.append((g, kk))
                    else:                                  # mola do nó no mesmo GDL: soma (sapatas_molas.reacao)
                        ms[j] = (g, ms[j][1] + kk)
