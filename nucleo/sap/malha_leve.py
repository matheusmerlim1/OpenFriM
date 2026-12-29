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

import copy

import numpy as np

from nucleo.sap.constantes import SAP_PARA_MASTAN
# r51 (organização): cargas distribuídas em lote em nucleo/sap/malha_leve_estrutura
from nucleo.sap.malha_leve_estrutura import (_bloco, _bloco_est, _estrutura, _estrutura_arrays,  # noqa: F401
                                             _juntar, _medias, estrutura_casos, estrutura_cg)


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
        "t0": _t0(mod),
        "restr": np.array([r for no in mod.nos for r in no.restricao], bool).reshape(-1),
        "plano_geo": SL.plano_geometrico(mod),
        "giro_e": np.array([g[0] for g in giros], int) - 1, "giro_f": np.array([g[1] for g in giros], int) - 1,
        "giro_R0": np.array([g[2] for g in giros], float).reshape(-1, 3, 3),
        "giro_R1": np.array([g[3] for g in giros], float).reshape(-1, 3, 3),
        "chave": SL.chave(mod, SL._liberados(mod, molas=True)), "frames": list(molde["barras"])}
    return pr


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
        if (cg.get("distorcoes") or cg.get("curv_var")) and temp.shape[1] == 4:   # distorção/torção (erros-47)
            from nucleo.temperatura_barra import matriz
            temp = matriz(temp)
        temp[pr["el"]] = 0.0
        barras = molde["barras"]
        nt = temp.shape[1]
        for f, e in cg["deformacoes"].items():
            if e and f in barras:
                temp[np.asarray(barras[f][0], int) - 1] = (e, 0.0, 0.0, 1.0) + (0.0,) * (nt - 4)
        for f in {**cg.get("curvaturas", {}), **cg.get("distorcoes", {})}:   # = mastan_cargas.aplicar_barra
            from nucleo.sap import mastan_cargas as MC
            from nucleo.sap.curvatura_linear import rigidos, temperaturas
            if f in barras:
                ids, R, cortes = barras[f][0], barras[f][1], barras[f][2]
                tps = temperaturas(cg, f, R, cortes, len(ids), MC.temperatura(cg, f, R), rigidos(molde["modelo"], ids))
                for e, t in zip(ids, tps):
                    temp[e - 1] = tuple(t) + (0.0,) * (nt - len(t))
        for f in pr["frames"]:                             # forças pontuais, na ordem das barras do molde
            if f not in cg["pontuais"]:
                continue
            _, _, cortes, nos_b = barras[f]
            for x, Fp in cg["pontuais"][f]:
                k = int(np.argmin([abs(cc - x) for cc in cortes]))
                Fm = SAP_PARA_MASTAN @ Fp
                F[nos_b[k] - 1] = np.add(F[nos_b[k] - 1], [Fm[0], Fm[1], Fm[2], 0.0, 0.0, 0.0])
            for x, M in cg.get("momentos", {}).get(f, []):     # erros-37: = mastan_cargas.aplicar_pontuais
                k = int(np.argmin([abs(cc - x) for cc in cortes]))
                Mm = SAP_PARA_MASTAN @ M
                F[nos_b[k] - 1] = np.add(F[nos_b[k] - 1], [0.0, 0.0, 0.0, Mm[0], Mm[1], Mm[2]])
        if cg["recalques"] and mapa.get("molas"):           # recalque em GDL com mola: pela mola (erros-16)
            from nucleo.molas_no import recalque_pela_mola
            recalque_pela_mola(mapa, F, pres, pr["restr"].reshape(-1, 6))
        if mod.cascas:                                     # r53: cargas das cascas, por último (= montar_mastan)
            from nucleo.sap.malha_leve_casca import preparo as preparo_casca, somar
            somar(preparo_casca(molde, molde["sap"]), cg["casca"], F)
            from nucleo.sap.temperatura_area import forcas as forcas_temp    # erros-35: = montar_mastan
            Ft = forcas_temp(mod, mapa, cg.get("casca_temp"))
            if Ft is not None:
                F += Ft
        self.F, self.pres, self.temp = F, pres, temp
        for k in ("F", "pres", "temp", "w", "dw"):
            setattr(self, k, compacto(getattr(self, k)))
        mapa["carga_perdida"] = perdida.tolist()
        mapa["recalques"] = len(cg["recalques"])
        if cg.get("momentos_dist"):                          # erros-38: = montar_mastan
            mapa["momento_dist"] = cg["momentos_dist"]
        self._modelo = None

    def escala_cargas(self) -> float:
        """max(|Fx|, |Fy|, |Fz|, 1) dos nós — a escala da tolerância dos cabos (nucleo.cabos.executar_cabos)."""
        return max(float(np.abs(self.F[:, :3]).max(initial=0.0)), 1.0)

    def restricoes(self) -> np.ndarray:
        """(n, 6) bool — apoios da malha (os do molde; a combinação não muda apoio)."""
        return preparo(self.molde)["restr"].reshape(-1, 6)

    def pode_lote(self) -> bool:
        """solver_lote.pode do Modelo do molde, guardado no molde (r55: as combinações da mesma malha têm o MESMO
        Modelo do molde — o laço por todas as pontas de barra de solver_molas_ponta.tem rodava 1× por combinação:
        andaime de 12 mil barras, 18 ms × 20 combinações no F5). Vale enquanto o Modelo do molde for o mesmo."""
        from nucleo import solver_lote as SL
        geo = self.molde["modelo"]
        g = self.molde.get("_pode_lote")
        if g is None or g[0] is not geo:
            g = self.molde["_pode_lote"] = (geo, SL.pode(geo))
        return g[1]

    def geometria(self):
        """O Modelo do molde: só a geometria vale (nós, elementos, seções, apoios); as cargas são de outra
        combinação."""
        return self.molde["modelo"]

    def resolver_1a(self, tipo: str = "1a-elastica"):
        """1ª ordem do solver interno com as cargas em arrays (nucleo.solver_rapido.resolver_1a_arrays)."""
        from nucleo import solver_lote as SL, solver_rapido as SR
        pr = preparo(self.molde)
        mod = self.molde["modelo"]
        if mod.cascas:                                     # r53: cascas — K, livres e fatoração do molde
            from nucleo import solver_casca_cache as SCC
            from nucleo.solver_montagem import resolver_1a
            if "_sistema" not in pr:
                pr["_sistema"] = SCC.Chave()               # do molde: o sistema sai junto com ele
            return resolver_1a(self._modelo_leitura(), tipo, sistema=SCC.sistema(pr["_sistema"]))
        if not self.pode_lote():                           # mola na ponta da barra (erros-16): barra a barra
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
        mod = self._com_cargas(self.molde["modelo"].copia())
        if guardar:
            self._modelo = mod
        return mod

    def _modelo_leitura(self):
        """O Modelo da combinação para quem SÓ LÊ (solver_montagem.resolver_1a das cascas, r53): nós e barras
        próprios (com as cargas), as outras listas (cascas, vínculos, diafragmas, molas) as do molde, sem cópia —
        o deepcopy das 45 312 cascas do galpão levava ~0,35 s por combinação. O guardado, se houver."""
        if self._modelo is not None:
            return self._modelo
        from nucleo.modelo import _rasas
        base = self.molde["modelo"]
        mod = copy.copy(base)
        mod.nos, mod.barras, mod.resultados = _rasas(base.nos), _rasas(base.barras), list(base.resultados)
        return self._com_cargas(mod)

    def _com_cargas(self, mod):
        """mod (cópia da malha do molde) com o título e as cargas da combinação."""
        mod.titulo = self.titulo
        for no, c, r in zip(mod.nos, self.F.tolist(), self.pres.tolist()):
            no.carga, no.recalque = tuple(c), tuple(r)
        for b, w, dw, t in zip(mod.barras, self.w.tolist(), self.dw.tolist(), self.temp.tolist()):
            b.carga_unif, b.carga_var, b.temperatura = tuple(w), tuple(dw), tuple(t)
        return mod


def _t0(mod) -> np.ndarray:
    """Barra.temperatura da malha do molde: (m, 4), ou (m, 7) se alguma tem distorção/torção (erros-47)."""
    from nucleo.temperatura_barra import matriz
    t = matriz([b.temperatura for b in mod.barras])
    return t if t[:, 4:].any() else t[:, :4].copy()


def completo(mod):
    """Modelo completo: o próprio, ou o da malha leve."""
    return mod.modelo() if isinstance(mod, MalhaLeve) else mod
