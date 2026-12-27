"""Malha reaproveitada com CASCAS (rodada 53 de tempo): as cargas das cascas de uma combinação sobre o molde.

Antes, modelo com cascas não tinha molde (mastan_cargas.molde_valido): toda combinação refazia montar_mastan inteiro
— a malha das áreas (areas_sap._areas_na_malha, ~1,1–1,7 s no galpão convertido em cascas), CC.aplicar, os nós —
só para pôr outras cargas. A geometria não muda entre combinações; só as forças nodais das cascas mudam. Aqui elas
saem do molde com AS MESMAS contas de _areas_na_malha, na mesma ordem:

    F = areas.nodais_uniforme(pts, elem, q)          # por área com carga, na ordem das áreas (mapa["cascas"])
    fm = F @ SAP_PARA_MASTAN.T                        # por ponto da malha da área, na ordem dos pontos
    carga do nó += (fm[0], fm[1], fm[2], 0.0, 0.0, 0.0)

somadas depois das nodais/pontuais/recalques (montar_mastan põe as cascas por último). O nó de cada ponto vem dos
elementos da área (mod.cascas[i]["nos"] = ids[e]); se algum ponto da malha não estiver em elemento nenhum, não dá
para saber o nó dele e o molde não vale (montagem completa, como antes). Área de um elemento (as cascas de perfil):
a conta de areas._nodais_um em arrays, operação a operação (soma em sequência, produto vetorial, (x² + y²) + z²,
√, q·A/n) — igual bit a bit; as outras áreas seguem por areas.nodais_uniforme."""
from __future__ import annotations

import numpy as np

from nucleo import areas as AR
from nucleo.sap.constantes import SAP_PARA_MASTAN


def preparo(reg: dict, sap) -> dict | None:
    """O que a combinação precisa do molde das cascas (guardado em reg["_casca"]); None = molde sem como pôr as
    cargas das cascas (montagem completa). reg = o registro de montar_mastan (com "malhas" e "trecho")."""
    if "_casca" in reg:
        return reg["_casca"]
    reg["_casca"] = pr = _preparo(reg, sap)
    reg.pop("malhas", None)                          # já está no preparo (pontos e elementos de cada área)
    return pr


def _preparo(reg: dict, sap) -> dict | None:
    mod, mapa = reg["modelo"], reg["mapa"]
    malhas = reg.get("malhas") or {}
    if "trecho" not in reg:
        return None
    tam = float(getattr(sap, "malha_area", 0) or reg["trecho"])      # = o tam de _areas_na_malha
    areas, linhas, nos, malha, grupos = [], [], [], [], {}
    total = 0
    for k, lista in mapa.get("cascas", {}).items():
        if k in malhas:
            pts, elem = malhas[k]["pts"], malhas[k]["elem"]
        else:
            pts, elem = AR.malha(AR.cantos(sap, k), tam)
        P = np.asarray(pts, float)
        if len(elem) != len(lista):
            return None
        ids = [0] * len(P)
        for e, ic in zip(elem, lista):
            for i, n in zip(e, mod.cascas[ic]["nos"]):
                if ids[i] and ids[i] != n:
                    return None
                ids[i] = n
        if not all(ids):
            return None                              # ponto fora dos elementos: nó desconhecido
        areas.append(k)
        linhas.append((total, len(P)))
        nos += ids
        malha.append((P, elem))
        if len(elem) == 1 and len(elem[0]):
            u = list(dict.fromkeys(elem[0]))
            g = grupos.setdefault(len(u), {"pos": [], "Q": [], "lin": []})
            g["pos"].append(len(areas) - 1)
            g["Q"].append(P[u])
            g["lin"].append([total + i for i in u])
        total += len(P)
    for g in grupos.values():
        g["pos"], g["Q"], g["lin"] = np.array(g["pos"], int), np.array(g["Q"], float), np.array(g["lin"], int)
    return {"areas": areas, "linhas": np.array(linhas, int).reshape(-1, 2), "idx": np.array(nos, int) - 1,
            "total": total, "grupos": grupos, "malha": malha}


def _um_elemento(Q: np.ndarray, q: np.ndarray) -> np.ndarray:
    """areas._nodais_um em arrays: (m, n, 3) pontos distintos de cada elemento, (m, 3) cargas → (m, 3) força por
    nó (a mesma em todos os n). Mesmas operações, na mesma ordem, em float64 (cada uma arredondada como no Python)."""
    n = Q.shape[1]
    c = Q[:, 0].copy()
    for k in range(1, n):
        c = c + Q[:, k]
    c = c / n
    D = Q - c[:, None, :]
    s = None
    for k in range(n):
        a, b = D[:, k], D[:, (k + 1) % n]
        x = np.stack([a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1], a[:, 2] * b[:, 0] - a[:, 0] * b[:, 2],
                      a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]], axis=1)
        s = x if s is None else s + x
    A = 0.5 * np.sqrt((s[:, 0] * s[:, 0] + s[:, 1] * s[:, 1]) + s[:, 2] * s[:, 2])
    return q * A[:, None] / n


def somar(pr: dict, cargas_casca: dict, F: np.ndarray) -> None:
    """F (n, 6) += forças nodais das cascas da combinação (cargas_casca = cg["casca"]: área → vetor N/mm²), na
    ordem de _areas_na_malha (np.add.at soma em sequência, índice a índice)."""
    if not cargas_casca or not pr["areas"]:
        return
    com = np.array([k in cargas_casca for k in pr["areas"]], bool)
    if not com.any():
        return
    Fa = np.zeros((pr["total"], 3))
    areas, feitas = pr["areas"], np.zeros(len(com), bool)
    for g in pr["grupos"].values():
        sel = com[g["pos"]] & np.array([np.shape(cargas_casca.get(areas[p], ())) == (3,) for p in g["pos"]], bool)
        if not sel.any():
            continue
        q = np.array([np.asarray(cargas_casca[areas[p]]).tolist() for p in g["pos"][sel]], float)
        f = _um_elemento(g["Q"][sel], q.reshape(-1, 3))
        lin = g["lin"][sel]
        Fa[lin.reshape(-1)] = np.repeat(f, lin.shape[1], axis=0)
        feitas[g["pos"][sel]] = True
    for p in np.flatnonzero(com & ~feitas):          # várias por área (ou carga fora do comum): a conta de sempre
        o, n = pr["linhas"][p]
        P, elem = pr["malha"][p]
        Fa[o:o + n] = AR.nodais_uniforme(P, elem, cargas_casca[areas[p]])
    usar = np.repeat(com, pr["linhas"][:, 1])
    fm = Fa[usar] @ SAP_PARA_MASTAN.T
    np.add.at(F, pr["idx"][usar], np.hstack([fm, np.zeros((len(fm), 3))]))
