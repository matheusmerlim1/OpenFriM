"""Envoltória das rodadas para o diagnóstico (nucleo/diagnostico): maiores esforços e deslocamentos, apoios com as
maiores reações (e arrancamento) e barras com flecha acima do limite; e os nomes/números do texto do parecer."""
from __future__ import annotations

import numpy as np


def _b(v: float, casas: int = 2) -> str:
    """Número com vírgula decimal (texto do diagnóstico)."""
    return f"{float(v):.{casas}f}".replace(".", ",")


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
