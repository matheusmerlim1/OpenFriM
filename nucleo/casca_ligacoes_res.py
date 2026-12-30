"""Tensões nas ligações em casca (casca-5, 29/dez: "análise inteligente — von Mises nas ligações no resultado e no
relatório"). Para cada junta de ligação do modelo (casca_inteligente.ligacoes), a maior von Mises (pior face) das
cascas cujo centro fica a até o trecho da ligação (casca_inteligente.comprimento das barras do nó) da junta, o fy do
aço das barras do nó e a razão σvm/fy. Vale para Inteligente e Cascas; em Barras não há cascas (lista vazia)."""
from __future__ import annotations

import numpy as np

from . import casca_config as CC


def _fy(m, juntas_barras: list) -> float | None:
    fys = []
    for f in juntas_barras:
        s = m.secoes.get(m.barras[f]["secao"]) or {}
        fy = (m.materiais.get(s.get("Material")) or {}).get("Fy")
        if fy:
            fys.append(float(fy))
    return min(fys) if fys else None


def tensoes(proj, rod, passo: int = -1) -> list[dict]:
    """[{"junta", "vm", "fy", "razao", "n"}] das ligações com casca em volta, da maior von Mises para a menor."""
    from . import casca_inteligente as CI
    from .casca_tensoes import cascas
    m = proj.sap
    if not CC.em_cascas(m) or rod is None or rod.passos[passo].desloc is None:
        return []
    c = cascas(proj, rod.combo, rod, passo)
    if not c or "vm" not in c:
        return []
    mod = proj.malha_geo(rod.combo)
    X = proj.para_sap(rod.combo, np.array([[n.x, n.y, n.z] for n in mod.nos], float))   # malha (Y vertical) → SAP
    centro = X[c["quads"]].mean(axis=1)
    vm = np.asarray(c["vm"], float)
    por_junta: dict = {}
    for f, b in m.barras.items():
        for k in ("i", "j"):
            por_junta.setdefault(b[k], []).append(f)
    out = []
    for j in sorted(CI.ligacoes(m)):
        fs = por_junta.get(j) or []
        if not fs:
            continue
        R = max(CI.comprimento(m, f, j) for f in fs) + 1.0
        perto = np.linalg.norm(centro - np.asarray(m.juntas[j], float), axis=1) <= R
        if not perto.any():
            continue
        v = float(vm[perto].max())
        fy = _fy(m, fs)
        out.append({"junta": j, "vm": v, "fy": fy, "razao": v / fy if fy else None, "n": int(perto.sum())})
    out.sort(key=lambda r: -r["vm"])
    return out


def word(d, res: list[dict], tabela, br) -> None:
    """Seção "Ligações" do relatório Word: a pior von Mises de cada ligação em casca, por combinação."""
    lin = [[r["combo"], str(x["junta"]), br(x["vm"], 1), br(x["fy"], 0) if x["fy"] else "–",
            br(x["razao"], 3) if x["razao"] is not None else "–", str(x["n"])]
           for r in res for x in r.get("ligacoes") or ()]
    if not lin:
        return
    d.add_heading("Ligações (cascas)", 1)
    d.add_paragraph("Maior tensão de von Mises (pior face, no centro dos elementos) das cascas de cada ligação — "
                    "trecho de cada barra junto do nó que virou casca. A tensão local inclui a concentração na "
                    "ligação; a verificação das barras pela norma segue pelos esforços.")
    tabela(d, ["Comb.", "Junta", "σvm máx. (MPa)", "fy (MPa)", "σvm/fy", "Elementos"], lin,
           [1.6, 1.6, 3.0, 2.2, 2.0, 2.2])
