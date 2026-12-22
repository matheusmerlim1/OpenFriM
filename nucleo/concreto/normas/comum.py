"""Formato comum dos avisos de detalhamento das normas de concreto."""
from __future__ import annotations


def aviso(nivel: str, item: str, texto: str) -> dict:
    return {"nivel": nivel, "item": item, "texto": texto}
