"""Gerador de relatórios para o SMath Studio."""

from .expressao import analisar
from .relatorio import Relatorio

__all__ = ["Relatorio", "analisar"]
