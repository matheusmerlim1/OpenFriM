"""Descrição das combinações (ex.: as da EN 12811-1, nucleo.en12811_combos._gravar) e a marca "combinação já majorada
(ELU)" (nucleo.combos_majoradas) no .$2k: o SAP2000 não tem campo para elas, então vão na tabela própria
"OPENSEES INTERFACE - COMBINACOES" (Combo, Descricao, Majorada = Yes/No). Arquivo antigo, sem a tabela ou sem a
coluna, abre igual (sem descrição; marca não informada = a sugerida pelos fatores); gravação "limpa" para o SAP2000
deixa a tabela de fora."""
from __future__ import annotations

TABELA = "OPENSEES INTERFACE - COMBINACOES"


def linhas_s2k(m) -> list[dict]:
    """Uma linha por combinação com descrição ou marca de majorada (aspas viram apóstrofo: o .$2k delimita texto
    com aspas)."""
    out = []
    for c, d in m.combos.items():
        r = {"Combo": c}
        if str(d.get("descricao") or "").strip():
            r["Descricao"] = str(d["descricao"]).replace('"', "'")
        if d.get("majorada") is not None:
            r["Majorada"] = "Yes" if d["majorada"] else "No"
        if len(r) > 1:
            out.append(r)
    return out


def ler_s2k(m, linhas: list[dict] | None) -> None:
    """Põe a descrição de volta nas combinações que existem (as que não estão no modelo são ignoradas)."""
    for r in linhas or []:
        c = r.get("Combo")
        c = str(int(c)) if isinstance(c, float) and c.is_integer() else str(c)
        d = r.get("Descricao")
        if c in m.combos and d not in (None, ""):
            m.combos[c]["descricao"] = str(int(d)) if isinstance(d, float) and d.is_integer() else str(d)
        mj = str(r.get("Majorada") or "").strip().lower()
        if c in m.combos and mj in ("yes", "no", "sim", "não", "nao", "true", "false"):
            m.combos[c]["majorada"] = mj in ("yes", "sim", "true")
