"""Esforços INTEGRADOS das barras convertidas em cascas (análise em CASCAS, decisão de 27/dez): para cada barra
convertida (nucleo/casca_conversao), as forças dos elementos de casca são somadas em seções de corte — cada estação
da malha da barra (pontas, meio do vão, os pontos de máximo dentro do passo da malha) e 1/4 e 3/4 do vão
(interpolados entre as duas estações vizinhas quando não caem numa) — e dão P, V2, V3, T, M2 e M3 nos eixos locais da
barra ORIGINAL, em relação ao centroide da seção (o eixo da barra na análise em barras).

Conta (forças nodais dos elementos, "grid point force balance"): f_e = K_e·u_e de cada elemento (a força que os nós
fazem no elemento). No corte da estação k, S_E = soma das f_e, nos nós da estação k, dos elementos da faixa anterior
(k−1 → k) e S_D a dos da faixa seguinte; forças e momentos levados ao centroide da estação (Σ (r − c) × f + m). A
face positiva do trecho à esquerda recebe S_E; a do trecho à direita, −S_D; nas estações internas fica a média das
duas (S_E − S_D)/2 (a carga nodal da estação dividida meio a meio, como a estação com força concentrada), na ponta
i −S_D e na ponta j S_E. O equilíbrio do corte é S_E + S_D = carga aplicada nos nós da estação (equilibrio_corte).

Os esforços entram na MESMA verificação de norma das barras (nucleo.normas.lote, pelo saida_sap.esforcos_colunas):
comprimentos de flambagem, Cb e seção são os da barra original. Unidades da tabela: kN e kN·m."""
from __future__ import annotations

import copy

import numpy as np

from .sap.constantes import SAP_PARA_MASTAN

COLS = ("P", "V2", "V3", "T", "M2", "M3")
CHAVE = "casca_barras"


def preparar(mc, geo, mapa) -> None:
    """mapa["casca_barras"] = {barra: dados do corte} a partir da cópia convertida (mc.casca_mapa) e da malha geo
    (Modelo com as cascas); nada se o modelo não tem barra convertida."""
    cm = getattr(mc, "casca_mapa", None)
    if not cm or not getattr(geo, "cascas", None):
        return
    o = np.asarray(mapa.get("origem", np.zeros(3)), float)
    X = (np.array([[n.x, n.y, n.z] for n in geo.nos], float) + o) @ SAP_PARA_MASTAN     # nós da malha no SAP2000
    out = {}
    for f, d in cm.items():
        els = [(k, i) for area, k in d.get("areas", ()) for i in mapa["cascas"].get(area, ())]
        if not els:
            continue
        linha = {}
        for k, js in enumerate(d["juntas"]):
            for j in js:
                n = mapa["juntas"].get(int(j))
                if n is not None:
                    linha.setdefault(n, k)
        el = np.array(els, int)
        nos = np.array([geo.cascas[i]["nos"] for i in el[:, 1]], int)
        out[f] = {"x": np.asarray(d["xs"], float), "c": np.asarray(d["c"], float), "E": np.asarray(d["E"], float),
                  "faixa": el[:, 0], "el": el[:, 1], "nos": nos,
                  "est": np.array([[linha.get(int(n), -1) for n in q] for q in nos], int), "X": X[nos - 1]}
    if out:
        out["_geo"] = geo
        mapa[CHAVE] = out


LOTE_K = 10000          # elementos por chamada de k_cascas_modelo em _k_todas (memória: 2 cópias de ~46 MB)


def _k_todas(cb: dict) -> None:
    """r54: K_e das barras convertidas ainda sem ela em poucas chamadas de k_cascas_modelo (lotes de ~LOTE_K
    elementos, barras inteiras) — antes uma por barra, cada uma refazendo as coordenadas de TODOS os nós da malha
    (galpão em cascas, 45 barras: 2,96 → ~1,6 s). A K de cada elemento não depende do lote (conta em pilha igual à
    de um por vez: areas_pilha/casca_formulacao.giro_pilha): os mesmos números."""
    from .areas_lote import k_cascas_modelo
    geo = cb["_geo"]
    guard = _guardadas(geo)
    for f in cb:                     # casca-4: a K da barra é da MALHA — a mesma em todas as combinações
        if f != "_geo" and "_K" not in cb[f] and f in guard and len(guard[f]) == len(cb[f]["el"]):
            cb[f]["_K"] = guard[f]
    falta = [f for f in cb if f != "_geo" and "_K" not in cb[f]]
    while falta:
        lote, n = [], 0
        while falta and (not lote or n + len(cb[falta[0]]["el"]) <= LOTE_K):
            lote.append(falta.pop(0))
            n += len(cb[lote[-1]]["el"])
        el = np.concatenate([cb[f]["el"] for f in lote])
        K = k_cascas_modelo(geo, [geo.cascas[i] for i in el])
        o = 0
        for f in lote:
            m = len(cb[f]["el"])
            cb[f]["_K"] = guard[f] = np.array(K[o:o + m])
            o += m
        del K


def _guardadas(geo) -> dict:
    """{barra: K_e (m, 24, 24)} guardadas NA MALHA (geo), compartilhadas pelos mapas de todas as combinações que
    usam a mesma malha. Casca-4: cada combinação guardava a sua cópia — no modelo de 28 tubos em cascas (35 mil
    cascas) eram +164 MB por combinação na verificação de norma e a 4ª combinação passava de 1,8 GB (MemoryError
    no galpão em cascas). Malha nova = objeto novo = guardado novo."""
    return geo.__dict__.setdefault("_k_esforcos", {})


def _forcas(dados: dict, geo, desloc) -> np.ndarray:
    """(m, 4, 6) forças nodais dos elementos no SAP2000 (N, N·mm): K_e·u_e (K_e guardada por _k_todas; sem ela —
    faltou memória para guardar todas — calculada na hora, só desta barra, e descartada)."""
    K = dados.get("_K")
    if K is None:
        from .areas_lote import k_cascas_modelo
        K = k_cascas_modelo(geo, [geo.cascas[i] for i in dados["el"]])
    u = np.asarray(desloc, float)[dados["nos"] - 1].reshape(len(dados["el"]), 24)
    fe = np.einsum("mij,mj->mi", K, u).reshape(-1, 4, 2, 3)
    return (fe @ SAP_PARA_MASTAN).reshape(-1, 4, 6)                      # f_sap = Mᵀ·f_malha (linha: f·M)


def lados(dados: dict, geo, desloc) -> tuple[np.ndarray, np.ndarray]:
    """(S_E, S_D): (n_est, 6) forças e momentos (no centroide de cada estação, eixos GLOBAIS do SAP2000) que os
    nós da estação fazem nos elementos da faixa anterior e nos da seguinte."""
    fe = _forcas(dados, geo, desloc)
    n = len(dados["x"])
    est, faixa = dados["est"], dados["faixa"][:, None].repeat(4, axis=1)
    r = dados["X"] - dados["c"][np.clip(est, 0, n - 1)]
    F = np.concatenate([fe[..., :3], np.cross(r, fe[..., :3]) + fe[..., 3:]], axis=-1)
    SE, SD = np.zeros((n, 6)), np.zeros((n, 6))
    dir_, esq = est == faixa, est == faixa + 1
    np.add.at(SD, est[dir_], F[dir_])
    np.add.at(SE, est[esq], F[esq])
    return SE, SD


def integrar(dados: dict, geo, desloc) -> tuple[np.ndarray, np.ndarray]:
    """(x das estações, (n, 6) P V2 V3 T M2 M3 em N e N·mm nos eixos locais da barra), com 1/4 e 3/4 do vão."""
    SE, SD = lados(dados, geo, desloc)
    S = (SE - SD) / 2.0
    S[0], S[-1] = -SD[0], SE[-1]
    E = dados["E"]
    loc = np.concatenate([S[:, :3] @ E.T, S[:, 3:] @ E.T], axis=1)        # (F·e1, F·e2, F·e3, M·e1, M·e2, M·e3)
    x = dados["x"]
    L = float(x[-1])
    novos = [q * L for q in (0.25, 0.75) if np.min(np.abs(x - q * L)) > 1e-6 * max(L, 1.0)]
    if novos:
        xn = np.sort(np.r_[x, novos])
        loc = np.column_stack([np.interp(xn, x, loc[:, c]) for c in range(6)])
        x = xn
    return x, loc


def equilibrio_corte(dados: dict, geo, desloc, carga: np.ndarray) -> np.ndarray:
    """(n_est, 6) resíduo S_E + S_D − (cargas nodais nos nós de cada estação, no centroide): ~0 em toda estação
    interna. carga = (n_nós, 6) cargas da malha (eixos da malha)."""
    SE, SD = lados(dados, geo, desloc)
    n = len(dados["x"])
    Fn = np.zeros((n, 6))
    vistos = set()
    for q, e in zip(dados["nos"].ravel(), dados["est"].ravel()):
        if e < 0 or q in vistos:
            continue
        vistos.add(q)
        f = np.asarray(carga[q - 1], float)
        fs, ms = f[:3] @ SAP_PARA_MASTAN, f[3:] @ SAP_PARA_MASTAN
        X = dados["X"][dados["nos"] == q][0]
        Fn[e] += np.r_[fs, np.cross(X - dados["c"][e], fs) + ms]
    return SE + SD - Fn


def colunas(msap, mapa, res, base) -> tuple[dict, dict]:
    """esforcos_colunas com as barras convertidas: as que ficaram barra pela conta de sempre (base) e as convertidas
    pelos esforços integrados, em ordem de barra (kN, kN·m)."""
    from .sap.geometria import centro_cisalhamento_u
    from .sap.modelo_sap import gira_180
    cb = mapa[CHAVE]
    try:
        _k_todas(cb)
    except MemoryError:    # casca-4: a LU da 1ª ordem ainda ocupa a memória (galpão em cascas no teto) — as que não
        pass               # couberam saem barra a barra em _forcas, sem guardar: os mesmos números, nunca MemoryError
    pedacos = mapa.get("casca_partes") or {}      # casca-5: barra partida em pedaços de barra e de casca
    resto = copy.copy(msap)
    resto.resto_casca = True                       # a conta de sempre (saida_sap não volta para cá)
    if pedacos:                                    # os nós novos (pontas dos pedaços) só existem na cópia
        resto.juntas = dict(msap.juntas)
        resto.juntas.update({d[k]: d["x" + k] for v in pedacos.values() for *_, d in v if d for k in ("i", "j")})
    resto.barras = {f: b for f, b in msap.barras.items() if f in mapa["barras"] and f not in pedacos}
    resto.barras.update({s: d for f, v in pedacos.items() if f in msap.barras for s, _, _, t, d in v
                         if t == "barra" and s in mapa["barras"]})
    partes = {}
    if resto.barras:
        e0, c0 = base(resto, mapa, res)
        fr = np.asarray(e0["frame"])
        for f in resto.barras:
            s = fr == f
            partes[f] = (np.asarray(e0["x"], float)[s], np.column_stack([np.asarray(c0[k])[s] for k in COLS]))

    def casca(f, g, Lp=None):                      # esforços integrados do pedaço g (barra original f)
        x, loc = integrar(cb[g], cb["_geo"], res.desloc)
        if Lp is not None:                         # casca-5: estações da principal estendida além da junta: fora
            ok = (x >= -1e-6) & (x <= Lp + 1e-6)
            x, loc = x[ok], loc[ok]
        if gira_180(msap, f):                      # U: eixos 2 e 3 do SAP2000 = −2 e −3 e T no centro de
            loc[:, [1, 2, 4, 5]] *= -1.0           # cisalhamento, como as barras (saida_sap.esforcos_colunas)
            loc[:, 3] += centro_cisalhamento_u(msap.secoes[msap.barras[f]["secao"]]) * loc[:, 1]
        return x, loc / np.array([1e3, 1e3, 1e3, 1e6, 1e6, 1e6])
    for f in msap.barras:
        if f in pedacos:
            ps = [(casca(f, s, b - a) if t == "casca" else partes.get(s), a) for s, a, b, t, _ in pedacos[f]
                  if (t == "casca" and s in cb) or (t == "barra" and s in partes)]
            if ps:
                partes[f] = (np.concatenate([p[0] + a for p, a in ps]), np.concatenate([p[1] for p, _ in ps]))
        elif f in cb and f not in partes:
            b = msap.barras[f]
            partes[f] = casca(f, f, float(np.linalg.norm(msap.juntas[b["j"]] - msap.juntas[b["i"]])))
    fs = [f for f in msap.barras if f in partes]
    partes = {f: partes[f] for f in fs}
    fs = sorted(partes)
    est = {"frame": [f for f in fs for _ in partes[f][0]], "x": [float(v) for f in fs for v in partes[f][0]]}
    tudo = np.concatenate([partes[f][1] for f in fs]) if fs else np.zeros((0, 6))
    return est, {k: tudo[:, c].copy() for c, k in enumerate(COLS)}
