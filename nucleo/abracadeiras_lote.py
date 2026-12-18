"""Abraçadeiras, tubos pela equação (9) e PA do feixe em LOTE por combinação (18/dez): a mesma conta de
nucleo.abracadeiras.verificar, nucleo.tubos_en12811.acumular e nucleo.feixe_conjunto.acumular_pa, lendo as colunas
da tabela de esforços (nucleo.saida_sap.esforcos_colunas) em vez de uma linha (dict) de cada vez.

Resultado idêntico ao laço antigo (bit a bit; testes/test_abracadeiras_lote.py compara os dois):
- abraçadeira que gira (sem barra de ligação): as forças nas pontas, a soma do tubo 2 e os produtos escalares são as
  mesmas operações elemento a elemento, na mesma ordem (o produto escalar de 3 termos em sequência = `a @ b`); só as
  que podem superar a pior razão já guardada passam pela conta escalar de antes (nucleo.abracadeira_giro.avaliar);
- abraçadeira rígida ou de barra de ligação: a conta escalar de antes (nucleo.abracadeiras.esforcos/avaliar);
- tubos (9): a razão em lote (numpy) só escolhe as estações candidatas (margem relativa 1e-9 sobre a pior); cada
  candidata é calculada pela conta escalar de antes (math), na ordem das linhas — mesma escolha da pior estação."""
from __future__ import annotations

import numpy as np

COLS = ("P", "V2", "V3", "T", "M2", "M3")
_TOL = 1e-9                                      # margem relativa da pré-seleção (numpy × math diferem ~1e-16)


def colunas(proj, rod, passo: int = -1) -> tuple[np.ndarray, np.ndarray, dict]:
    """(barra, estação, {P, V2, V3, T, M2, M3}) da tabela de esforços da rodada, em arrays — guardadas na rodada
    enquanto a malha e o passo forem os mesmos objetos (como projeto_rodadas.esforcos_guardados)."""
    from nucleo.saida_sap import esforcos_colunas
    mapa = proj.mapa(rod.combo)
    res = rod.passos[passo]
    guard = rod.__dict__.setdefault("_colunas", {})
    g = guard.get(passo)
    if g is None or g[0] is not mapa or g[1] is not res:
        est, cols = esforcos_colunas(proj.sap, mapa, res)
        g = guard[passo] = (mapa, res, np.asarray(est["frame"], np.int64), np.asarray(est["x"], float), cols)
    return g[2], g[3], g[4]


def _linha(fr, x, cols, k: int) -> dict:
    """Linha k da tabela no formato de nucleo.saida_sap.tabela_esforcos (os mesmos np.float64)."""
    d = {"Frame": int(fr[k]), "Station": x[k]}
    for c in COLS:
        d[c] = cols[c][k]
    return d


def pontas(fr: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(barras em ordem, linha da menor estação, linha da maior) — a 1ª linha em caso de empate, como
    nucleo.abracadeiras._pontas."""
    idx = np.arange(len(fr))
    out = []
    for chave in (x, -x):
        o = np.lexsort((idx, chave, fr))
        fs = fr[o]
        ini = np.r_[0, np.flatnonzero(fs[1:] != fs[:-1]) + 1] if len(fs) else np.zeros(0, int)
        out.append((fs[ini], o[ini]))
    return out[0][0], out[0][1], out[1][1]


class Giram:
    """As abraçadeiras que giram (só forças), em arrays (uma vez por verificação). Barra de ligação: a força da ponta
    i dela, ÷ n_tubos (o momento da ponta j só entra na rígida)."""

    def __init__(self, m, abs_: list, ids: list, eixos):
        from nucleo.abracadeiras import _n_tubos
        from nucleo.sap.constantes import cruz
        self.ids = np.asarray(ids, int)
        itens = []                                # [(barra, ponta, n tubos)] de cada abraçadeira
        for i in ids:
            ab = abs_[i]
            lig = ab.get("ligacao")
            if lig is not None:                   # barra de abraçadeira entre os eixos: a força da ponta i dela
                itens.append([(lig, "i", int(ab.get("n_tubos", 1)))])
            else:
                itens.append([(f, q, _n_tubos(m, f)) for f, q in ab["tubo2"]])
        kmax = max((len(t) for t in itens), default=0)
        fl = [it for t in itens for it in t]
        self.f = np.asarray([f for f, _, _ in fl], np.int64)
        self.j = np.asarray([q != "i" for _, q, _ in fl], bool)
        self.s = np.where(self.j, -1.0, 1.0)
        self.nt = np.asarray([n for _, _, n in fl], np.int64)
        self.E = [np.array([eixos[f][a] for f, _, _ in fl], float).reshape(-1, 3) for a in range(3)]
        self.idx = np.full((len(ids), kmax), len(fl), np.int64)      # len(fl) = linha de zeros (sem item)
        p = 0
        for r, t in enumerate(itens):
            self.idx[r, :len(t)] = np.arange(p, p + len(t))
            p += len(t)
        self.U1 = np.array([abs_[i]["u1"] for i in ids], float).reshape(-1, 3)
        self.U2 = np.array([abs_[i]["u2"] for i in ids], float).reshape(-1, 3)
        nr = []
        for i in ids:                             # a mesma conta de nucleo.abracadeiras.esforcos
            n = cruz(abs_[i]["u1"], abs_[i]["u2"])
            nn = np.linalg.norm(n)
            nr.append(n / nn if nn > 1e-9 else np.zeros(3))
        self.NRM = np.array(nr, float).reshape(-1, 3)
        self.ra = np.asarray([abs_[i]["tipo"] == "RA" for i in ids], bool)
        self.tipo = [abs_[i]["tipo"] for i in ids]

    def esforcos(self, fr, x, cols, fu, rmin, rmax) -> tuple[np.ndarray, ...]:
        """(Fs1, Fs2, Fp, tubos) de cada abraçadeira — nucleo.abracadeiras.esforcos(momentos=False) em lote."""
        n = len(self.f)
        pos = np.searchsorted(fu, self.f)
        pos_ok = np.minimum(pos, max(len(fu) - 1, 0))
        tem = (pos < len(fu)) & (fu[pos_ok] == self.f) if len(fu) else np.zeros(n, bool)
        lin = np.where(self.j, rmax[pos_ok], rmin[pos_ok]) if len(fu) else np.zeros(n, int)
        P, V2, V3 = (cols[c][lin][:, None] for c in ("P", "V2", "V3"))
        E1, E2, E3 = self.E
        Fi = self.s[:, None] * (P * E1 + V2 * E2 + V3 * E3)
        Fi = np.vstack([np.where(tem[:, None], Fi, 0.0), np.zeros((1, 3))])
        F = np.zeros((len(self.ids), 3))
        for k in range(self.idx.shape[1]):
            F = F + Fi[self.idx[:, k]]
        nt = np.append(np.where(tem, self.nt, 1), 1)[self.idx]
        ntub = nt.max(axis=1) if nt.shape[1] else np.ones(len(self.ids), np.int64)
        F = F / ntub[:, None]

        def dot(U):
            return (F[:, 0] * U[:, 0] + F[:, 1] * U[:, 1]) + F[:, 2] * U[:, 2]
        return np.abs(dot(self.U1)), np.abs(dot(self.U2)), np.abs(dot(self.NRM)), ntub


def acumular_giram(G: Giram, pior: dict, abs_: list, fr, x, cols, pts, c: str, classe, gama_f, gama_m) -> None:
    """pior[i] das abraçadeiras que giram nesta combinação (como o laço de nucleo.abracadeiras.verificar)."""
    from nucleo.abracadeiras import avaliar, resistencias
    if not len(G.ids):
        return
    fs1, fs2, fp, ntub = G.esforcos(fr, x, cols, *pts)
    rfs = np.array([resistencias(t, classe, gama_m)["Fs"] for t in G.tipo], float)
    e1, e2 = gama_f * fs1, gama_f * fs2
    raz = np.where(G.ra, np.maximum(e1 / rfs, e2 / rfs), np.maximum(e1, e2) / rfs)
    ant = np.array([pior[i]["razao"] if i in pior else -np.inf for i in G.ids.tolist()], float)
    cand = np.isnan(raz) | np.isnan(ant) | (raz > ant - _TOL * np.abs(np.where(np.isfinite(ant), ant, 0.0)))
    for r in np.flatnonzero(cand).tolist():
        i = int(G.ids[r])
        e = {"Fs1": float(fs1[r]), "Fs2": float(fs2[r]), "Fp": float(fp[r]), "tubos": int(ntub[r])}
        res = avaliar(abs_[i]["tipo"], e, classe, gama_f, gama_m, giro=True)
        if i not in pior or res["razao"] > pior[i]["razao"]:
            ab = abs_[i]
            pior[i] = {**{k: ab[k] for k in ("no", "tipo", "feature", "papel2")},
                       "tubo2": [f for f, _ in ab["tubo2"]], "combo": c, "tubos": e["tubos"], **res}


def pontas_dict(fr, x, cols, pts, barras) -> dict:
    """{barra: (linha da estação 0, linha da última)} só das barras pedidas (abraçadeiras escalares)."""
    fu, rmin, rmax = pts
    out = {}
    for f in barras:
        p = int(np.searchsorted(fu, f))
        if p < len(fu) and fu[p] == f:
            out[f] = (_linha(fr, x, cols, int(rmin[p])), _linha(fr, x, cols, int(rmax[p])))
    return out


class Tubos:
    """Barras de tubo da equação (9) (nucleo.tubos_en12811), com a seção de cada uma."""

    def __init__(self, m, barras: dict, gama_m: float):
        from nucleo import tubos_en12811 as TE
        from nucleo.normas import en12811 as EN
        self.barras = barras
        self.sec = {f: TE.dados_secao(m, f) for f in barras}
        ok = [f for f, s in self.sec.items() if s["D"] > 0 and s["t"] > 0]
        self.fs = np.asarray(sorted(ok), np.int64)
        props = []
        for f in self.fs.tolist():
            s = self.sec[f]
            p = EN._plasticas(s["D"], s["t"], s["fy"], EN.ALFA_PL_MAX)
            props.append((p["Npl_k"] / gama_m, p["Mpl_k"] / gama_m, p["Vpl_k"] / gama_m, s["n"],
                          1.0 if s["conjunto"] else 0.0))
        self.props = np.array(props, float).reshape(-1, 5)


def acumular_tubos(T: Tubos, pior: dict, m, fr, x, cols, c: str, gama_f: float, gama_m: float) -> None:
    """nucleo.tubos_en12811.acumular com as colunas: pré-seleção em lote, conta escalar nas candidatas."""
    from nucleo.tubos_en12811 import avaliar_linha
    if not len(T.fs):
        return
    pos = np.searchsorted(T.fs, fr)
    pos_ok = np.minimum(pos, len(T.fs) - 1)
    rows = np.flatnonzero((pos < len(T.fs)) & (T.fs[pos_ok] == fr))
    if not len(rows):
        return
    pr = T.props[pos_ok[rows]]
    Npl, Mpl, Vpl, n, conj = pr.T
    with np.errstate(all="ignore"):
        N = gama_f * cols["P"][rows] * 1e3 / n
        M = gama_f * np.hypot(cols["M2"][rows], cols["M3"][rows]) * 1e6 / n
        V = gama_f * np.hypot(cols["V2"][rows], cols["V3"][rows]) * 1e3 / n
        nn = np.abs(N) / Npl
        MplN = np.where(nn < 1, Mpl * np.cos(np.pi / 2 * nn), 0.0)
        r9 = np.where(nn >= 1, nn + np.abs(M) / Mpl, np.where(MplN > 0, np.abs(M) / np.where(MplN > 0, MplN, 1.0), 0.0))
        raz = np.maximum(r9, np.abs(V) / Vpl)
    grp = pos_ok[rows]
    fmax = np.full(len(T.fs), -np.inf)
    np.maximum.at(fmax, grp, np.where(np.isnan(raz), -np.inf, raz))
    fm = fmax[grp]
    ant = np.array([pior[f]["razao"] if f in pior else -np.inf for f in T.fs.tolist()], float)[grp]
    tol = _TOL * np.abs(np.where(np.isfinite(fm), fm, 0.0))
    tola = _TOL * np.abs(np.where(np.isfinite(ant), ant, 0.0))
    cand = (conj > 0) | np.isnan(raz) | np.isnan(ant) | ((raz >= fm - tol) & (raz > ant - tola))
    for k in rows[cand].tolist():
        f = int(fr[k])
        sec = T.sec[f]
        r = _linha(fr, x, cols, k)
        v = avaliar_linha(r, sec, gama_f, gama_m)
        if f not in pior or v["razao"] > pior[f]["razao"]:
            pior[f] = {**v, "barra": f, "papel": T.barras[f], "combo": c, "estacao": float(r["Station"]),
                       "secao": sec["secao"], "D": sec["D"], "t": sec["t"], "fy": sec["fy"], "tubos": sec["n"]}


def barras_conjunto(m) -> np.ndarray:
    """Barras de feixe em ação conjunta (nucleo.feixe_conjunto.eh_conjunto), em ordem."""
    from nucleo.feixe_conjunto import eh_conjunto
    return np.asarray(sorted(f for f, b in m.barras.items() if eh_conjunto(m.secoes.get(b.get("secao")))), np.int64)


def acumular_pa(conj: np.ndarray, pior: dict, m, fr, x, cols, c: str, papeis: dict, classe, gama_f, gama_m) -> None:
    """nucleo.feixe_conjunto.acumular_pa só nas linhas das barras de feixe (as demais ela pula)."""
    if not len(conj):
        return
    from nucleo.feixe_conjunto import acumular_pa as _pa
    pos = np.minimum(np.searchsorted(conj, fr), len(conj) - 1)
    rows = np.flatnonzero(conj[pos] == fr)
    _pa(pior, m, [_linha(fr, x, cols, k) for k in rows.tolist()], c, papeis, classe, gama_f, gama_m)
