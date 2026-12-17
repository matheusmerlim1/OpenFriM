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
        "t0": np.array([b.temperatura for b in mod.barras], float).reshape(-1, 4),
        "restr": np.array([r for no in mod.nos for r in no.restricao], bool).reshape(-1),
        "plano_geo": (SL.pode(mod) and all(no.z == 0 for no in mod.nos)
                      and all(abs(np.sin(2 * b.beta)) < 1e-9 for b in mod.barras)),
        "giro_e": np.array([g[0] for g in giros], int) - 1, "giro_f": np.array([g[1] for g in giros], int) - 1,
        "giro_R0": np.array([g[2] for g in giros], float).reshape(-1, 3, 3),
        "giro_R1": np.array([g[3] for g in giros], float).reshape(-1, 3, 3),
        "chave": SL.chave(mod, SL._liberados(mod)), "frames": list(molde["barras"])}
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


def cargas_distribuidas(pr: dict, cg: dict, n_el: int) -> np.ndarray:
    """(m, 3) carga uniforme local de cada elemento — aplicar_barra (carga_trecho) + giro das abraçadeiras."""
    w = pr["w0"].copy()
    el, a, c, slot = pr["el"], pr["a"], pr["c"], pr["slot"]
    q = np.zeros((len(el), 3))
    if len(el):
        # entradas (barra, i) e trechos de cada barra com carga — os elementos da barra usam todas, na ordem
        ent_slot, ent_i, dvec, trs = [], [], [], []
        quais = {}
        for k, f in enumerate(pr["frames"]):
            lst = cg["barra"].get(f)
            if lst:
                quais[k] = len(lst)
                for i, (dv, tr) in enumerate(lst):
                    ent_slot.append(k)
                    ent_i.append(i)
                    dvec.append(dv)
                    trs.append(tr)
        if ent_slot:
            T = max(len(t) for t in trs)
            tra = np.zeros((len(trs), T, 4))
            nt = np.array([len(t) for t in trs], int)
            for k, t in enumerate(trs):
                if t:
                    tra[k, :len(t)] = t
            ent_slot, ent_i = np.array(ent_slot, int), np.array(ent_i, int)
            dvec = np.array(dvec, float).reshape(-1, 3)
            # cada elemento × cada entrada da sua barra
            primeiro = np.full(len(pr["frames"]), -1, int)
            ordem = np.arange(len(ent_slot))
            novo = np.r_[True, ent_slot[1:] != ent_slot[:-1]]
            primeiro[ent_slot[novo]] = ordem[novo]
            cont = np.zeros(len(pr["frames"]), int)
            cont[list(quais)] = list(quais.values())
            n_por_el = cont[slot]
            e_rep = np.repeat(np.arange(len(el)), n_por_el)
            off = np.arange(len(e_rep)) - np.repeat(np.cumsum(n_por_el) - n_por_el, n_por_el)
            ent = primeiro[slot[e_rep]] + off
            mt = _medias(a[e_rep], c[e_rep], tra[ent], nt[ent])
            for i in range(int(ent_i.max()) + 1):        # q += dvec·média, entrada a entrada, na ordem da lista
                sel = ent_i[ent] == i
                qi = np.zeros((len(el), 3))
                qi[e_rep[sel]] = dvec[ent[sel]] * mt[sel][:, None]
                q = q + qi                                  # sem entrada: + 0,0 (q nunca é −0,0)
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
        n, m = len(mod.nos), len(mod.barras)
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
        for j, U in cg["recalques"].items():
            pres[juntas[j] - 1] = (U[0], U[2], -U[1], U[3], U[5], -U[4])
        self.w = cargas_distribuidas(pr, cg, m)
        temp = pr["t0"].copy()                             # deformação imposta (= mastan_cargas.temperatura)
        temp[pr["el"]] = 0.0
        barras = molde["barras"]
        for f, e in cg["deformacoes"].items():
            if e and f in barras:
                temp[np.asarray(barras[f][0], int) - 1] = (e, 0.0, 0.0, 1.0)
        for f in pr["frames"]:                             # forças pontuais, na ordem das barras do molde
            if f not in cg["pontuais"]:
                continue
            _, _, cortes, nos_b = barras[f]
            for x, Fp in cg["pontuais"][f]:
                k = int(np.argmin([abs(cc - x) for cc in cortes]))
                Fm = SAP_PARA_MASTAN @ Fp
                F[nos_b[k] - 1] = np.add(F[nos_b[k] - 1], [Fm[0], Fm[1], Fm[2], 0.0, 0.0, 0.0])
        self.F, self.pres, self.temp = F, pres, temp
        mapa["carga_perdida"] = perdida.tolist()
        mapa["recalques"] = len(cg["recalques"])
        self._modelo = None

    def escala_cargas(self) -> float:
        """max(|Fx|, |Fy|, |Fz|, 1) dos nós — a escala da tolerância dos cabos (nucleo.cabos.executar_cabos)."""
        return max(float(np.abs(self.F[:, :3]).max(initial=0.0)), 1.0)

    def geometria(self):
        """O Modelo do molde: só a geometria vale (nós, elementos, seções, apoios); as cargas são de outra combinação."""
        return self.molde["modelo"]

    def resolver_1a(self, tipo: str = "1a-elastica"):
        """1ª ordem do solver interno com as cargas em arrays (nucleo.solver_rapido.resolver_1a_arrays)."""
        from nucleo import solver_lote as SL, solver_rapido as SR
        pr = preparo(self.molde)
        mod = self.molde["modelo"]
        est = SL.estrutura(mod, pr["chave"])
        plano = pr["plano_geo"] and not (self.F[:, 2:5].any() or self.pres[:, 2:5].any())
        restr = pr["restr"].copy()
        if plano:
            for g in (2, 3, 4):
                restr[g::6] = True
        tmp = self.temp[:, 0] * self.temp[:, 3]
        return SR.resolver_1a_arrays(mod, est, restr, self.F.reshape(-1).copy(), self.pres.reshape(-1), self.w,
                                     tmp, tipo)

    def modelo(self):
        """O Modelo completo da combinação (o mesmo de com_molde), montado uma vez."""
        if self._modelo is None:
            mod = self.molde["modelo"].copia()
            mod.titulo = self.titulo
            for no, c, r in zip(mod.nos, self.F.tolist(), self.pres.tolist()):
                no.carga, no.recalque = tuple(c), tuple(r)
            for b, w, t in zip(mod.barras, self.w.tolist(), self.temp.tolist()):
                b.carga_unif, b.temperatura = tuple(w), tuple(t)
            self._modelo = mod
        return self._modelo


def completo(mod):
    """Modelo completo: o próprio, ou o da malha leve."""
    return mod.modelo() if isinstance(mod, MalhaLeve) else mod
