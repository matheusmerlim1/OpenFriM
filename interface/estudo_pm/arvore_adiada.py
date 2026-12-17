"""Pastas da árvore do estudo com filhos criados só ao abrir (modelo grande: 100 000 cargas nodais, 17/dez)."""
from __future__ import annotations
from PySide6.QtCore import Qt


class ArvoreAdiadaMixin:
    """Filhos adiados das pastas de cargas. (parte de ArvoreEstudo)."""

    LIMITE_ITENS = 300                 # filhos de uma pasta de cargas: acima disto só são criados ao abrir a pasta

    def _adiar(self, pasta, n: int, criar) -> None:
        """Filhos da pasta: na hora (até LIMITE_ITENS) ou só quando ela for aberta — 100 000 cargas nodais criavam
        100 000 itens ao abrir o modelo (~4 s, 17/dez). Até lá a pasta tem um item "carregando"."""
        if n <= self.LIMITE_ITENS:
            criar(pasta)
            return
        self._item(pasta, f"… {n} item(ns) — abra a pasta para listar", ("adiado",) + tuple(pasta.data(0, Qt.UserRole)))
        self._adiados[pasta.data(0, Qt.UserRole)] = (pasta, criar)

    def _abriu(self, it) -> None:
        """Pasta aberta: cria agora os filhos adiados."""
        ch = it.data(0, Qt.UserRole)
        par = self._adiados.pop(ch, None) if ch is not None else None
        if par is None:
            return
        pasta, criar = par
        antes = self._carregando
        self._carregando = True
        self.setUpdatesEnabled(False)
        try:
            pasta.takeChildren()
            criar(pasta)
        finally:
            self.setUpdatesEnabled(True)
            self._carregando = antes

    def carregar_adiados(self) -> None:
        """Cria todos os filhos adiados (busca por chave de um item que ainda não existe)."""
        for ch in list(self._adiados):
            if ch in self._adiados:
                self._abriu(self._adiados[ch][0])

