"""Pré-aquecimento depois que a janela aparece (rodada 8 de tempo, 18/dez).

O que a 1ª tela não usa, mas o 1º clique usa, é preparado quando a janela já está pintada e parada: assim a
janela aparece antes e o 1º uso não paga a 1ª vez.
- catálogo de perfis (~25 MB, ~1 s): era lido numa thread já no __init__ da janela; a thread disputava o GIL
  com a 1ª pintura (cada evento com código Python esperava a vez) e a janela levava ~0,75 s a mais para aparecer.
"""
from __future__ import annotations

ATRASO_MS = 300          # depois do 1º showEvent: a 1ª pintura da janela já passou


def agendar(j) -> None:
    """Chamado no 1º showEvent da janela na tela (não na fora da tela dos testes e do --print)."""
    from PySide6.QtCore import QTimer
    QTimer.singleShot(ATRASO_MS, j, lambda: comecar(j))   # janela fechada antes: nada


def comecar(j) -> list:
    """Dispara o pré-aquecimento; devolve as threads iniciadas."""
    from nucleo.edicao.secoes import precarregar
    return [precarregar()]                       # catálogo de perfis em 2º plano (quem pedir antes espera a mesma leitura)
