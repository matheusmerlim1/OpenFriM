"""Diagnóstico da análise (pedido de 18/dez): depois de rodar e verificar, um parecer em português claro — qual o
maior esforço e onde, o que falha (barras com razão > 1 e por qual verificação: flexão, compressão/flambagem,
tração, cisalhamento, combinada; tubos e abraçadeiras da EN 12811-1; flechas acima do limite), os apoios com as
maiores reações (e arrancamento) e O QUE FAZER (próximo perfil do catálogo que passa, travar a barra no meio,
contraventar, perfil com inércia suficiente para a flecha, apoio intermediário).

Sem Qt: diagnosticar(proj, aisc, abrac_res) → dict; o texto vem de nucleo.diagnostico_texto. Não roda análise
nenhuma — usa as rodadas já feitas (proj.rodadas) e o resultado da verificação (Projeto.verificar_aisc)."""
from __future__ import annotations

import copy
import weakref

import numpy as np

from nucleo import detalhes_verificacao as DV
from nucleo import diagnostico_sugestoes as SG
from nucleo import projeto_rodadas as PR
from nucleo.detalhes_barra import _sec_mat

LIMITE_ATENCAO = 0.90                    # razão a partir da qual a barra entra em "no limite"
MAX_SUGESTOES = 20                       # barras (as piores) que recebem a busca de perfil no catálogo
DOMINANTE = 0.70                         # parcela ≥ 70 % do total: a verificação "é" essa; abaixo: combinada


def _b(v: float, casas: int = 2) -> str:
    """Número com vírgula decimal (texto do diagnóstico)."""
    return f"{float(v):.{casas}f}".replace(".", ",")


def _rodadas(proj, analise: str) -> list:
    return [rod for (c, a), rod in PR.em_ordem(proj) if a == analise]


def _nome_barra(m, f) -> str:
    return m.nome_barra(f) if hasattr(m, "nome_barra") else str(f)


def _nome_no(m, j) -> str:
    return m.nome_junta(j) if hasattr(m, "nome_junta") else str(j)


def _primeiro_maior(v: np.ndarray, tol: float = 1e-12) -> list[int]:
    """Posições em que o laço "se v > melhor + tol: melhor = v" (melhor começa em 0) troca o melhor, em ordem —
    sem passar por todos: melhor ≥ (maior anterior) − tol sempre, então só concorrem os v acima disso."""
    if not len(v):
        return []
    antes = np.fmax.accumulate(np.r_[0.0, v[:-1]])      # maior valor antes de cada posição (0 = o inicial)
    out, melhor = [], 0.0
    for k in np.flatnonzero(v > antes - tol).tolist():
        if v[k] > melhor + tol:
            melhor = v[k]
            out.append(k)
    return out


def maximos(proj, rods: list) -> list[dict]:
    """Maiores esforços (envoltória das rodadas): compressão, tração, cortante, momento, torção e deslocamento.
    [{grandeza, valor, unidade, onde, combo, barra|no, estacao}]. Em lote (18/dez, rodada 6: 6,3 milhões de chamadas
    no andaime de 17 mil barras): por grandeza, as rodadas em ordem e as linhas da tabela em ordem — o mesmo
    resultado do laço linha a linha (o 1º que passa o maior anterior + 1e-12)."""
    from .saida_sap import esforcos_colunas, mastan_para_sap6
    m = proj.sap
    best: dict = {}
    seq: dict = {k: [] for k in ("comp", "trac", "V", "M3", "M2", "T", "U", "Uh")}
    for rod in rods:
        mapa, res = proj.mapa(rod.combo), rod.passos[-1]
        est, c = esforcos_colunas(m, mapa, res)
        on = (est["frame"], est["x"], rod.combo)
        for k, v in (("comp", -c["P"]), ("trac", c["P"]), ("V", np.hypot(c["V2"], c["V3"])), ("M3", np.abs(c["M3"])),
                     ("M2", np.abs(c["M2"])), ("T", np.abs(c["T"]))):
            seq[k].append((v, on))
        js = sorted(m.juntas)
        d = mastan_para_sap6(res.desloc[np.array([mapa["juntas"][j] - 1 for j in js], int)].T)
        on = (js, None, rod.combo)
        q = [np.power(x, np.full_like(x, 2.0)) for x in d[:3]]   # x ** 2 do escalar (pow da libm, não x·x)
        seq["U"].append((np.sqrt(q[0] + q[1] + q[2]), on))
        seq["Uh"].append((np.hypot(d[0], d[1]), on))
    for k, partes in seq.items():
        if not partes:
            continue
        v = np.concatenate([np.asarray(a, float) for a, _ in partes])
        ks = _primeiro_maior(v)
        if not ks:
            continue
        i = ks[-1]
        for a, (ids, xs, combo) in partes:              # a rodada e a linha da posição i
            if i < len(a):
                break
            i -= len(a)
        best[k] = ({"valor": float(a[i]), "no": ids[i], "combo": combo} if xs is None else
                   {"valor": float(a[i]), "barra": ids[i], "estacao": xs[i], "combo": combo})
    nomes = {"comp": ("Força normal de compressão", "kN"), "trac": ("Força normal de tração", "kN"),
             "V": ("Cortante resultante", "kN"), "M3": ("Momento fletor M3 (eixo forte)", "kN·m"),
             "M2": ("Momento fletor M2 (eixo fraco)", "kN·m"), "T": ("Torção", "kN·m"),
             "U": ("Deslocamento total de nó", "mm"), "Uh": ("Deslocamento horizontal de nó", "mm")}
    out = []
    for k, (g, u) in nomes.items():
        if k in best:
            b = best[k]
            onde = (f"barra {_nome_barra(m, b['barra'])}, a {_b(b['estacao'], 0)} mm do nó I" if "barra" in b
                    else f"nó {_nome_no(m, b['no'])}")
            out.append({"grandeza": g, "unidade": u, "onde": onde, **b})
    return out


def reacoes(proj, rods: list, n: int = 5) -> dict:
    """Apoios com as maiores reações (envoltória): {"maiores": [...], "arrancamento": [...]} — F em kN, M em kN·m.
    Arrancamento = F3 < 0 (o apoio puxa a estrutura para baixo: chumbador/ancoragem tracionados)."""
    m = proj.sap
    por_no: dict = {}
    arr: dict = {}
    for rod in rods:
        for d in proj.reacoes(rod):
            F = float(np.sqrt(d["F1"] ** 2 + d["F2"] ** 2 + d["F3"] ** 2))
            j = d["Joint"]
            if F > por_no.get(j, {"F": -1.0})["F"]:
                por_no[j] = {"no": j, "nome": _nome_no(m, j), "F": F, "combo": rod.combo,
                             **{k: float(d[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")}}
            if d["F3"] < min(-1e-6, arr.get(j, {"F3": 0.0})["F3"]):           # o mais negativo do nó
                arr[j] = {"no": j, "nome": _nome_no(m, j), "F3": float(d["F3"]), "combo": rod.combo}
    maiores = sorted(por_no.values(), key=lambda x: -x["F"])[:n]
    media = float(np.mean([v["F"] for v in por_no.values()])) if por_no else 0.0     # reação "alta" (andaime)
    return {"maiores": maiores, "arrancamento": sorted(arr.values(), key=lambda x: x["F3"]), "media": media,
            "n_apoios": len(por_no)}


def flechas(proj, rods: list, limite: float = 360.0) -> list[dict]:
    """Barras com flecha relativa acima de L/limite (envoltória). [{barra, flecha, L, limite_mm, razao, combo}]."""
    from nucleo.memoria_calculo.calculos import flechas as fl
    env: dict = {}
    for rod in rods:
        for f, (dlt, L, x) in fl(proj, rod).items():
            lim = L / limite if limite else 0.0
            rz = abs(dlt) / lim if lim else 0.0
            if rz > env.get(f, {"razao": -1.0})["razao"]:
                env[f] = {"barra": f, "flecha": abs(dlt), "L": L, "x": x, "limite_mm": lim, "razao": rz,
                          "combo": rod.combo, "limite": limite}
    return sorted((e for e in env.values() if e["razao"] > 1.0), key=lambda e: -e["razao"])


def _vertical(m, f) -> bool:
    b = m.barras[f]
    d = np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)
    L = float(np.linalg.norm(d))
    return L > 0 and abs(d[2]) / L > 0.7


def classificar(r: dict, sec=None, E=None, Fy=None) -> dict:
    """Por qual verificação a barra falha: {"modo", "texto", "parcelas", "dominante"}. modo ∈ compressao,
    flambagem, tracao, flexao_forte, flexao_fraca, flambagem_lateral, combinada."""
    pc = DV.parcelas_norma(r, sec, E, Fy)
    tot = pc["total"] or sum(t["valor"] for t in pc["termos"]) or 1.0
    termos = [t for t in pc["termos"] if t["valor"] > 0]
    dom = max(termos, key=lambda t: t["valor"]) if termos else None
    d = r.get("detalhes", {}) or {}
    comp = (d.get("Pr", 0.0) < 0) if "fa" not in d else (d["fa"] < 0)
    out = {"parcelas": pc, "dominante": dom}
    if dom is None:
        return {**out, "modo": "combinada", "texto": "interação de esforços"}
    frac = dom["valor"] / tot
    nome = dom["nome"]
    if frac < DOMINANTE:
        partes = " + ".join(f"{t['nome'].split(' (')[0].lower()} ({_b(100 * t['valor'] / tot, 0)} %)"
                            for t in sorted(termos, key=lambda t: -t["valor"]))
        return {**out, "modo": "combinada", "texto": f"flexo-{'compressão' if comp else 'tração'} combinada: {partes}"}
    if nome.startswith("Força normal"):
        if not comp:
            return {**out, "modo": "tracao", "texto": f"tração ({_b(100 * frac, 0)} % da razão)"}
        dc = d.get("compressao", {}) or {}
        fcr, modo_fl = dc.get("Fcr"), dc.get("modo", "")
        if fcr and Fy and fcr < 0.75 * Fy:
            return {**out, "modo": "flambagem", "texto": f"compressão com flambagem ({modo_fl}: Fcr = {_b(fcr, 0)} MPa, "
                    f"{_b(100 * fcr / Fy, 0)} % de Fy) — {_b(100 * frac, 0)} % da razão"}
        if "fa" in d and d.get("Fa") and Fy and d["Fa"] < 0.45 * Fy:
            return {**out, "modo": "flambagem", "texto": f"compressão com flambagem (Fa = {_b(d['Fa'], 0)} MPa, "
                    f"{_b(100 * d['Fa'] / Fy, 0)} % de Fy)"}
        return {**out, "modo": "compressao", "texto": f"compressão ({_b(100 * frac, 0)} % da razão)"}
    if "fraco" in nome:
        return {**out, "modo": "flexao_fraca", "texto": f"flexão no eixo fraco M22 ({_b(100 * frac, 0)} % da razão)"}
    dx = d.get("flexao_x", {}) or {}
    if dx.get("Mp") and d.get("Mcx") and dx.get("Lp") is not None and r.get("L", 0) > dx["Lp"] \
            and str(dx.get("eq", "")).startswith("F2"):
        return {**out, "modo": "flambagem_lateral", "texto": f"flexão no eixo forte M33 com flambagem lateral com "
                f"torção (L = {_b(r['L'], 0)} mm > Lp = {_b(dx['Lp'], 0)} mm) — {_b(100 * frac, 0)} % da razão"}
    return {**out, "modo": "flexao_forte", "texto": f"{nome.split(' (')[0].lower()} ({_b(100 * frac, 0)} % da razão)"}


def _sugestoes_barra(proj, f: int, r: dict, modo: str, pts: dict) -> list[dict]:
    """[{acao, texto, ...}] para uma barra que não passa (pela norma de barras)."""
    out = []
    p = SG.proximo_perfil(proj, f, r, pts)
    if p:
        out.append({"acao": "trocar_perfil", **p, "texto": f"trocar {r['secao']} por {p['perfil']} ({p['familia']}): "
                    f"razão {_b(r['razao'], 2)} → {_b(p['razao'], 2)}, área +{_b(p['acrescimo'], 0)} %"})
    else:
        out.append({"acao": "trocar_perfil", "perfil": None, "texto": "nenhum perfil da mesma família do catálogo "
                    "passa com estes esforços: mudar de família (perfil mais alto/caixão) ou redistribuir a carga"})
    if modo in ("flambagem", "compressao", "flambagem_lateral", "combinada", "flexao_fraca"):
        t = SG.travamento(proj, f, r, pts)
        if t and t["razao"] < r["razao"] * 0.97:
            alvo = "o banzo comprimido (flambagem lateral)" if modo == "flambagem_lateral" else "a barra"
            ok = "passa" if t["razao"] <= 1 else "ainda não passa"
            out.append({"acao": "travar", **t, "texto": f"travar {alvo} no meio do vão (L {_b(t['L'], 0)} → "
                        f"{_b(t['L2'], 0)} mm): razão estimada {_b(t['razao'], 2)} — {ok}"})
    if modo in ("flexao_forte", "flexao_fraca", "flambagem_lateral", "combinada") and not _vertical(proj.sap, f):
        out.append({"acao": "reduzir_vao", "texto": "reduzir o vão com um apoio/escora intermediário (o momento de "
                    "viga biapoiada cai a ~1/4 com o vão pela metade)"})
    return out


def _falha_barra(proj, f: int, r: dict, pts: dict | None, sugerir: bool) -> dict:
    sec, E, _, Fy = _sec_mat(proj.sap, f)
    c = classificar(r, sec, E, Fy)
    item = {"tipo": "barra", "barra": f, "nome": _nome_barra(proj.sap, f), "secao": r["secao"], "razao": r["razao"],
            "combo": r["combo"], "estacao": r["estacao"], "eq": r["eq"], "norma": r.get("norma", ""),
            "modo": c["modo"], "verificacao": c["texto"],
            "parcelas": [(t["nome"], t["valor"]) for t in c["parcelas"]["termos"]], "sugestoes": []}
    if sugerir:
        item["sugestoes"] = _sugestoes_barra(proj, f, r, c["modo"], pts if pts is not None else SG.estacoes_todas(proj, f))
    return item


def _falhas_en12811(proj, abrac_res: dict | None) -> list[dict]:
    """Tubos (EN 12811-1 eq. 9) e abraçadeiras com razão > 1."""
    out = []
    te = (abrac_res or {}).get("tubos_en") or {}
    for x in te.get("tubos", []):
        if x["razao"] > 1:
            gov = "cortante (V/Vpl,d)" if x.get("governa") == "V" else "força normal + flexão (eq. 9)"
            out.append({"tipo": "tubo", "barra": x["barra"], "nome": _nome_barra(proj.sap, x["barra"]),
                        "razao": x["razao"], "combo": x["combo"], "verificacao": f"tubo de andaime — {gov}",
                        "sugestoes": [{"acao": "travar", "texto": "reduzir o vão do tubo (travessa/abraçadeira a mais "
                                       "no meio) ou usar tubo duplo no trecho"}]})
    for a in (abrac_res or {}).get("abracadeiras", []):
        if a["razao"] > 1:
            g = a["governa"]
            if str(g).startswith("Fs") or g == "(10)":
                s = "acrescentar abraçadeira de segurança (encosto) junto a esta, ou abraçadeira de classe B"
            elif g == "Fp":
                s = "arrancamento: mudar a ligação para abraçadeira em cruz com encosto ou reduzir a força no nó"
            else:
                s = "momento na abraçadeira: travar o nó com diagonal para tirar o momento da ligação"
            out.append({"tipo": "abracadeira", "no": a["no"], "nome": _nome_no(proj.sap, a["no"]), "razao": a["razao"],
                        "combo": a["combo"], "verificacao": f"abraçadeira {a['tipo']} — governa {g}",
                        "tipo_abr": a["tipo"], "governa": g, "tubos": a.get("tubos", 1), "feature": a.get("feature"),
                        "papel2": a.get("papel2"),
                        "sugestoes": [{"acao": "abracadeira", "texto": s}]})
    return out


_CACHE: dict = {}             # id(projeto) → (referência fraca ao projeto, chave, diagnóstico) — só o último


def _chave(proj, aisc, abrac_res, args) -> tuple:
    """O que decide o diagnóstico: as MESMAS rodadas, verificação e abraçadeiras (objetos, por identidade — cada
    análise/verificação nova é outro objeto), os mesmos parâmetros e o mesmo modelo."""
    m = proj.sap
    return (m, len(m.barras), len(m.juntas), aisc, abrac_res, args, tuple(proj.rodadas.items()))


def _igual(a: tuple, b: tuple) -> bool:
    return len(a) == len(b) and all(x is y or (type(x) in (int, tuple) and x == y) for x, y in zip(a[:6], b[:6])) \
        and len(a[6]) == len(b[6]) and all(k1 == k2 and r1 is r2 for (k1, r1), (k2, r2) in zip(a[6], b[6]))


def diagnosticar(proj, aisc: dict | None = None, abrac_res: dict | None = None, analise: str = "1a",
                 limite_flecha: float = 360.0, sugerir: bool = True, cortante: bool = True) -> dict:
    """Diagnóstico completo: {"ok", "analise", "norma", "maximos", "falhas", "atencao", "flechas", "reacoes",
    "gerais", "n_barras", "n_verificadas"}. falhas = barras (norma), cortante, tubos, abraçadeiras e flechas,
    da maior razão para a menor, cada uma com "verificacao" (por que falha) e "sugestoes" (o que fazer).
    Guardado por rodada (18/dez): o botão Diagnóstico, a memória Word, o SMath e o PowerPoint da mesma análise
    não refazem a conta (~7 s no modelo grande) — cada um recebe uma cópia."""
    ch = _chave(proj, aisc, abrac_res, (analise, float(limite_flecha), bool(sugerir), bool(cortante)))
    velho = _CACHE.get(id(proj))
    if velho is not None and velho[0]() is proj and _igual(velho[1], ch):
        return copy.deepcopy(velho[2])
    d = _diagnosticar(proj, aisc, abrac_res, analise, limite_flecha, sugerir, cortante)
    try:
        ref = weakref.ref(proj, lambda _: _CACHE.clear())       # projeto fechado: solta o modelo guardado
    except TypeError:                                     # objeto sem referência fraca: não guarda
        return d
    _CACHE.clear()
    _CACHE[id(proj)] = (ref, ch, copy.deepcopy(d))
    return d


def _diagnosticar(proj, aisc, abrac_res, analise, limite_flecha, sugerir, cortante) -> dict:
    """A conta do diagnóstico (diagnosticar guarda o resultado por rodada)."""
    m = proj.sap
    rods = _rodadas(proj, analise)
    aisc = aisc or {}
    norma = next(iter(aisc.values()))["norma"] if aisc else None
    metodo = next(iter(aisc.values())).get("metodo") if aisc else None
    falhas, atencao = [], []
    ordem = sorted(aisc.items(), key=lambda kv: -kv[1]["razao"])
    cache_pts: dict = {}
    aco = proj.combos_aco()                  # uma vez: ~5 ms cada, × 11 mil barras no modelo grande (18/dez)
    for k, (f, r) in enumerate(ordem):
        if r["razao"] > 1.0:
            pts = cache_pts.setdefault(f, SG.estacoes_todas(proj, f, analise, aco))
            falhas.append(_falha_barra(proj, f, r, pts, sugerir and k < MAX_SUGESTOES))
        elif r["razao"] >= LIMITE_ATENCAO:
            atencao.append({"barra": f, "nome": _nome_barra(m, f), "secao": r["secao"], "razao": r["razao"],
                            "combo": r["combo"]})
    if cortante and aisc:
        lote = SG.cortantes_acima(proj, [f for f, _ in ordem], analise, aco, norma, metodo)   # em lote (18/dez)
        for f, r in ordem:
            if lote is not None:
                v = lote.get(f)
            else:
                v = SG.cortante(proj, f, cache_pts.get(f) or SG.estacoes_todas(proj, f, analise, aco), norma, metodo)
            if v and v["razao"] > 1.0:
                falhas.append({"tipo": "cortante", "barra": f, "nome": _nome_barra(m, f), "secao": r["secao"],
                               "razao": v["razao"], "combo": v["combo"], "estacao": v["estacao"],
                               "verificacao": f"cisalhamento {v['eixo']} (estimativa {v['criterio']}): V = "
                               f"{_b(v['V'], 1)} kN > Vc = {_b(v['Vc'], 1)} kN",
                               "sugestoes": [{"acao": "trocar_perfil", "texto": "perfil de alma mais espessa/alta, "
                                              "ou enrijecedor/chapa de reforço da alma no trecho"}]})
    falhas += _falhas_en12811(proj, abrac_res)
    fl = flechas(proj, rods, limite_flecha) if rods and limite_flecha > 0 else []   # 0 = flecha verificada à parte
    for e in fl:
        f = e["barra"]
        sug = []
        p = SG.inercia_para_flecha(proj, f, e["razao"]) if sugerir else None
        if p:
            sug.append({"acao": "trocar_perfil", **p, "texto": f"perfil com I ≥ {_b(p['I_necessario'] / 1e6, 1)}·10⁶ mm⁴ "
                        f"(atual {_b(p['I_atual'] / 1e6, 1)}·10⁶): {p['perfil']}"})
        sug.append({"acao": "contraventar", "texto": "contraventar o pilar (diagonal) para tirar o deslocamento "
                    "lateral"} if _vertical(m, f) else {"acao": "reduzir_vao", "texto": "apoio intermediário: a flecha "
                    "de viga cai ~16× com o vão pela metade (∝ L⁴)"})
        falhas.append({"tipo": "flecha", "barra": f, "nome": _nome_barra(m, f),
                       "secao": m.barras[f]["secao"], "razao": e["razao"], "combo": e["combo"],
                       "verificacao": f"flecha {_b(e['flecha'], 1)} mm > L/{limite_flecha:g} = {_b(e['limite_mm'], 1)} mm",
                       "sugestoes": sug})
    falhas.sort(key=lambda x: -x["razao"])
    mx = maximos(proj, rods) if rods else []
    d = {"ok": not falhas, "analise": analise, "norma": norma, "metodo": metodo, "maximos": mx, "falhas": falhas,
         "atencao": atencao, "flechas": fl, "reacoes": reacoes(proj, rods) if rods else {"maiores": [],
                                                                                         "arrancamento": []},
         "n_barras": len(m.barras), "n_verificadas": len(aisc), "limite_flecha": limite_flecha}
    andaime = False
    if sugerir:                                   # tubo de andaime: feixe, travar, carga, abraçadeira, apoio (18/dez)
        from nucleo import diagnostico_andaime as DA
        andaime = DA.aplicar(proj, {**d, "falhas": falhas[:MAX_SUGESTOES * 2]}, aisc, abrac_res, cache_pts)
    from nucleo.equilibrio import das_rodadas            # ΣR ≠ ΣF numa rodada (23/dez): primeiro de tudo
    d["gerais"] = das_rodadas(rods) + _gerais(proj, falhas, mx, andaime)
    return d


def _gerais(proj, falhas: list, mx: list, andaime: bool = False) -> list[str]:
    """Sugestões para a estrutura como um todo (contraventamento, ancoragem, rodar de novo)."""
    m = proj.sap
    out = []
    pil = [x for x in falhas if x["tipo"] == "barra" and _vertical(m, x["barra"])
           and x["modo"] in ("flexao_forte", "flexao_fraca", "combinada", "flambagem", "flambagem_lateral")]
    uh = next((x for x in mx if x["grandeza"].startswith("Deslocamento horizontal")), None)
    zs = [p[2] for p in m.juntas.values()] if m.juntas else [0.0]
    altura = max(zs) - min(zs)
    deriva = bool(uh and altura > 0 and uh["valor"] > altura / 300)
    if pil or deriva:
        motivo = (f"{len(pil)} pilar(es) falham por flexão/flambagem" if pil else "") + \
                 (" e " if pil and deriva else "") + \
                 (f"deslocamento horizontal {_b(uh['valor'], 1)} mm > H/300 = {_b(altura / 300, 1)} mm" if deriva else "")
        out.append(f"Acrescentar contraventamento (diagonais em X ou K) nos painéis dos pilares: {motivo}. A diagonal "
                   "leva a força horizontal por tração/compressão e tira o momento dos pilares.")
    if any(x["acao"] == "trocar_perfil" and x.get("perfil") for f in falhas for x in f.get("sugestoes", [])):
        out.append("Depois de trocar perfis, rode a análise de novo: a rigidez muda e, em estrutura hiperestática, os "
                   "esforços se redistribuem (as razões das sugestões usam os esforços atuais).")
    if andaime:
        out.append("Andaime: depois de mudar feixe, travamento, carga, abraçadeira ou apoio, rode a análise, Verificar "
                   "norma (F6) e Analisar abraçadeiras de novo — tubo e abraçadeira a mais mudam a rigidez e os esforços "
                   "se redistribuem (as razões estimadas usam os esforços atuais).")
    return out
