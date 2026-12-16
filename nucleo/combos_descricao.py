"""Descrição das combinações (ex.: as da EN 12811-1, nucleo.en12811_combos._gravar) no .$2k: o SAP2000 não tem campo
para ela, então vai na tabela própria "OPENSEES INTERFACE - COMBINACOES" (Combo, Descricao). Arquivo antigo, sem a
tabela, abre igual (combinações sem descrição); gravação "limpa" para o SAP2000 deixa a tabela de fora."""
from __future__ import annotations

TABELA = "OPENSEES INTERFACE - COMBINACOES"


def linhas_s2k(m) -> list[dict]:
    """Uma linha por combinação com descrição (aspas viram apóstrofo: o .$2k delimita texto com aspas)."""
    return [{"Combo": c, "Descricao": str(d["descricao"]).replace('"', "'")}
            for c, d in m.combos.items() if str(d.get("descricao") or "").strip()]


def ler_s2k(m, linhas: list[dict] | None) -> None:
    """Põe a descrição de volta nas combinações que existem (as que não estão no modelo são ignoradas)."""
    for r in linhas or []:
        c = r.get("Combo")
        c = str(int(c)) if isinstance(c, float) and c.is_integer() else str(c)
        d = r.get("Descricao")
        if c in m.combos and d not in (None, ""):
            m.combos[c]["descricao"] = str(int(d)) if isinstance(d, float) and d.is_integer() else str(d)
