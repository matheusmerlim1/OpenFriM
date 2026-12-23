"""Número com vírgula decimal nos textos (diagnóstico, içamento, referência da norma): uma função só — eram nove cópias
iguais (_b/_n/_br) em nove módulos (organização, rodada 15)."""
from __future__ import annotations


def num(v, casas: int = 2) -> str:
    """'1,25' para 1.25 (casas fixas; aceita número, numpy e texto numérico como float())."""
    return f"{float(v):.{casas}f}".replace(".", ",")
