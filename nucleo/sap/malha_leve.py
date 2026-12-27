"""Malha LEVE de uma combinação (17/dez, rodada 2 de tempo): o molde da malha reaproveitada (nucleo.sap.mastan_cargas)
e as cargas da combinação em arrays — sem copiar o Modelo.

Com o molde, cada combinação ainda copiava a malha inteira (Modelo.copia, ~0,15 s em 30 mil elementos), punha as
cargas objeto a objeto (aplicar_nodais/aplicar_barra, 100 mil cargas nodais) e o solver lia tudo de volta para arrays
e refazia o hash da estrutura (~0,07 s). Para a 1ª ordem do solver interno basta: F (nodais), recalques, carga
distribuída local e temperatura de cada elemento. Aqui elas saem direto em arrays, com AS MESMAS operações de
ponto flutuante, na mesma ordem, de com_molde/carga_trecho/girar_carga (produto 3×3 pelo mesmo kernel do numpy em
lote — conferido bit a bit) — o resultado é o mesmo bit a bit (testes/test_malha_leve.py).

O Modelo completo só é montado se alguém pedir (Projeto.malha → modelo()): outro motor, 2ª ordem, cabos frouxos,
apoio com atrito. A geometria (nós, elementos, seções, apoios) é a do molde, que nunca é alterado."""
from __future__ import annotations

import numpy as np

from nucleo.sap.constantes import SAP_PARA_MASTAN


def _ultimos(idx: np.ndarray) -> np.ndarray:
    """Posições que valem numa atribuição em sequência a[idx[k]] = v[k] (a última de cada índice repetido)."""
    if len(np.unique(idx)) == len(idx):
        return np.arange(len(idx))
    _, pos = np.unique(idx[::-1], return_index=True)
    return np.sort(len(idx) - 1 - pos)


def preparo(molde: dict) -> dict:
    """O que a malha leve precisa do molde (calculado uma vez e guardado no próprio molde)."""
    pr = molde.get("_leve")
    if pr is not None:
        return pr
    from nucleo import solver_lote as SL
    mod = molde["modelo"]
    ids, a, c, R, slot = [], [], [], [], []
    for k, (f, (els, Rf, cortes, _)) in enumerate(molde["barras"].items()):
        ids += els
        a += cortes[:-1]
        c += cortes[1:]
        R += [Rf] * len(els)
        slot += [k] * len(els)
    giros = molde["giros"]
    pr = molde["_leve"] = {
        "el": np.array(ids, int) - 1, "a": np.array(a, float), "c": np.array(c, float),
        "R": np.array(R, float).reshape(-1, 3, 3), "slot": np.array(slot, int),
        "w0": np.array([b.carga_unif for b in mod.barras], float).reshape(-1, 3),
        "dw0": np.array([b.carga_var for b in mod.barras], float).reshape(-1, 3),
        "t0": np.array([b.temperatura for b in mod.barras], float).reshape(-1, 4),
        "restr": np.array([r for no in mod.nos for r in no.restricao], bool).reshape(-1),
        "plano_geo": SL.plano_geometrico(mod),
        "giro_e": np.array([g[0] for g in giros], int) - 1, "giro_f": np.array([g[1] for g in giros], int) - 1,
        "giro_R0": np.array([g[2] for g in giros], float).reshape(-1, 3, 3),
        "giro_R1": np.array([g[3] for g in giros], float).reshape(-1, 3, 3),
        "chave": SL.chave(mod, SL._liberados(mod, molas=True)), "frames": list(molde["barras"])}
    return pr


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


_ZERO = np.zeros(())


def compacto(a: np.ndarray) -> np.ndarray:
    """O array, ou — se todo +0,0 (recalques, temperatura, Δw e cargas nodais de quase toda combinação) — uma vista
    só de leitura de um zero (np.broadcast_to, 0 bytes) com a mesma forma e tipo. r43: a malha leve de cada
    combinação guardava ~1,5 MB de zeros (galpão de 14 mil nós: ~100 MB nas 70 combinações). Os valores são os
    mesmos, inclusive o sinal do zero (-0,0 fica como está); quem lê não percebe, e escrever nele dá erro."""
    if a.dtype != np.float64 or not a.size or a.any() or np.signbit(a).any():
        return a
    return np.broadcast_to(_ZERO, a.shape)


def cargas_distribuidas(pr: dict, est: dict | None, coef: np.ndarray, campo: str = "media",
                        _conta: bool = False) -> np.ndarray:
    """(m, 3) carga uniforme local de cada elemento — aplicar_barra (carga_trecho) + giro das abraçadeiras.
    campo="var": a variação Δw da carga linear (variacao_trecho, nucleo.carga_linear), com as mesmas contas."""
    nula = est is None or not est[campo].any()
    if not _conta and nula and np.isfinite(coef).all() and (est is None or np.isfinite(est["D"]).all()):
        # sem carga neste campo (a variação Δw de quase toda combinação): q fica +0,0 em todo elemento (q + D·c·0
        # = +0,0 com D·c finito) — a mesma conta de q = zeros, guardada no preparo do molde (rodada 9 de tempo)
        guard = pr.setdefault("_sem_carga", {})
        if campo not in guard:
            guard[campo] = cargas_distribuidas(pr, None, np.ones(1), campo, _conta=True)
        return guard[campo].copy()
    w = pr["w0" if campo == "media" else "dw0"].copy()
    el = pr["el"]
    q = np.zeros((len(el), 3))
    if len(el):
        if est is not None:
            dvec = coef[est["src"]][:, None] * est["D"]
            if "_sel" not in est:                           # por posição: (entradas, elementos) — guardado
                est["_sel"] = [(sel, est["e"][sel]) for sel in
                               (np.flatnonzero(est["pos"] == i) for i in range(int(est["pos"].max()) + 1))]
            for sel, es in est["_sel"]:                     # q += dvec·média, entrada a entrada, na ordem da lista
                q[es] = q[es] + dvec[sel] * est[campo][sel][:, None]   # sem entrada: q fica (era q + 0,0)
        v = np.matmul(SAP_PARA_MASTAN, q[:, :, None])
        w[el] = np.matmul(pr["R"], v)[:, :, 0]
    if len(pr["giro_e"]):                                   # abraçadeiras que giram: girar_carga em lote
        antes = w[pr["giro_f"]]
        qg = np.matmul(np.swapaxes(pr["giro_R0"], 1, 2), antes[:, :, None])
        novo = np.matmul(pr["giro_R1"], qg)[:, :, 0]
        u = _ultimos(pr["giro_e"])
        w[pr["giro_e"][u]] = novo[u]
    return w


def _nodais(pr: dict, nod, juntas: dict, ligados: set) -> tuple[np.ndarray, np.ndarray]:
    """(nó da malha 0-based ou −1 se a junta não está ligada, vetores (k, 6)) das cargas nodais, na ordem do dict."""
    J, V = nod.arrays() if hasattr(nod, "arrays") else (list(nod), list(nod.values()))
    V = np.array(V, float).reshape(-1, 6)
    Ja = np.asarray(J)
    if "no_de" not in pr:                                  # junta inteira → nó da malha (−1 = sem barra ligada)
        ks = list(juntas)
        inteiras = all(isinstance(j, (int, np.integer)) and 0 <= j < 50 * len(ks) + 10 ** 6 for j in ks)
        no_de = None
        if inteiras and ks:
            no_de = np.full(max(ks) + 1, -1, np.int64)
            for j in ks:
                if j in ligados:
                    no_de[j] = juntas[j] - 1
        pr["no_de"] = no_de
    no_de = pr["no_de"]
    if no_de is not None and len(Ja) and Ja.dtype.kind in "iu" and Ja.min() >= 0 and Ja.max() < len(no_de):
        return no_de[Ja], V
    return np.array([juntas[j] - 1 if j in ligados else -1 for j in J], np.int64), V


class MalhaLeve:
    """Cargas de uma combinação sobre o molde, em arrays: F e pres (n, 6), w (m, 3), temp (m, 4). modelo() monta o
    Modelo completo (o mesmo de com_molde) quando alguém precisa dele."""

    def __init__(self, molde: dict, cg: dict, mapa: dict, titulo: str):
        pr = preparo(molde)
        mod = molde["modelo"]
        self.molde, self.mapa, self.titulo = molde, mapa, titulo
        n = len(mod.nos)
        juntas, ligados = mapa["juntas"], molde["ligados"]
        F, pres = np.zeros((n, 6)), np.zeros((n, 6))
        perdida = np.zeros(3)
        idx, val = _nodais(pr, cg["nodais"], juntas, ligados)
        for Fj in val[idx < 0]:                            # = aplicar_nodais: nó inativo, carga perdida (em ordem)
            perdida += Fj[:3]
        val, idx = val[idx >= 0], idx[idx >= 0]
        if len(idx):
            u = _ultimos(idx)
            F[idx[u]] = val[u][:, [0, 2, 1, 3, 5, 4]] * np.array([1.0, 1.0, -1.0, 1.0, 1.0, -1.0])
        for j, U in cg["recalques"].items():               # apoio local: no auxiliar (erros-26)
            pres[mapa.get("apoio_local", {}).get(juntas[j], juntas[j]) - 1] = (U[0], U[2], -U[1], U[3], U[5], -U[4])
        if cg.get("barra") is None:                        # cargas leves (sem as listas por barra): dos padrões
            nomes = tuple(nome for nome, _ in cg["casos"])
            est = estrutura_casos(pr, molde["sap"], nomes, bool(cg["peso"]), cg["pesos"])
            coef = np.array([fc for _, fc in cg["casos"]] + [cg["peso"]], float)
        else:
            est, coef = estrutura_cg(pr, cg), np.ones(1)
        self.w = cargas_distribuidas(pr, est, coef)
        self.dw = cargas_distribuidas(pr, est, coef, "var")         # carga linear (Δw); zeros se tudo uniforme
        temp = pr["t0"].copy()                             # deformação imposta (= mastan_cargas.temperatura)
        temp[pr["el"]] = 0.0
        barras = molde["barras"]
        for f, e in cg["deformacoes"].items():
            if e and f in barras:
                temp[np.asarray(barras[f][0], int) - 1] = (e, 0.0, 0.0, 1.0)
        for f in cg.get("curvaturas", {}):                 # gradiente (erros-16): = mastan_cargas.temperatura
            from nucleo.sap import mastan_cargas as MC
            if f in barras:
                temp[np.asarray(barras[f][0], int) - 1] = MC.temperatura(cg, f, barras[f][1])
        for f in pr["frames"]:                             # forças pontuais, na ordem das barras do molde
            if f not in cg["pontuais"]:
                continue
            _, _, cortes, nos_b = barras[f]
            for x, Fp in cg["pontuais"][f]:
                k = int(np.argmin([abs(cc - x) for cc in cortes]))
                Fm = SAP_PARA_MASTAN @ Fp
                F[nos_b[k] - 1] = np.add(F[nos_b[k] - 1], [Fm[0], Fm[1], Fm[2], 0.0, 0.0, 0.0])
        if cg["recalques"] and mapa.get("molas"):           # recalque em GDL com mola: pela mola (erros-16)
            from nucleo.molas_no import recalque_pela_mola
            recalque_pela_mola(mapa, F, pres, pr["restr"].reshape(-1, 6))
        self.F, self.pres, self.temp = F, pres, temp
        for k in ("F", "pres", "temp", "w", "dw"):
            setattr(self, k, compacto(getattr(self, k)))
        mapa["carga_perdida"] = perdida.tolist()
        mapa["recalques"] = len(cg["recalques"])
        self._modelo = None

    def escala_cargas(self) -> float:
        """max(|Fx|, |Fy|, |Fz|, 1) dos nós — a escala da tolerância dos cabos (nucleo.cabos.executar_cabos)."""
        return max(float(np.abs(self.F[:, :3]).max(initial=0.0)), 1.0)

    def restricoes(self) -> np.ndarray:
        """(n, 6) bool — apoios da malha (os do molde; a combinação não muda apoio)."""
        return preparo(self.molde)["restr"].reshape(-1, 6)

    def geometria(self):
        """O Modelo do molde: só a geometria vale (nós, elementos, seções, apoios); as cargas são de outra
        combinação."""
        return self.molde["modelo"]

    def resolver_1a(self, tipo: str = "1a-elastica"):
        """1ª ordem do solver interno com as cargas em arrays (nucleo.solver_rapido.resolver_1a_arrays)."""
        from nucleo import solver_lote as SL, solver_rapido as SR
        pr = preparo(self.molde)
        mod = self.molde["modelo"]
        if not SL.pode(mod):                               # mola na ponta da barra (erros-16): barra a barra
            from nucleo.solver import resolver_1a_ordem
            return resolver_1a_ordem(self.modelo(guardar=False), tipo)
        est = SL.estrutura(mod, pr["chave"])
        plano = (pr["plano_geo"] and not (self.F[:, 2:5].any() or self.pres[:, 2:5].any())
                 and not SL.carga_fora_do_plano(mod, self.w, self.dw, self.temp))
        restr = pr["restr"].copy()
        if plano:
            for g in (2, 3, 4):
                restr[g::6] = True
        from nucleo.temperatura_barra import arrays
        tmp = arrays(self.temp)
        return SR.resolver_1a_arrays(mod, est, restr, self.F.reshape(-1).copy(), self.pres.reshape(-1), self.w,
                                     tmp, tipo, self.dw if self.dw.any() else None)

    def modelo(self, guardar: bool = True):
        """O Modelo completo da combinação (o mesmo de com_molde), montado uma vez. guardar=False: o guardado, se
        houver, ou um novo que não fica na malha leve (r37: flambagem de muitas combinações, ~33 MB cada no galpão
        de 16 mil elementos)."""
        if self._modelo is not None:
            return self._modelo
        mod = self.molde["modelo"].copia()
        mod.titulo = self.titulo
        for no, c, r in zip(mod.nos, self.F.tolist(), self.pres.tolist()):
            no.carga, no.recalque = tuple(c), tuple(r)
        for b, w, dw, t in zip(mod.barras, self.w.tolist(), self.dw.tolist(), self.temp.tolist()):
            b.carga_unif, b.carga_var, b.temperatura = tuple(w), tuple(dw), tuple(t)
        if guardar:
            self._modelo = mod
        return mod


def completo(mod):
    """Modelo completo: o próprio, ou o da malha leve."""
    return mod.modelo() if isinstance(mod, MalhaLeve) else mod
