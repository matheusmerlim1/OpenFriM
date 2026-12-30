"""Análise INTELIGENTE (casca-5, 29/dez): modelo MISTO num só cálculo — a estrutura em BARRAS e as ligações (e os
trechos mais tensionados) em CASCAS. Escolha em m.verificacao (Configurar cascas → "Análise inteligente"):

- "auto" (padrão): 1ª passada em barras (1ª ordem, solver interno, combinações do aço); viram casca: um trecho de
  cada barra junto de toda LIGAÇÃO (junta com 2+ barras, barra chegando no vão de outra, apoio, canto de chapa) e o
  trecho em volta da estação de maior razão de tensão σ/(0,6·fy) (σ = |P|/A + |M3|/S33 + |M2|/S22) das barras com
  razão ≥ o limite ("IntLimite", 0,8). "IntIter" > 1: refaz a conta no modelo misto e acrescenta os trechos de barra
  que passaram do limite (aviso do que convergiu);
- "casca": tudo em casca (= modelo Cascas); "barra": tudo em barra (= modelo Barras, os mesmos números);
- "manual": as partes escolhidas ("IntPartes" = {"barras": {"<f>": [[de, até], …]} (mm a partir do nó I; até
  None = fim), "juntas": [j…] (ligação nessas juntas), "inverso": False}); inverso = as partes escolhidas ficam
  barra e o resto vira casca.
Comprimento do trecho da ligação: "IntTrecho" (mm; 0 = automático = max(1,5 × altura da seção, 150 mm)), por junta
em "IntTrechoJunta" {"<j>": mm}; sempre < 45 % da barra.

Conversão de um TRECHO (converter_misto): a barra é partida (nucleo.edicao.nos_barras.partir_barra) nos limites dos
trechos; os pedaços de casca vão a casca_conversao.converter(so=…) — o corpo rígido da ponta do pedaço é a transição
barra → casca, no eixo e com o ponto de inserção da barra. mc.casca_partes = {barra: [(pedaço, de, até, "barra" |
"casca", barra do pedaço)]}: os esforços da barra original juntam os dos pedaços (os de casca integrados,
nucleo/casca_esforcos) para a verificação de norma."""
from __future__ import annotations

import copy
import json

import numpy as np

from . import casca_config as CC

MODOS = {"auto": "Automático (barras; ligações e trechos mais tensionados em casca)", "casca": "Tudo casca",
         "barra": "Tudo barra", "manual": "Escolher partes"}
K_MODO, K_LIM, K_TRECHO, K_TJ, K_ITER, K_PARTES = ("IntModo", "IntLimite", "IntTrecho", "IntTrechoJunta",
                                                   "IntIter", "IntPartes")
LIMITE, FRACAO_MAX = 0.8, 0.45


def _json(x, padrao):
    if isinstance(x, str):
        try:
            x = json.loads(x)
        except ValueError:
            return padrao
    return x if isinstance(x, type(padrao)) else padrao


def config(m) -> dict:
    v = CC._v(m)
    modo = str(v.get(K_MODO, "auto") or "auto")
    try:
        lim, tr, it = float(v.get(K_LIM, LIMITE)), float(v.get(K_TRECHO, 0) or 0), int(float(v.get(K_ITER, 1) or 1))
    except (TypeError, ValueError):
        lim, tr, it = LIMITE, 0.0, 1
    return {"modo": modo if modo in MODOS else "auto", "limite": lim, "trecho": max(tr, 0.0),
            "juntas": _json(v.get(K_TJ), {}), "iter": min(max(it, 1), 5), "partes": _json(v.get(K_PARTES), {})}


def definir(m, modo=None, limite=None, trecho=None, iteracoes=None, partes=None, trecho_junta=None) -> None:
    """Muda o que vier (None = mantém). partes = dict (ver o cabeçalho) ou {} para apagar."""
    v = CC._v(m)
    if modo is not None:
        if modo not in MODOS:
            raise ValueError(f"modo {modo!r}: use {', '.join(MODOS)}")
        v.pop(K_MODO, None) if modo == "auto" else v.__setitem__(K_MODO, modo)
    if limite is not None:
        if not 0 < float(limite) <= 5:
            raise ValueError("o limite da razão vai de 0 a 5")
        v.pop(K_LIM, None) if abs(float(limite) - LIMITE) < 1e-12 else v.__setitem__(K_LIM, float(limite))
    if trecho is not None:
        if float(trecho) < 0:
            raise ValueError("o trecho da ligação não pode ser negativo")
        v.pop(K_TRECHO, None) if not float(trecho) else v.__setitem__(K_TRECHO, float(trecho))
    if iteracoes is not None:
        it = min(max(int(iteracoes), 1), 5)
        v.pop(K_ITER, None) if it == 1 else v.__setitem__(K_ITER, it)
    for k, x in ((K_PARTES, partes), (K_TJ, trecho_junta)):
        if x is not None:
            v.pop(k, None) if not x else v.__setitem__(k, json.dumps(x))


def so_barras(m) -> bool:
    """Inteligente em "Tudo barra": a análise é a de Barras (casca_config.em_cascas = False)."""
    return CC.modelo(m) == "inteligente" and config(m)["modo"] == "barra"


# ---- trechos ------------------------------------------------------------------------------------------------------
def _L(m, f) -> float:
    b = m.barras[f]
    return float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))


def comprimento(m, f, j=None) -> float:
    """Trecho em casca da barra f junto da ligação (junta j): o da junta, o geral ou o automático; < 45 % da barra."""
    cfg = config(m)
    c = float(cfg["juntas"].get(str(j), 0) or 0) or cfg["trecho"]
    if not c:                                        # automático: 1,5 × a altura da barra e 2 × a maior altura
        def d(g):                                    # das barras da junta (a ponta aparada na face da maior)
            return float((m.secoes.get(m.barras[g].get("secao")) or {}).get("t3") or 0.0)
        outras = [g for g, b in m.barras.items() if j is not None and j in (b["i"], b["j"])]
        c = max(1.5 * d(f), 2.0 * max(map(d, outras), default=0.0), 150.0)
    return min(c, FRACAO_MAX * _L(m, f))


def ligacoes(m) -> set:
    """Juntas de ligação: 2+ pontas de barra, nó no vão de barra, apoio com barra, canto de chapa com barra."""
    from .sap.geometria import nos_no_meio
    pontas: dict = {}
    for f, b in m.barras.items():
        for k in ("i", "j"):
            pontas[b[k]] = pontas.get(b[k], 0) + 1
    out = {j for j, n in pontas.items() if n >= 2 or (m.restricoes.get(j) and any(m.restricoes[j]))}
    out |= {j for v in nos_no_meio(m).values() for _, j in v if j in pontas}
    out |= {j for a in m.areas.values() if a.get("chapa") for j in a["nos"] if j in pontas}
    return out


def _juntar(tr: list, L: float) -> list:
    tr = sorted((max(0.0, a), min(L, b)) for a, b in tr if min(L, b) - max(0.0, a) > 1e-6)
    out: list = []
    for a, b in tr:
        if out and a <= out[-1][1] + 1e-6:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def trechos_ligacoes(m, juntas=None) -> dict:
    """{barra: [(de, até)]} junto das juntas de ligação (pontas e nós no vão)."""
    from .sap.geometria import nos_no_meio
    js = ligacoes(m) if juntas is None else set(juntas)
    out: dict = {}
    for f, b in m.barras.items():
        L = _L(m, f)
        if b["i"] in js:
            out.setdefault(f, []).append((0.0, comprimento(m, f, b["i"])))
        if b["j"] in js:
            out.setdefault(f, []).append((L - comprimento(m, f, b["j"]), L))
    for f, v in nos_no_meio(m).items():
        for x, j in v:
            if j in js and f in m.barras:
                c = comprimento(m, f, j)
                out.setdefault(f, []).append((x - c, x + c))
    return out


def razao_tensao(m, mapa, res) -> dict:
    """{barra: (estações x, razão σ/(0,6·fy))} pelos esforços da análise (kN, kN·m)."""
    from .saida_sap import esforcos_colunas
    est, c = esforcos_colunas(m, mapa, res)
    fr, x = np.asarray(est["frame"]), np.asarray(est["x"], float)
    P, M2, M3 = (np.abs(np.asarray(c[k], float)) for k in ("P", "M2", "M3"))
    out = {}
    for f in m.barras:
        s = m.secoes.get(m.barras[f].get("secao")) or {}
        A, S3, S2 = (float(s.get(k) or 0) for k in ("Area", "S33", "S22"))
        fy = float((m.materiais.get(s.get("Material")) or {}).get("Fy") or 250.0)
        sel = fr == f
        if not sel.any() or A <= 0:
            continue
        sig = P[sel] * 1e3 / A + (M3[sel] * 1e6 / S3 if S3 > 0 else 0) + (M2[sel] * 1e6 / S2 if S2 > 0 else 0)
        out[f] = (x[sel], sig / (0.6 * fy))
    return out


def trechos_tensao(m, razoes: dict, limite: float) -> tuple[dict, list]:
    """Trecho em volta da estação de maior razão das barras com razão ≥ limite; e o porquê (texto)."""
    out, porque = {}, []
    for f, (x, r) in razoes.items():
        if not len(r) or r.max() < limite:
            continue
        k = int(np.argmax(r))
        c = comprimento(m, f)
        out[f] = [(float(x[k]) - c, float(x[k]) + c)]
        porque.append(f"barra {m.nome_barra(f)}: razão de tensão {r.max():.2f} em x = {x[k]:.0f} mm")
    return out, porque


def _somar(a: dict, b: dict) -> dict:
    out = {f: list(v) for f, v in a.items()}
    for f, v in b.items():
        out.setdefault(f, []).extend(v)
    return out


def plano_manual(m, partes: dict) -> dict:
    out: dict = {}
    for f, lst in (partes.get("barras") or {}).items():
        f = int(f)
        if f not in m.barras:
            continue
        L = _L(m, f)
        out[f] = [(float(a or 0), L if b is None else float(b)) for a, b in (lst or [[0, None]])]
    out = _somar(out, trechos_ligacoes(m, partes.get("juntas") or []))
    if partes.get("inverso"):                            # as partes escolhidas ficam barra: o resto vira casca
        inv = {}
        for f in m.barras:
            L, livre, x0 = _L(m, f), [], 0.0
            for a, b in _juntar(out.get(f, []), L):
                livre.append((x0, a))
                x0 = b
            livre.append((x0, L))
            inv[f] = livre
        out = inv
    return out


# ---- modelo misto -------------------------------------------------------------------------------------------------
def converter_misto(m, trechos: dict, ajuste=None):
    """Cópia convertida com só os trechos dados em casca (ver o cabeçalho)."""
    from .casca_conversao import converter
    from .edicao.nos_barras import partir_barra
    from .modelador import adicionar_no
    mp = copy.deepcopy(m)
    partes, casca = {}, set()
    for f in sorted(trechos):
        if f not in mp.barras:
            continue
        b = mp.barras[f]
        xi, xj = np.asarray(mp.juntas[b["i"]], float), np.asarray(mp.juntas[b["j"]], float)
        L = float(np.linalg.norm(xj - xi))
        tr = _juntar(trechos[f], L)
        if not tr or L <= 1e-6:
            continue
        cortes = sorted({x for a, bb in tr for x in (a, bb) if 1.0 < x < L - 1.0})
        pecas, atual, s0 = [], f, 0.0
        for x in cortes:
            nova = partir_barra(mp, atual, adicionar_no(mp, *(xi + (xj - xi) * x / L)))
            pecas.append((atual, s0, x))
            atual, s0 = nova, x
        pecas.append((atual, s0, L))
        lst = []
        for sub, a, bb in pecas:
            em = any(t0 - 1e-6 <= (a + bb) / 2 <= t1 + 1e-6 for t0, t1 in tr)
            if em:
                casca.add(sub)
            lst.append((sub, a, bb, "casca" if em else "barra", None if em else _peca(mp, sub)))
        partes[f] = lst
    mc = converter(mp, ajuste, so=casca)
    for f, lst in partes.items():                        # pedaço sem paredes (seção maciça…) continua barra
        partes[f] = [(s, a, bb, "barra", _peca(mc, s)) if t == "casca" and s in mc.barras else (s, a, bb, t, d)
                     for s, a, bb, t, d in lst]
    mc.casca_partes = partes
    return mc


def _peca(mm, s) -> dict:
    """Barra do pedaço com as coordenadas das pontas ("xi", "xj": os nós novos não existem no modelo original)."""
    d = dict(mm.barras[s])
    d["xi"], d["xj"] = (np.asarray(mm.juntas[d[k]], float) for k in ("i", "j"))
    return d


def _passada(mm, combos) -> dict:
    """Razões de tensão por barra (pior das combinações) numa análise de 1ª ordem (solver interno)."""
    from .conversor_sap import montar_mastan
    from .solver import resolver_1a_ordem
    pior: dict = {}
    for c in combos:
        mod, mapa = montar_mastan(mm, c)
        res = resolver_1a_ordem(mod)
        for f, (x, r) in razao_tensao(mm, mapa, res).items():
            if f not in pior or r.max() > pior[f][1].max():
                pior[f] = (x, r)
    return pior


def modelo_misto(m, combos=None):
    """O modelo de análise do modo inteligente (cópia convertida; m quando é tudo barra) com avisos do que virou
    casca e por quê."""
    from .casca_conversao import converter
    cfg = config(m)
    if cfg["modo"] == "barra":
        return m
    if cfg["modo"] == "casca":
        return converter(m)
    if cfg["modo"] == "manual":
        mc = converter_misto(m, plano_manual(m, cfg["partes"]))
        mc.avisos_casca.append(f"Inteligente (partes escolhidas): {len(mc.casca_mapa)} trecho(s) em casca")
        return mc
    combos = list(combos or m.combos or m.padroes)[:12]
    plano, t_tens, porque, ligs, av = _plano_auto(m, combos, cfg["limite"])
    mc = converter_misto(m, plano)
    mc.avisos_casca.extend(av)
    for it in range(1, cfg["iter"]):                    # refaz no misto: pedaço de barra acima do limite vira casca
        novos: dict = {}
        for (f, s0), (x, r) in _passada_mista(mc, combos).items():
            k = int(np.argmax(r))
            xo = s0 + float(x[k])
            if r[k] >= cfg["limite"] and not any(a - 1e-6 <= xo <= b + 1e-6 for a, b in plano.get(f, ())):
                c = comprimento(m, f)
                novos.setdefault(f, []).append((xo - c, xo + c))
                porque.append(f"barra {m.nome_barra(f)}: razão de tensão {r[k]:.2f} em x = {xo:.0f} mm "
                              f"(passada {it + 1})")
        if not novos:
            mc.avisos_casca.append(f"Inteligente: convergiu na passada {it + 1} (nenhum trecho de barra novo acima "
                                   "do limite)")
            break
        plano = _somar(plano, novos)
        mc = converter_misto(m, plano)
    else:
        if cfg["iter"] > 1:
            mc.avisos_casca.append(f"Inteligente: {cfg['iter']} passada(s) sem convergir (ainda há trecho de barra "
                                   "acima do limite)")
    n_lig = len(ligs)
    cauda = (": " + "; ".join(porque[:8])) if porque else ""
    mc.avisos_casca.append(f"Inteligente: {n_lig} ligação(ões) em casca (trecho junto do nó); "
                           f"{len(t_tens)} barra(s) com razão de tensão ≥ {cfg['limite']:g}{cauda}")
    return mc


def _plano_auto(m, combos, limite):
    """1ª passada em barras: (trechos das ligações escolhidas + dos mais tensionados + das barras sob chapa, trechos
    de tensão, porquê, ligações escolhidas, avisos da escolha) — nucleo/casca_int_ligacoes, casca_int_chapas."""
    from .casca_int_chapas import trechos_chapas
    from .casca_int_ligacoes import escolher, limitar_barras, maximo
    mb = copy.deepcopy(m)
    CC.definir_modelo(mb, "barras")
    raz = _passada(mb, combos)
    t_todos, porque = trechos_tensao(m, raz, limite)
    t_tens = limitar_barras(t_todos, raz, maximo(m))
    porque = [p for f, p in zip(t_todos, porque) if f in t_tens]
    ligs, av = escolher(m, raz, ligacoes(m))
    t_ch, p_ch = trechos_chapas(m)                             # casca-6: viga sob chapa vira casca (chapa na mesa)
    return _somar(_somar(trechos_ligacoes(m, ligs), t_tens), t_ch), t_tens, porque + p_ch, ligs, av


def previa(m, combos=None) -> tuple[set, set]:
    """(barras com trecho em casca, nós de ligação em casca) do modo escolhido — para mostrar antes de rodar."""
    cfg = config(m)
    if cfg["modo"] == "barra":
        return set(), set()
    if cfg["modo"] == "casca":
        return set(m.barras), set(m.juntas)
    if cfg["modo"] == "manual":
        p = cfg["partes"]
        tr = plano_manual(m, p)
        return {f for f, v in tr.items() if v}, set(p.get("juntas") or ())
    tr, _, _, ligs, _ = _plano_auto(m, list(combos or m.combos or m.padroes)[:12], cfg["limite"])
    return set(tr), ligs


def _passada_mista(mc, combos) -> dict:
    """{(barra original, início do pedaço): (x, razão)} dos pedaços que ficaram barra no modelo misto."""
    orig = {d[0]: (f, d[1]) for f, v in mc.casca_partes.items() for d in v}
    return {orig.get(s, (s, 0.0)): xr for s, xr in _passada(mc, combos).items()}
