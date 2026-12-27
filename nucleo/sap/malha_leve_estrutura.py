"""Cargas distribuídas da malha leve em lote (nucleo/sap/malha_leve): de cada (elemento × entrada da sua barra) a
origem, a direção, a posição na lista da barra e a média/variação dos trechos no elemento — das listas da combinação
(estrutura_cg) ou direto dos padrões, guardada no molde (estrutura_casos, blocos juntados por _juntar). Saiu de
nucleo/sap/malha_leve.py (370 linhas) na rodada 51 de tempo/organização — o mesmo código; os nomes continuam
importáveis de nucleo.sap.malha_leve."""
from __future__ import annotations

import numpy as np


def _medias(a: np.ndarray, c: np.ndarray, tr: np.ndarray, nt: np.ndarray) -> np.ndarray:
    """_media_trapezios em lote: a, c (k); tr (k, T, 4) trechos (t0, t1, q0, q1) com nt (k) válidos cada."""
    tot = np.zeros(len(a))
    with np.errstate(divide="ignore", invalid="ignore"):
        for u in range(tr.shape[1]):
            t0, t1, q0, q1 = tr[:, u, 0], tr[:, u, 1], tr[:, u, 2], tr[:, u, 3]
            lo, hi = np.maximum(a, t0), np.minimum(c, t1)
            inc = t1 > t0
            qlo = np.where(inc, q0 + (q1 - q0) * (lo - t0) / (t1 - t0), q0)
            qhi = np.where(inc, q0 + (q1 - q0) * (hi - t0) / (t1 - t0), q0)
            ok = (hi > lo) & (u < nt)
            tot = tot + np.where(ok, (qlo + qhi) / 2 * (hi - lo), 0.0)   # pular = somar +0,0 (tot nunca é −0,0)
        return tot / (c - a)


def _estrutura(pr: dict, entradas: list) -> dict | None:
    """Lote das cargas distribuídas: entradas (slot da barra, origem, D, trechos), na ordem das listas cargas_barra[f]
    (a ordenação estável por barra mantém a ordem dentro de cada barra) → por (elemento × entrada da sua barra):
    elemento, origem, D, posição na lista da barra e a média dos trechos no elemento (_media_trapezios). A carga da
    entrada é coef[origem]·D — a mesma multiplicação fc·direção de cargas_da_combinacao."""
    if not entradas:
        return None
    sl, D, tra, nt = _bloco(entradas)
    return _estrutura_arrays(pr, sl, np.array([e[1] for e in entradas], int), D, tra, nt)


def _bloco(entradas: list) -> tuple:
    """(slot, D (k, 3), trechos (k, T, 4) com zeros depois dos nt válidos, nt) das entradas, na ordem delas."""
    sl = np.array([e[0] for e in entradas], int)
    D = np.array([e[2] for e in entradas], float).reshape(-1, 3)
    lens = [len(e[3]) for e in entradas]
    T = max(max(lens, default=0), 1)
    nt = np.array(lens, int)
    if min(lens) == T:                      # todas com T trechos (peso próprio: 1): o mesmo array numa conta só
        return sl, D, np.array([e[3] for e in entradas], float).reshape(len(entradas), T, 4), nt
    tra = np.zeros((len(entradas), T, 4))
    for k, e in enumerate(entradas):
        if e[3]:
            tra[k, :len(e[3])] = e[3]
    return sl, D, tra, nt


def _estrutura_arrays(pr: dict, sl, src, D, tra, nt) -> dict:
    """_estrutura a partir das entradas já em arrays (na ordem das listas): ordena por barra (estável) e segue."""
    ordem = np.argsort(sl, kind="stable")
    sl, src, D, tra, nt = sl[ordem], src[ordem], D[ordem], tra[ordem], nt[ordem]
    nf = len(pr["frames"])
    novo = np.r_[True, sl[1:] != sl[:-1]]
    primeiro = np.full(nf, -1, int)
    primeiro[sl[novo]] = np.flatnonzero(novo)
    pos = np.arange(len(sl)) - primeiro[sl]                    # posição da entrada na lista da barra
    cont = np.bincount(sl, minlength=nf)
    slot, a, c = pr["slot"], pr["a"], pr["c"]
    n_por_el = cont[slot]
    e_rep = np.repeat(np.arange(len(slot)), n_por_el)          # cada elemento × cada entrada da sua barra
    off = np.arange(len(e_rep)) - np.repeat(np.cumsum(n_por_el) - n_por_el, n_por_el)
    ent = primeiro[slot[e_rep]] + off
    from nucleo.carga_linear import variacoes_lote
    return {"e": e_rep, "src": src[ent], "D": D[ent], "pos": pos[ent],
            "media": _medias(a[e_rep], c[e_rep], tra[ent], nt[ent]),
            "var": variacoes_lote(a[e_rep], c[e_rep], tra[ent], nt[ent])}


def estrutura_cg(pr: dict, cg: dict) -> dict | None:
    """_estrutura das listas cargas_barra já multiplicadas (coef = 1,0: 1,0·x = x, bit a bit)."""
    ent = []
    for k, f in enumerate(pr["frames"]):
        for dv, tr in cg["barra"].get(f) or ():
            ent.append((k, 0, dv, tr))
    return _estrutura(pr, ent)


def estrutura_casos(pr: dict, m, nomes: tuple, com_peso: bool, pesos: list) -> dict | None:
    """_estrutura direto dos padrões (sem as listas da combinação), guardada no molde por (casos em ordem, peso):
    combinações com os mesmos casos só mudam os fatores. Origem = posição do caso; peso próprio = len(nomes), por
    último em cada barra (como em cargas_da_combinacao). Só sem carga de área (Projeto/mastan_cargas confere)."""
    from nucleo.sap.constantes import GRAVIDADE
    from nucleo.sap.modelo_sap import padrao
    guard = pr.setdefault("estruturas", {})
    ch = (nomes, com_peso)
    if ch not in guard:
        slot_de = pr.get("slot_de")
        if slot_de is None:                         # (setdefault montava o dict de novo a cada chamada)
            slot_de = pr["slot_de"] = {f: k for k, f in enumerate(pr["frames"])}
        blocos = pr.setdefault("blocos", {})       # entradas de cada padrão em arrays, uma vez por molde (rodada 6)
        lista = []
        for nome in nomes:
            if ("padrao", nome) not in blocos:
                blocos["padrao", nome] = _bloco_est(pr, [(slot_de[cb.barra], 0, cb.direcao, cb.trechos)
                                                         for cb in padrao(m, nome).barras if cb.barra in slot_de])
            lista.append(blocos["padrao", nome])
        if com_peso:
            if "peso" not in blocos:               # pesos = os do molde (cargas_da_combinacao, por barra)
                blocos["peso"] = _bloco_est(pr, [(slot_de[f], 0, GRAVIDADE, [(0.0, L, q, q)]) for f, L, q in pesos
                                                 if f in slot_de])
            lista.append(blocos["peso"])
        guard[ch] = _juntar(pr, lista)
    return guard[ch]


def _juntar(pr: dict, lista: list) -> dict | None:
    """_estrutura das entradas dos blocos em sequência (origem = posição do bloco), a partir da _estrutura de cada
    bloco sozinho: média e variação de cada (elemento × entrada) não dependem das outras entradas (trechos a mais só
    somam +0,0), então basta juntar — por elemento, os blocos na ordem e, dentro deles, a ordem do bloco (argsort
    estável) — e somar à posição na lista da barra as entradas dos blocos anteriores. Os mesmos arrays, bit a bit,
    que as entradas numa lista só dariam (testes/test_tempo_estrutura_blocos.py)."""
    partes = [(k, b) for k, b in enumerate(lista) if b is not None]
    if not partes:
        return None
    slot = pr["slot"]
    antes = np.zeros(len(pr["frames"]), int)
    e, src, D, pos, med, var = [], [], [], [], [], []
    for k, (est, cont) in partes:
        e.append(est["e"])
        src.append(np.full(len(est["e"]), k, int))
        D.append(est["D"])
        pos.append(est["pos"] + antes[slot[est["e"]]])
        med.append(est["media"])
        var.append(est["var"])
        antes = antes + cont
    e = np.concatenate(e)
    ordem = np.argsort(e, kind="stable")
    return {"e": e[ordem], "src": np.concatenate(src)[ordem], "D": np.concatenate(D).reshape(-1, 3)[ordem],
            "pos": np.concatenate(pos)[ordem], "media": np.concatenate(med)[ordem],
            "var": np.concatenate(var)[ordem]}


def _bloco_est(pr: dict, entradas: list):
    """(_estrutura do bloco, nº de entradas por barra) ou None se o bloco não tem entrada."""
    if not entradas:
        return None
    sl, D, tra, nt = _bloco(entradas)
    return _estrutura_arrays(pr, sl, np.zeros(len(sl), int), D, tra, nt), np.bincount(sl, minlength=len(pr["frames"]))
