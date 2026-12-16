"""Furos posicionados por esboço (o Hole Wizard do SOLIDWORKS): o recurso guarda o esboço aberto na face da chapa e os
pontos desse esboço são os centros dos furos — cotas e relações do esboço (até a face do perfil, a borda da chapa…)
posicionam os furos. Guardado na chapa: ``"furos_esboco": [{"nome": "Furo1", "esboco", "d", "tipo", "prof"}]``.
Tipo "passante" tira o círculo da casca da análise; "cego" (com profundidade) só aparece no desenho."""
from __future__ import annotations

import numpy as np

TIPOS = {"passante": "Passante", "cego": "Cego"}


def lista(c: dict) -> list[dict]:
    return c.setdefault("furos_esboco", [])


def novo_nome(chapas: list[dict]) -> str:
    """Furo1, Furo2… únicos no modelo (todas as chapas)."""
    usados = [fe["nome"] for c in chapas for fe in c.get("furos_esboco") or []]
    n = 1 + max((int(x[4:]) for x in usados if x[4:].isdigit()), default=0)
    return f"Furo{n}"


def definir(c: dict, chapas: list[dict], esboco: str, d: float, tipo: str = "passante", prof: float = 0.0,
            nome: str | None = None) -> dict:
    """Grava (ou troca, mesmo nome) o furo por esboço na chapa c."""
    if d <= 0 or tipo not in TIPOS or (tipo == "cego" and prof <= 0):
        raise ValueError("furo: diâmetro > 0 e, no cego, profundidade > 0")
    fe = {"nome": nome or novo_nome(chapas), "esboco": esboco, "d": float(d), "tipo": tipo, "prof": float(prof)}
    ls = lista(c)
    for k, x in enumerate(ls):
        if x["nome"] == fe["nome"]:
            ls[k] = fe
            return fe
    ls.append(fe)
    return fe


def pontos(e: dict, fe: dict) -> list[np.ndarray]:
    """Centros dos furos: os pontos do esboço do recurso."""
    return [np.asarray(o["p"], float) for o in e.get("pontos", []) if o.get("esboco") == fe["esboco"]]


def texto(c: dict) -> str:
    """Coluna FurosEsboco do .$2k: "nome|esboço|d|tipo|prof;…" ou "-"."""
    return ";".join(f"{fe['nome']}|{fe['esboco']}|{fe['d']:g}|{fe['tipo']}|{fe['prof']:g}"
                    for fe in c.get("furos_esboco") or []) or "-"


def ler(txt) -> list[dict]:
    s = str(txt or "-")
    if s in ("-", "", "nan"):
        return []
    out = []
    for item in s.split(";"):
        nome, esb, d, tipo, prof = item.split("|")
        out.append({"nome": nome, "esboco": esb, "d": float(d), "tipo": tipo, "prof": float(prof)})
    return out
