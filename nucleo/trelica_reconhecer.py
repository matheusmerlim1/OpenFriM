"""Reconhece uma Treliça (tipo "linha" de nucleo/trelica3d.py) num conjunto de barras soltas — por exemplo os vários
membros estruturais que vêm do SOLIDWORKS (um por perfil, linhas partidas em pedaços) — para combiná-las numa
feature Treliça editável (pedido de 18/dez).

Método: as barras colineares que se tocam viram LINHAS contínuas (banzo partido em vários segmentos = uma linha);
os banzos são 2 (plana), 3 (triângulo) ou 4 (retângulo/caixão) linhas paralelas de mesmo comprimento; o eixo passa
no centro deles. Estações (onde montantes/diagonais tocam os banzos) têm de ser igualmente espaçadas (passo). A
seção (b × h e giro), as pontas fechadas no eixo (pino) e o recuo saem da geometria; o padrão das diagonais, as
faces com diagonal e o travamento em planta saem de GERAR a treliça com cada combinação (nucleo/trelica_geo.py) e
comparar com as linhas reais — só vale se TODAS as linhas baterem (tolerância TOL em mm). Perfis, giro, ponto no nó
e excentricidade por função: nucleo/trelica_reconhecer_perfis.py. Se não bater, ValueError com o motivo — nada é
criado."""
from __future__ import annotations

import itertools
import math

import numpy as np

from nucleo import trelica_geo as TG

TOL = 2.0                 # mm: geometria vinda do SOLIDWORKS (pontas que não fecham no milímetro)
PARALELO = 1e-3           # |sen| entre direções paralelas


class Falha(ValueError):
    """Não é uma treliça regular (o texto diz por quê)."""


def _un(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _canon(d):
    """Direção com sinal fixo (1ª componente relevante positiva) — linhas paralelas ficam com o mesmo vetor."""
    k = int(np.argmax(np.abs(d) > 1e-6))
    return d if d[k] > 0 else -d


def _candidatos(A, B, D, Lk, tol: float) -> list[np.ndarray]:
    """Por segmento i: índices k > i paralelos a ele (mesmo teste de fundir) e com as caixas envolventes, alargadas
    de 1,5·tol, se tocando (18/dez, tempo: só esses podem juntar — ponto do segmento k a ≤ tol da reta de i e dentro
    do trecho de i ± tol fica a ≤ tol·√2 de i). Em blocos de linhas (memória limitada)."""
    lo, hi = np.minimum(A, B) - 1.5 * tol, np.maximum(A, B) + 1.5 * tol
    n, out = len(A), []
    bloco = max(1, 2_000_000 // max(n, 1))
    for i0 in range(0, n, bloco):
        i1 = min(n, i0 + bloco)
        par = np.linalg.norm(np.cross(D[None, :, :], D[i0:i1, None, :]), axis=-1) < \
            np.maximum(PARALELO, 2 * tol / np.minimum(Lk[None, :], Lk[i0:i1, None]))
        par &= np.arange(n)[None, :] > np.arange(i0, i1)[:, None]
        par &= np.all(lo[None, :, :] <= hi[i0:i1, None, :], axis=-1) & np.all(hi[None, :, :] >= lo[i0:i1, None, :], axis=-1)
        out += [np.where(linha)[0] for linha in par]
    return out


def fundir(segs, tol: float = TOL) -> list[dict]:
    """Segmentos (a, b) → linhas contínuas {"a", "b", "idx": [índices], "u"}: colineares que se tocam/sobrepõem."""
    A = np.array([s[0] for s in segs], float).reshape(-1, 3)
    B = np.array([s[1] for s in segs], float).reshape(-1, 3)
    n = len(A)
    if not n:
        return []
    D = np.array([_canon(_un(b - a)) for a, b in zip(A, B)])
    pai = list(range(n))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    Lk = np.linalg.norm(B - A, axis=1)
    cands = _candidatos(A, B, D, Lk, tol)
    for i in range(n):
        ks = cands[i]                                          # paralelos e perto (os únicos que podem juntar)
        if not len(ks):
            continue
        u = D[i]
        da, db = A[ks] - A[i], B[ks] - A[i]
        perp = np.maximum(np.linalg.norm(da - np.outer(da @ u, u), axis=1),
                          np.linalg.norm(db - np.outer(db @ u, u), axis=1))
        for P in (A, B):                                       # e as pontas de i na reta de cada uma
            w = P[i] - A[ks]
            perp = np.maximum(perp, np.linalg.norm(w - (w * D[ks]).sum(axis=1)[:, None] * D[ks], axis=1))
        s0i, s1i = sorted((0.0, float((B[i] - A[i]) @ u)))
        lo, hi = np.minimum(da @ u, db @ u), np.maximum(da @ u, db @ u)
        junta = (perp <= tol) & (lo <= s1i + tol) & (hi >= s0i - tol)
        for k in ks[junta]:
            pai[raiz(int(k))] = raiz(i)
    grupos: dict = {}
    for i in range(n):
        grupos.setdefault(raiz(i), []).append(i)
    out = []
    for idx in grupos.values():
        k0 = max(idx, key=lambda k: np.linalg.norm(B[k] - A[k]))
        u = D[k0]
        P = np.vstack([A[idx], B[idx]])
        s = (P - A[k0]) @ u
        out.append({"a": P[int(np.argmin(s))], "b": P[int(np.argmax(s))], "idx": idx, "u": u})
    return out


def _vetores(linhas) -> np.ndarray:
    return np.array([np.r_[ln["a"], ln["b"]] for ln in linhas], float).reshape(-1, 6)


def iguais(G: np.ndarray, O: np.ndarray, tol: float = TOL) -> tuple[bool, list[int]]:
    """Os dois conjuntos de linhas (n, 6) são os mesmos (pontas a menos de tol, em qualquer sentido)? Devolve também
    as linhas de O que não estão em G."""
    from scipy.spatial import cKDTree
    if not len(G) or not len(O):
        return len(G) == len(O), list(range(len(O)))
    lim = tol * math.sqrt(2)
    tg = cKDTree(np.vstack([G, np.c_[G[:, 3:], G[:, :3]]]))
    to = cKDTree(np.vstack([O, np.c_[O[:, 3:], O[:, :3]]]))
    sobra_o = [k for k, d in enumerate(tg.query(O)[0]) if d > lim]
    falta_g = int((to.query(G)[0] > lim).sum())
    return len(G) == len(O) and not sobra_o and not falta_g, sobra_o


def _secoes(n: int, r2: np.ndarray, tol: float) -> list[tuple[float, float, float]]:
    """(giro, b, h) candidatos para os banzos nas posições r2 (y, z em relação ao eixo), giro mais perto de 0 antes."""
    def norm(t):
        t = (math.degrees(t) + 180.0) % 360.0 - 180.0
        return 180.0 if abs(t + 180.0) < 1e-9 else round(t, 6)
    cand = []
    if n == 2:
        v = r2[0]
        h = 2 * float(np.linalg.norm(v))
        cand = [(norm(math.atan2(-w[0], w[1])), 0.0, h) for w in (v, -v)]
    elif n == 3:
        for k in range(3):
            ap, o1, o2 = r2[k], r2[(k + 1) % 3], r2[(k + 2) % 3]
            if abs(np.linalg.norm(o1 - ap) - np.linalg.norm(o2 - ap)) > tol:
                continue
            cand.append((norm(math.atan2(-ap[0], ap[1])), float(np.linalg.norm(o1 - o2)), 1.5 * float(np.linalg.norm(ap))))
    elif n == 4:
        ordem = sorted(range(4), key=lambda k: math.atan2(r2[k][1], r2[k][0]))
        p = r2[ordem]
        e = [p[(k + 1) % 4] - p[k] for k in range(4)]
        if abs(np.linalg.norm(e[0]) - np.linalg.norm(e[2])) > tol or \
                abs(np.linalg.norm(e[1]) - np.linalg.norm(e[3])) > tol or \
                abs(float(e[0] @ e[1])) > tol * max(np.linalg.norm(e[0]), np.linalg.norm(e[1]), 1.0):
            raise Falha("os 4 banzos não formam um retângulo na seção")
        for d, outro in ((e[0], e[1]), (-e[0], e[1]), (e[1], e[0]), (-e[1], e[0])):
            cand.append((norm(math.atan2(d[1], d[0])), float(np.linalg.norm(d)), float(np.linalg.norm(outro))))
    return sorted(cand, key=lambda c: abs(c[0]))


def _estacoes(vals, tol):
    vals = sorted(vals)
    grupos = [[vals[0]]] if vals else []
    for v in vals[1:]:
        if v - grupos[-1][-1] <= tol:
            grupos[-1].append(v)
        else:
            grupos.append([v])
    return [float(np.mean(g)) for g in grupos]


def _pontas(itens, cantos, eixo_p, u, tol):
    """Ponto A do eixo onde os n banzos de uma ponta convergem (pino), ou None; e os índices dessas barras. itens =
    [(a, b, [índices dos segmentos])] — as linhas contínuas e cada segmento solto."""
    achados = {}
    for a, b, k in itens:
        for p, q in ((a, b), (b, a)):
            if min(np.linalg.norm(p - c) for c in cantos) > tol:
                continue
            w = q - eixo_p
            if np.linalg.norm(w - (w @ u) * u) <= tol and np.linalg.norm(q - p) > tol:
                achados.setdefault(tuple(np.round(q / tol)), []).append((k, q, p))
    for v in achados.values():
        if len({tuple(np.round(p, 0)) for _, _, p in v}) == len(cantos):
            return np.mean([q for _, q, _ in v], axis=0), [i for k, _, _ in v for i in k]
    return None, []


def _tentar(segs, linhas, banzos, tol, planas: bool = True):
    """Uma hipótese de eixo (banzos = índices de linhas paralelas). Devolve o resultado ou levanta Falha.
    planas=False: barras dos cantos até o centro da PRÓPRIA seção da ponta não contam como ponta fechada (podem ser
    o X do travamento em planta partido no meio)."""
    n = len(banzos)
    if n not in (2, 3, 4):
        raise Falha(f"{n} linhas paralelas como banzos — a treliça tem 2, 3 ou 4 banzos")
    u = linhas[banzos[0]]["u"]
    O = linhas[banzos[0]]["a"]
    s0 = [min((linhas[k]["a"] - O) @ u, (linhas[k]["b"] - O) @ u) for k in banzos]
    s1 = [max((linhas[k]["a"] - O) @ u, (linhas[k]["b"] - O) @ u) for k in banzos]
    if max(s0) - min(s0) > tol or max(s1) - min(s1) > tol:
        raise Falha("os banzos não começam e terminam na mesma seção (banzos desencontrados ou seção variável — "
                    "só treliça de seção constante)")
    S0, S1 = float(np.mean(s0)), float(np.mean(s1))
    w = [(linhas[k]["a"] - O) - ((linhas[k]["a"] - O) @ u) * u for k in banzos]
    wc = np.mean(w, axis=0)
    r = [x - wc for x in w]
    eixo = O + wc
    c0, c1 = [eixo + x + S0 * u for x in r], [eixo + x + S1 * u for x in r]
    nos_banzo = {k for b in banzos for k in linhas[b]["idx"]}
    itens = [(ln["a"], ln["b"], ln["idx"]) for ln in linhas] + [(a, b, [k]) for k, (a, b) in enumerate(segs)]
    A0, ini = _pontas(itens, c0, eixo, u, tol)
    A1, fim = _pontas(itens, c1, eixo, u, tol)
    if not planas:
        if A0 is not None and abs(float((A0 - O) @ u) - S0) <= tol:
            A0, ini = None, []
        if A1 is not None and abs(float((A1 - O) @ u) - S1) <= tol:
            A1, fim = None, []
    fora = nos_banzo | set(ini) | set(fim)
    pts = [p for k, s in enumerate(segs) if k not in fora for p in s
           if min(np.linalg.norm((p - c) - ((p - c) @ u) * u) for c in c0) <= tol]
    st = _estacoes([float((p - O) @ u) for p in pts] + [S0, S1], tol)
    if st[0] < S0 - tol or st[-1] > S1 + tol:
        raise Falha("há barras além das pontas dos banzos")
    m = len(st) - 1
    if m < 1:
        raise Falha("sem montantes nem diagonais ligando os banzos")
    passo = (S1 - S0) / m
    desvio = max(abs(s - (S0 + k * passo)) for k, s in enumerate(st))
    if desvio > tol:
        vaos = np.diff(st)
        raise Falha(f"passo irregular: painéis de {vaos.min():.0f} a {vaos.max():.0f} mm (a treliça precisa de "
                    "painéis iguais)")
    return {"n": n, "u": u, "S0": S0, "S1": S1, "eixo": eixo, "r": r, "m": m, "passo": passo, "A0": A0, "A1": A1,
            "c0": c0, "c1": c1, "pontas": set(ini) | set(fim)}


def _planta_obs(linhas, h, tol):
    """Linhas de travamento em planta observadas (⟂ ao eixo, ligando cantos opostos da seção) → {estação: n}."""
    out, idx = {}, []
    if h["n"] != 4:
        return out, idx
    diag = float(np.linalg.norm(h["r"][0] - h["r"][2]))
    for k, ln in enumerate(linhas):
        d = ln["b"] - ln["a"]
        if set(ln["idx"]) & h["pontas"]:
            continue
        if abs(float(_un(d) @ h["u"])) < max(PARALELO, 2 * tol / float(np.linalg.norm(d))) and abs(float(np.linalg.norm(d)) - diag) <= 2 * tol:
            est = round((float((ln["a"] - h["eixo"]) @ h["u"]) - h["S0"]) / h["passo"])
            out[est] = out.get(est, 0) + 1
            idx.append(k)
    return out, idx


def _planta(cont: dict, m: int) -> tuple[str, int]:
    if not cont:
        return "nenhum", 1
    if any(v != 2 for v in cont.values()):
        raise Falha("travamento em planta incompleto (cada nível tem um X de duas barras)")
    ks = sorted(cont)
    if ks == [0, m]:
        return "extremos", 1
    if ks == list(range(m + 1)):
        return "todos", 1
    for N in range(2, m + 1):
        if ks == sorted({*range(0, m + 1, N), m}):
            return "passo", N
    raise Falha(f"travamento em planta em níveis irregulares ({', '.join(map(str, ks))})")


def geometria(segs, tol: float = TOL, banzos_dica=None) -> dict:
    """Parâmetros geométricos da treliça formada pelos segmentos [(a, b)]: {"a", "b" (linha do eixo), "par":
    {tubos, b0, h0, painel, padrao, rot, faces_d, planta, planta_n, pontas, recuo0, recuo1}, "segs": segmentos
    gerados (a, b, papel)}. banzos_dica: índices de segmentos que são banzo (marcador do SOLIDWORKS). Falha se não
    for uma treliça regular."""
    segs = [(np.asarray(a, float), np.asarray(b, float)) for a, b in segs]
    segs = [s for s in segs if np.linalg.norm(s[1] - s[0]) > tol]
    if len(segs) < 3:
        raise Falha("escolha as barras da treliça (banzos, montantes e diagonais)")
    linhas = fundir(segs, tol)
    classes: list = []
    for k, ln in enumerate(linhas):
        L = float(np.linalg.norm(ln["b"] - ln["a"]))
        c = next((c for c in classes if np.linalg.norm(np.cross(linhas[c[0]]["u"], ln["u"])) < max(PARALELO, 2 * tol / L)),
                 None)
        c.append(k) if c is not None else classes.append([k])
    comp = {id(c): sum(np.linalg.norm(linhas[k]["b"] - linhas[k]["a"]) for k in c) for c in classes}
    dica = set(banzos_dica or [])
    classes.sort(key=lambda c: (not any(set(linhas[k]["idx"]) & dica for k in c), -comp[id(c)]))
    O = _vetores(linhas)
    motivos = []
    for c in classes[:6]:
        for planas in (True, False):
            try:
                return _encaixar(segs, linhas, O, _tentar(segs, linhas, c, tol, planas), tol)
            except Falha as ex:
                motivos.append(str(ex))
    raise Falha(motivos[0] if motivos else "não há banzos (linhas paralelas)")


def _encaixar(segs, linhas, O, h, tol) -> dict:
    """Acha padrão, faces, giro/sentido e planta que geram EXATAMENTE as linhas observadas."""
    cont, idx_pl = _planta_obs(linhas, h, tol)
    sem_pl = np.delete(O, idx_pl, axis=0) if idx_pl else O
    planta, planta_n = _planta(cont, h["m"])
    sobra_min = None
    for sg in (1.0, -1.0):
        u = h["u"] * sg
        e1, e2, e3 = TG.base_local(u)
        r2 = np.array([[x @ e2, x @ e3] for x in h["r"]])
        lo, hi = (h["S0"], h["S1"]) if sg > 0 else (h["S1"], h["S0"])
        ini, fim = h["eixo"] + lo * h["u"], h["eixo"] + hi * h["u"]
        Ai, Af = (h["A0"], h["A1"]) if sg > 0 else (h["A1"], h["A0"])
        a = Ai if Ai is not None else ini
        b = Af if Af is not None else fim
        rec0, rec1 = float((ini - a) @ u), float((b - fim) @ u)
        pontas = {(True, True): "ambas", (True, False): "inicio", (False, True): "fim", (False, False): "nenhuma"}[
            (Ai is not None, Af is not None)]
        for rot, b0, h0 in _secoes(h["n"], r2, tol):
            for padrao in TG.PADROES:
                for faces, mp in itertools.product(TG.FACES if h["n"] >= 3 else ("todas",), (True, False)):
                    par = dict(tubos=h["n"], b0=b0 or 600.0, h0=h0, b1=0.0, h1=0.0, painel=h["passo"], padrao=padrao,
                               rot=rot, faces_d=faces, planta="nenhum", planta_n=1, pontas=pontas, recuo0=rec0,
                               recuo1=rec1, mont_pontas=mp)
                    try:
                        g = gerar(a, b, par)
                    except ValueError:
                        continue
                    G = _vetores(fundir([(x, y) for x, y, _ in g], tol))
                    ok, sobra = iguais(G, sem_pl, tol)
                    if not ok:
                        if sobra_min is None or len(sobra) < len(sobra_min):
                            sobra_min = sobra
                        continue
                    par.update(planta=planta, planta_n=planta_n)
                    g = gerar(a, b, par)
                    ok, _ = iguais(_vetores(fundir([(x, y) for x, y, _ in g], tol)), O, tol)
                    if ok:
                        return _no_banzo_de_baixo({"a": np.asarray(a, float), "b": np.asarray(b, float), "par": par,
                                                   "segs": g}, O, tol)
    raise Falha("as diagonais/montantes não seguem um padrão da Treliça (X, Warren, Pratt, Howe, simples ou Warren "
                "com montantes) em faces iguais" + (f" — {len(sobra_min)} linha(s) fora do padrão" if sobra_min else ""))


def _no_banzo_de_baixo(r: dict, O, tol) -> dict:
    """Treliça plana deitada, pontas abertas: a linha vai para o banzo de BAIXO (ref_h "baixo", 22/dez) — mudar a
    altura no painel sobe só o banzo de cima, o de baixo (apoiado nas colunas) fica. Só se gerar igual."""
    par, a, b = r["par"], r["a"], r["b"]
    u = (b - a) / np.linalg.norm(b - a)
    if int(par["tubos"]) != 2 or par.get("pontas") != "nenhuma" or abs(float(u[2])) > 0.7 \
            or min(abs(par["rot"] % 360.0), abs(par["rot"] % 360.0 - 180.0)) > 1e-6:
        return r
    up = TG.base_local(u)[2]
    a2, b2, p2 = a - 0.5 * par["h0"] * up, b - 0.5 * par["h0"] * up, {**par, "ref_h": "baixo"}
    try:
        g = gerar(a2, b2, p2)
    except ValueError:
        return r
    ok, _ = iguais(_vetores(fundir([(x, y) for x, y, _ in g], tol)), O, tol)
    return {"a": a2, "b": b2, "par": p2, "segs": g} if ok else r


def gerar(a, b, par: dict) -> list:
    """Segmentos (a, b, papel) da treliça na linha a→b com os parâmetros (igual a trelica3d.segmentos, tipo linha)."""
    return TG.trelica_linha(a, b, int(par["tubos"]), par["b0"], par["h0"], par.get("b1", 0.0), par.get("h1", 0.0),
                            par["painel"], par["padrao"], par["rot"], par.get("pontas", "nenhuma"),
                            **TG.opcoes(par))
