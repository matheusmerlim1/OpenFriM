"""Linhas Max/Min das combinações Envelope, Absolute Add, SRSS e Range nas tabelas de resultado (erros-38), como o
SAP2000 as mostra: Joint Displacements, Joint Reactions e Element Forces - Frames com OutputCase = a combinação,
CaseType "Combination" e StepType "Max" / "Min".

Regra de cada tipo sobre os casos que ela soma (fator × resultado de cada um, componente a componente, como o aço
em nucleo/normas/envoltoria_aco — conferido no SAP2000 26, bateria_sap_erros37 "casos"):
    Envelope      Max = max(f·v)          Min = min(f·v)
    Absolute Add  Max = Σ|f·v|            Min = −Max
    SRSS          Max = √Σ(f·v)²          Min = −Max
    Range         Max = Σ max(f·v, 0)     Min = Σ min(f·v, 0)
Entram as combinações cujos membros (combinações lineares, casos ou padrões) já têm rodada na mesma análise (não a
de flambagem); membro que é outra Envelope/Max-Min: fica de fora (o SAP2000 também não soma envoltórias). Os esforços
só quando os membros têm as mesmas estações (cargas concentradas em pontos diferentes mudam os cortes da malha)."""
from __future__ import annotations

import numpy as np

TIPOS = ("Envelope", "Absolute Add", "SRSS", "Range")
DESL = ("U1", "U2", "U3", "R1", "R2", "R3")
REAC = ("F1", "F2", "F3", "M1", "M2", "M3")
ESF = ("P", "V2", "V3", "T", "M2", "M3")


def regra(tipo: str, V: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(Max, Min) da pilha V (membros × …) já com os fatores."""
    if tipo == "Envelope":
        return V.max(axis=0), V.min(axis=0)
    if tipo == "Range":
        return np.clip(V, 0.0, None).sum(axis=0), np.clip(V, None, 0.0).sum(axis=0)
    mx = np.abs(V).sum(axis=0) if tipo == "Absolute Add" else np.sqrt((V * V).sum(axis=0))
    return mx, -mx


def _membros(m, d: dict) -> list | None:
    out = []
    for caso, f in d.get("casos") or []:
        if (m.combos.get(caso) or {}).get("tipo") in TIPOS:
            return None
        out.append((caso, float(f)))
    return out or None


def _pilha(rows_por_membro: list, chave, campos) -> tuple[list, np.ndarray] | None:
    """(chaves das linhas, V (membros × linhas × campos)) se todos os membros têm as mesmas linhas."""
    ks = [[chave(r) for r in rows] for rows in rows_por_membro]
    if any(k != ks[0] for k in ks[1:]):
        return None
    return ks[0], np.array([[[float(r[c]) for c in campos] for r in rows] for rows in rows_por_membro], float)


def tabelas(proj, rodadas: list) -> dict:
    """{nome da tabela: [linhas sem a coluna StepType → (prefixo, step, valores)]} — ver linhas()."""
    out = {"Joint Displacements": [], "Joint Reactions": [], "Element Forces - Frames": []}
    m = proj.sap
    por = {(r.combo, r.analise): r for r in rodadas}
    for an in dict.fromkeys(r.analise for r in rodadas if r.analise != "flamb"):
        for nome, d in m.combos.items():
            if d.get("tipo") not in TIPOS or (nome, an) in por:
                continue
            mem = _membros(m, d)
            rods = [(proj.rodadas.get((c, an)), f) for c, f in mem or ()]
            if not rods or any(r is None or r.final.desloc is None for r, _ in rods):
                continue
            for tab, ler, chave, campos in (
                    ("Joint Displacements", proj.deslocamentos_juntas, lambda r: (r["Joint"],), DESL),
                    ("Joint Reactions", proj.reacoes, lambda r: (r["Joint"],), REAC),
                    ("Element Forces - Frames", proj.esforcos, lambda r: (r["Frame"], float(r["Station"])), ESF)):
                p = _pilha([ler(r) for r, _ in rods], chave, campos)
                if p is None:
                    continue
                ks, V = p
                V = V * np.array([f for _, f in rods], float)[:, None, None]
                for step, A in zip(("Max", "Min"), regra(d["tipo"], V)):
                    out[tab] += [[*k, nome, "Combination", step, *map(float, a)] for k, a in zip(ks, A)]
    return out


def juntar(tabs: list, extra: dict) -> list:
    """As tabelas de tabelas_sap com a coluna StepType (depois de CaseType) e as linhas Max/Min — só quando há
    linhas Max/Min (sem elas as tabelas ficam como antes)."""
    if not any(extra.values()):
        return tabs
    out = []
    for nome, cols, lin in tabs:
        if nome in extra and "CaseType" in cols:
            k = cols.index("CaseType") + 1
            cols = cols[:k] + ["StepType"] + cols[k:]
            lin = [r[:k] + [""] + r[k:] for r in lin] + extra[nome]
        out.append((nome, cols, lin))
    return out
