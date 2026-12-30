"""Resultados do modelo MASTAN2 convertidos de volta para a convenção e as tabelas do SAP2000.

Eixos: MASTAN (X, Y, Z) = SAP (X, Z, −Y) → SAP U1 = dx, U2 = −dz, U3 = dy (idem rotações).
Esforços nas barras (CSI Analysis Reference, 7.22): forças positivas na face positiva no sentido dos eixos locais;
M3 > 0 comprime a face +2, M2 > 0 comprime a face +3. Eixos locais 1, 2, 3 do SAP = x', y', z' do modelo (β ajustado).
Unidades de saída: kN, kN·m, mm, rad (modelo em N, mm).
"""
from __future__ import annotations

import numpy as np

from nucleo.estacao_meio import estacoes_saida, forcas_no_ponto, horizontal
from nucleo.sap.geometria import centro_cisalhamento_u
from nucleo.sap.modelo_sap import gira_180
from nucleo.links_mola import reacao as reacao_chao
from nucleo.sapatas_molas import reacao
from nucleo.apoio_local import eixos, no_reacao, para_local


def mastan_para_sap6(v: np.ndarray) -> np.ndarray:
    return np.array([v[0], -v[2], v[1], v[3], -v[5], v[4]])


def tabela_deslocamentos(msap, mapa, res, caso: str) -> list[dict]:
    """Nos eixos globais; nó com eixos locais (erros-25), nos eixos dele, como o SAP2000."""
    lin = []
    for j in sorted(msap.juntas):
        d = para_local(eixos(msap, j), mastan_para_sap6(res.desloc[mapa["juntas"][j] - 1]))
        lin.append(dict(Joint=j, OutputCase=caso, U1=d[0], U2=d[1], U3=d[2], R1=d[3], R2=d[4], R3=d[5]))
    return lin


def tabela_reacoes(msap, mapa, res, caso: str) -> list[dict]:
    """Reações nos eixos globais; apoio nos eixos locais do nó (erros-25): a do nó auxiliar, nos eixos do nó."""
    lin = []
    from nucleo.molas_no import juntas_reacao
    R = res.reacoes                                 # uma leitura (guardadas compactas: nucleo/reacoes_esparsas)
    for j in juntas_reacao(msap):                   # apoios e nós com mola (erros-15), como o SAP2000
        n = mapa["juntas"][j]
        r = reacao(mapa, n, R[no_reacao(mapa, n) - 1], res.desloc[n - 1])             # + molas das sapatas
        r = mastan_para_sap6(reacao_chao(mapa, n, r, res.desloc))                     # + molas dos links (chão)
        r = para_local(eixos(msap, j), r)
        lin.append(dict(Joint=j, OutputCase=caso, F1=r[0] / 1e3, F2=r[1] / 1e3, F3=r[2] / 1e3,
                        M1=r[3] / 1e6, M2=r[4] / 1e6, M3=r[5] / 1e6))
    return lin


def theta_elementos(info: dict) -> list[float]:
    """Ângulo (rad) dos eixos de cada elemento da barra em relação aos eixos 2, 3 do SAP2000: um número para a barra
    toda ou uma lista, um por elemento (abraçadeira que gira, nucleo.abracadeira_giro)."""
    th = info.get("theta", 0.0) or 0.0
    return [float(t) for t in th] if isinstance(th, (list, tuple)) else [float(th)] * len(info["elementos"])


_ESTR: dict = {}               # id(mapa["barras"]) → (barras, barras SAP, estrutura, bytes) — as combinações da mesma
# malha; LRU limitado em MB (rodada 14 de tempo: eram 4, FIFO — com 8 malhas, apoios/cargas diferentes, cada passada
# pelas combinações refazia todas). ~50 bytes por estação: 64 MB = ~20 malhas de 60 mil estações
MAX_MB_ESTR = 64
COLS = ("P", "V2", "V3", "T", "M2", "M3")
MEIO = True                    # estações de saída do SAP2000 (L/2…; erros-14); False = só as pontas dos elementos
_PONTA_I = ((0, -1.0), (1, -1.0), (2, -1.0), (3, -1.0), (4, 1.0), (5, -1.0))     # (coluna de esforcos, sinal)
_PONTA_J = ((6, 1.0), (7, 1.0), (8, 1.0), (9, 1.0), (10, -1.0), (11, 1.0))


def _estrutura(msap, mapa) -> dict:
    """Estações da tabela de esforços (dependem só da malha): por linha, barra, estação, elemento, ponta e
    cos/sen do ângulo do elemento (np.cos/np.sin de cada ângulo, como antes) — guardadas por malha."""
    barras, fs = mapa["barras"], tuple(sorted(msap.barras))
    g = _ESTR.pop(id(barras), None)
    if g is not None and g[0] is barras and g[1] == fs:
        _ESTR[id(barras)] = g                  # a mais recente no fim
        return g[2]
    fr, xs, el, lado, th, gu, meio = [], [], [], [], [], [], []
    us: dict = {}                             # e do U por seção (r62: ~2 ms cada, a consulta à biblioteca)
    for f in fs:
        info = barras[f]
        u = None
        if gira_180(msap, f):
            sec = msap.barras[f]["secao"]
            u = us[sec] if sec in us else us.setdefault(sec, centro_cisalhamento_u(msap.secoes[sec]))
        est = info["estacoes"]
        ths = theta_elementos(info)
        saltos = info.get("saltos") or ()
        extra: dict = {}                                 # estações de saída do SAP2000 entre nós da malha (erros-14)
        if MEIO:
            bf = msap.barras[f]
            for k, a in estacoes_saida(est, horizontal(msap.juntas[bf["i"]], msap.juntas[bf["j"]])):
                extra.setdefault(k, []).append((est[k] + a, 2))
        for k, e in enumerate(info["elementos"]):
            for x, ld in [(est[k], 0)] + extra.get(k, []) + [(est[k + 1], 1)]:
                if fr and fr[-1] == f and abs(xs[-1] - x) < 1e-6 and not any(abs(x - y) < 1e-6 for y in saltos):
                    continue          # estação interna repetida: mesmo valor dos dois lados; com força concentrada
                    # (pontual, nó intermediário) ficam as duas linhas, o lado de cá e o de lá, como no SAP2000
                fr.append(f)
                xs.append(x)
                el.append(e - 1)
                lado.append(ld > 0)
                meio.append((x - est[k], est[k + 1] - est[k]) if ld == 2 else None)
                th.append(ths[k])
                gu.append(u)
    trig = {t: (np.cos(t), np.sin(t)) for t in set(th) if t}
    est = {"frame": fr, "x": xs, "el": np.array(el, int), "lado": np.array(lado, bool),
           "gira": np.array([bool(t) for t in th], bool), "u": np.array([e is not None for e in gu], bool),
           "e": np.array([e or 0.0 for e in gu], float),
           "c": np.array([trig[t][0] if t else 1.0 for t in th], float),
           "s": np.array([trig[t][1] if t else 0.0 for t in th], float),
           "meio": np.array([m is not None for m in meio], bool)}
    if est["meio"].any():
        est["meio_a"] = np.array([m[0] for m in meio if m is not None], float)
        est["meio_l"] = np.array([m[1] for m in meio if m is not None], float)
    _ESTR[id(barras)] = (barras, fs, est, sum(v.nbytes for v in est.values() if hasattr(v, "nbytes")) + 16 * len(xs))
    while len(_ESTR) > 1 and sum(g[3] for g in _ESTR.values()) > MAX_MB_ESTR * 1e6:
        _ESTR.pop(next(iter(_ESTR)))           # a usada há mais tempo
    return est


def limpar() -> None:
    """Esquece as estações guardadas (Projeto.atualizar: as malhas ficaram velhas — e não ficam presas na memória)."""
    _ESTR.clear()


def esforcos_colunas(msap, mapa, res) -> tuple[dict, dict]:
    """(estrutura, colunas P V2 V3 T M2 M3 em kN e kN·m) da tabela de esforços — a mesma conta de antes, em lote."""
    cb = mapa.get("casca_barras")
    if cb and not getattr(msap, "resto_casca", False) and (mapa.get("casca_partes") or any(
            f in cb and f not in mapa["barras"] for f in msap.barras)):        # análise em CASCAS / inteligente
        from .casca_esforcos import colunas
        return colunas(msap, mapa, res, esforcos_colunas)
    est = _estrutura(msap, mapa)
    cols = _colunas(est, res.esforcos, slice(None))
    if mapa.get("momento_dist"):                 # erros-38: V e T do momento distribuído (sap/momento_distribuido)
        from .sap.momento_distribuido import corrigir
        corrigir(msap, mapa, est, cols, res)
    return est, cols


def _colunas(est: dict, esforcos, sl: slice) -> dict:
    """Colunas P V2 V3 T M2 M3 das linhas sl da estrutura de estações (contas linha a linha: as linhas de uma
    barra só dão os mesmos bits que as mesmas linhas da tabela inteira)."""
    F = np.array(esforcos, float)[est["el"][sl]]
    m = est["meio"][sl]
    if m.any():                                # L/2 entre nós: equilíbrio do trecho até lá (nucleo.estacao_meio)
        q = slice(*(int(np.count_nonzero(est["meio"][:k])) for k in sl.indices(len(est["meio"]))[:2]))
        F[m] = forcas_no_ponto(F[m], est["meio_a"][q], est["meio_l"][q])
    g = est["gira"][sl]
    if g.any():                                # eixos principais do elemento → eixos 2, 3 do SAP2000
        c, sn = est["c"][sl][g], est["s"][sl][g]
        Fg = F[g]
        for a, b in ((1, 2), (4, 5), (7, 8), (10, 11)):
            Fg[:, a], Fg[:, b] = c * Fg[:, a] - sn * Fg[:, b], sn * Fg[:, a] + c * Fg[:, b]
        F[g] = Fg
    u = est["u"][sl]
    if u.any():                                # U: eixos 2 e 3 do SAP2000 = −2 e −3 daqui (ModeloSAP.eixos_sap)
        F[np.ix_(u, (1, 2, 4, 5, 7, 8, 10, 11))] *= -1.0
        e = est["e"][sl][u]                    # T no centro de cisalhamento (+3 do SAP2000, e do centroide), como
        F[u, 3] += e * F[u, 1]                 # o SAP2000 26 dá: T = T(centroide) + e·V2, com ou sem acoplamento
        F[u, 9] += e * F[u, 7]
    j = est["lado"][sl]
    cols = {}
    for nome, (ci, si), (cj, sj), div in zip(COLS, _PONTA_I, _PONTA_J, (1e3, 1e3, 1e3, 1e6, 1e6, 1e6)):
        v = np.where(j, F[:, cj] if sj > 0 else -F[:, cj], F[:, ci] if si > 0 else -F[:, ci])
        cols[nome] = v / div
    return cols


def tabela_esforcos(msap, mapa, res, caso: str) -> list[dict]:
    """Esforços nas estações de cada barra (padrão SAP2000), em lote (esforcos_colunas)."""
    est, cols = esforcos_colunas(msap, mapa, res)
    vals = [list(cols[k]) for k in COLS]          # np.float64, como antes (divisão por zero dá inf, não exceção)
    return [{"Frame": f, "Station": x, "OutputCase": caso, "P": P, "V2": V2, "V3": V3, "T": T, "M2": M2, "M3": M3}
            for f, x, P, V2, V3, T, M2, M3 in zip(est["frame"], est["x"], *vals)]


def tabela_esforcos_barra(msap, mapa, res, caso: str, frame) -> list[dict]:
    """As linhas de tabela_esforcos da barra `frame` (os mesmos valores e tipos, na mesma ordem), sem montar as das
    outras barras (r55: selecionar uma barra no andaime de 12 mil barras montava ~60 mil linhas: 41 → ~5 ms)."""
    cb = mapa.get("casca_barras")
    if mapa.get("momento_dist") or (cb and not getattr(msap, "resto_casca", False) and (
            mapa.get("casca_partes") or any(f in cb and f not in mapa["barras"] for f in msap.barras))):
        # cascas ou momento distribuído (erros-38): a tabela inteira (r55)
        est, cols = esforcos_colunas(msap, mapa, res)
        fr, xs = est["frame"], est["x"]
        return [{"Frame": fr[i], "Station": xs[i], "OutputCase": caso, "P": cols["P"][i], "V2": cols["V2"][i],
                 "V3": cols["V3"][i], "T": cols["T"][i], "M2": cols["M2"][i], "M3": cols["M3"][i]}
                for i in [i for i, f in enumerate(fr) if f == frame]]
    est = _estrutura(msap, mapa)               # r56: só as linhas da barra (as estações vêm em ordem de barra)
    a, b = _faixa(est).get(frame, (0, 0))
    cols = _colunas(est, res.esforcos, slice(a, b))
    fr, xs = est["frame"], est["x"]
    return [{"Frame": fr[a + i], "Station": xs[a + i], "OutputCase": caso, "P": cols["P"][i],
             "V2": cols["V2"][i], "V3": cols["V3"][i], "T": cols["T"][i], "M2": cols["M2"][i], "M3": cols["M3"][i]}
            for i in range(b - a)]


def _faixa(est: dict) -> dict:
    """{barra: (1ª linha, última + 1)} das estações (guardado na própria estrutura)."""
    g = est.get("_faixa")
    if g is None:
        g = est["_faixa"] = {}
        for i, f in enumerate(est["frame"]):
            a, _ = g.get(f, (i, i))
            g[f] = (a, i + 1)
    return g


_COLS_ENV = ("P", "V2", "V3", "T", "M2", "M3")
ENV_LOTE = 2000                     # linhas a partir das quais a envoltória vai em numpy (r30)


def envoltoria_barras(linhas: list[dict]) -> dict:
    """Máximos absolutos por barra e caso: {(frame, caso): {P, V2, V3, T, M2, M3}} — o valor (o próprio objeto da
    linha) da 1ª estação com o maior |valor| (NaN nunca), 0.0 se todos são nulos. Muitas linhas: em numpy, o mesmo
    resultado (r30: andaime de 18 000 barras, ~97 mil estações, ~0,24 → ~0,08 s a cada troca de combinação)."""
    if len(linhas) >= ENV_LOTE:
        try:
            return _envoltoria_lote(linhas)
        except (TypeError, ValueError):            # valor que não vira número: o laço de sempre
            pass
    env = {}
    for r in linhas:
        k = (r["Frame"], r["OutputCase"])
        e = env.setdefault(k, {c: 0.0 for c in _COLS_ENV})
        for c in e:
            if abs(r[c]) > abs(e[c]):
                e[c] = r[c]
    return env


def _envoltoria_lote(linhas: list[dict]) -> dict:
    """envoltoria_barras em numpy: por grupo, a 1ª linha com o maior |valor| (lexsort: grupo, −|v|, linha)."""
    grupos: dict = {}
    g = np.fromiter((grupos.setdefault((r["Frame"], r["OutputCase"]), len(grupos)) for r in linhas), np.int64,
                    len(linhas))
    ordem_linha = np.arange(len(linhas))
    inicio = None
    env = {k: {} for k in grupos}
    chaves = list(grupos)
    for c in _COLS_ENV:
        a = np.abs(np.fromiter((r[c] for r in linhas), float, len(linhas)))
        a[np.isnan(a)] = -1.0                       # NaN: abs(nan) > x é sempre falso
        o = np.lexsort((ordem_linha, -a, g))
        if inicio is None:
            inicio = np.flatnonzero(np.r_[True, g[o][1:] != g[o][:-1]])
        melhor = o[inicio]
        for k, i, v in zip(chaves, melhor.tolist(), (a[melhor] > 0.0).tolist()):
            env[k][c] = linhas[i][c] if v else 0.0
    return env
