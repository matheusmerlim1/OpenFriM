"""Campo "Buscar perfil" (pedido de 16/dez): o usuário digita algumas letras (ex. "w250", "hp 310", "50x5") e a lista
mostra, de TODAS as normas e tipos, os perfis que contêm o texto — sem precisar escolher norma › tipo antes. Palavra
do nome do tipo filtra o tipo ("viga 20" → vigas de concreto com 20 no nome). Escolher
um item posiciona norma, tipo e tamanho no painel. Espaços, hífens, pontos e maiúsculas não contam na comparação."""
from __future__ import annotations

import re

from PySide6.QtCore import QStringListModel, Qt
from PySide6.QtWidgets import QCompleter, QLineEdit

MAX_ITENS = 200


def normalizar(txt: str) -> str:
    """'W 250 x 32,7' → 'W250X327' (só letras e números, maiúsculas)."""
    return re.sub(r"[^0-9A-Z]", "", str(txt).upper())


def procurar(grupos: dict, texto: str, limite: int = MAX_ITENS) -> list[tuple[str, str, str]]:
    """[(nome, norma, tipo)] dos perfis cujo nome contém o texto (normalizado). Os que COMEÇAM com o texto vêm
    primeiro; nome repetido em vários grupos aparece uma vez (o primeiro grupo que não é "No modelo" ganha)."""
    filtro, resto = _palavras_de_tipo(grupos, texto)
    q = normalizar(resto)
    if not q and not filtro:
        return []
    vistos: dict[str, tuple[str, str, str]] = {}
    for norma, tipos in grupos.items():
        for tipo, nomes in tipos.items():
            if filtro and not all(f in normalizar(f"{norma} {tipo}") for f in filtro):
                continue
            for n in nomes:
                modelo = "No modelo" in (norma, tipo)
                if q in normalizar(n) and (n not in vistos or not modelo and "No modelo" in vistos[n][1:]):
                    vistos[n] = (n, norma, tipo)
    achados = sorted(vistos.values(), key=lambda t: (not normalizar(t[0]).startswith(q), len(t[0]), t[0]))
    return achados[:limite]


def _palavras_de_tipo(grupos: dict, texto: str) -> tuple[list[str], str]:
    """Palavras que são parte do nome de um tipo/norma (ex. "viga 20": "viga" → só Viga retangular) viram filtro
    (23/dez, concreto); o resto é procurado no nome. Só palavras de 3+ letras sem dígito."""
    rotulos = " ".join(normalizar(f"{g} {t}") for g, ts in grupos.items() for t in ts)
    filtro, resto = [], []
    for p in str(texto).split():
        w = normalizar(p)
        (filtro if len(w) >= 3 and w.isalpha() and w in rotulos and len(str(texto).split()) > 1 else resto).append(
            w if w in rotulos else p)
    return filtro, " ".join(resto)


def rotulo(item: tuple[str, str, str]) -> str:
    return f"{item[0]}   ({item[1]} › {item[2]})"


class BuscaPerfil(QLineEdit):
    """Linha de busca com lista suspensa; `pm` tem grupos (norma → tipo → nomes) e definir_perfil(nome)."""

    def __init__(self, pm, parent=None):
        super().__init__(parent)
        self.pm = pm
        self.setPlaceholderText("Buscar perfil: digite parte do nome (ex. W250, HP310, L50)")
        self.setToolTip("Procura em todas as normas e tipos; escolha na lista (ou Enter no primeiro) para usar")
        self.setClearButtonEnabled(True)
        self._itens: list[tuple[str, str, str]] = []
        self._modelo = QStringListModel(self)
        self.comp = QCompleter(self._modelo, self)
        self.comp.setCompletionMode(QCompleter.UnfilteredPopupCompletion)   # o filtro é o nosso (normalizado)
        self.comp.setCaseSensitivity(Qt.CaseInsensitive)
        self.comp.setMaxVisibleItems(15)
        self.comp.setWidget(self)
        self.comp.activated[str].connect(self._escolheu)
        self.textEdited.connect(self._filtrar)
        self.returnPressed.connect(self._enter)

    def _filtrar(self, texto: str):
        self._itens = procurar(getattr(self.pm, "grupos", {}) or {}, texto)
        self._modelo.setStringList([rotulo(i) for i in self._itens])
        if self._itens:
            self.comp.complete()
        else:
            self.comp.popup().hide()

    def _escolheu(self, txt: str):
        item = next((i for i in self._itens if rotulo(i) == txt), None)
        if item is None:
            return
        self.pm.definir_perfil(item[0])
        self.comp.popup().hide()
        self.clear()

    def _enter(self):
        if not self._itens:
            self._filtrar(self.text())
        if self._itens:
            self._escolheu(rotulo(self._itens[0]))
