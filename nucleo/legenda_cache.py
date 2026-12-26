"""Escala de cores (PNG do matplotlib, pptx_analises.legenda_png) guardada pelo conteúdo (rodada 26 de tempo).

Cada análise do Apêndice da memória leva a escala de cores ao lado das 4 vistas: 140 PNG do matplotlib (~37 ms
cada, ~5 s) refeitos a cada memória. Agora a mesma escala (mesmos dados, altura, idioma e código) sai da memória
da sessão ou do cache em disco da memória (pasta ativada por `ativa(pasta)` — interface: gerar_relatorio) e é só
copiada: os mesmos bytes do PNG feito na hora.

Memória da sessão: no máximo MAX_MEMO escalas, descartando as usadas há mais tempo (LRU). Antes (até 25/dez) ao
chegar a 400 apagava todas — a memória seguinte, com as mesmas escalas, refazia as 140 do zero."""
from __future__ import annotations

from collections import OrderedDict
import threading
from contextlib import contextmanager
from pathlib import Path

MAX_MEMO = 400
_memo: OrderedDict = OrderedDict()
_trava = threading.Lock()                   # figuras da memória feitas em threads
_pasta: list = [None]


@contextmanager
def ativa(pasta):
    """Dentro do bloco as escalas também vão ao disco em <pasta>/legendas (None = só na memória da sessão)."""
    antes, _pasta[0] = _pasta[0], (Path(pasta) / "legendas" if pasta else None)
    try:
        yield
    finally:
        _pasta[0] = antes


def chave(leg: dict, altura_px: int) -> str | None:
    from .cache_disco import FORMATO, chave_codigo
    from .hash_estavel import NaoHashavel, hash_conteudo
    from .idioma import atual
    try:
        return hash_conteudo(FORMATO, "legenda", atual(), chave_codigo("nucleo"), leg, int(altura_px))
    except NaoHashavel:
        return None


def ler(ch: str | None) -> bytes | None:
    if ch is None:
        return None
    with _trava:
        dados = _memo.get(ch)
        if dados is not None:
            _memo.move_to_end(ch)                   # usada agora: a última a sair
            return dados
    p = _pasta[0] / f"{ch}.png" if _pasta[0] is not None else None
    if p is not None and p.exists():
        try:
            return _guardar_memo(ch, p.read_bytes())
        except OSError:
            return None
    return None


def _guardar_memo(ch: str, dados: bytes) -> bytes:
    with _trava:
        _memo[ch] = dados
        _memo.move_to_end(ch)
        while len(_memo) > MAX_MEMO:
            _memo.popitem(last=False)               # a usada há mais tempo
    return dados


def arquivo(ch: str | None):
    """O PNG da escala no cache em disco (None = fora de ativa() ou sem chave)."""
    return _pasta[0] / f"{ch}.png" if ch is not None and _pasta[0] is not None else None


def gravar(ch: str | None, dados: bytes, disco: bool = True) -> None:
    """Na memória da sessão e no disco (disco=False: já gravada lá — pelo processo das escalas, r39)."""
    if ch is None:
        return
    _guardar_memo(ch, dados)
    if disco and _pasta[0] is not None:
        from .png_fundo import _escrever
        try:
            _escrever(dados, _pasta[0] / f"{ch}.png")
        except OSError:
            pass
