"""Lista dos modelos abertos/salvos por último (seta do botão Abrir, pedido de 16/dez) — sem Qt: o mais recente
primeiro, sem repetir (mesmo caminho com outra caixa/barra conta como o mesmo), no máximo 10."""
from __future__ import annotations

import os

MAXIMO = 10


def _chave(caminho: str) -> str:
    return os.path.normcase(os.path.normpath(str(caminho)))


def incluir(lista, caminho, maximo: int = MAXIMO) -> list[str]:
    """Nova lista com `caminho` no topo (tirando a repetição) e cortada em `maximo`."""
    novo = os.path.normpath(str(caminho))
    k = _chave(novo)
    return ([novo] + [p for p in (lista or []) if p and _chave(p) != k])[:maximo]


def de_texto(txt) -> list[str]:
    """QSettings guarda como texto (uma linha por arquivo); aceita também lista."""
    if not txt:
        return []
    itens = txt if isinstance(txt, (list, tuple)) else str(txt).splitlines()
    return [str(p) for p in itens if str(p).strip()][:MAXIMO]


def para_texto(lista) -> str:
    return "\n".join(lista)
