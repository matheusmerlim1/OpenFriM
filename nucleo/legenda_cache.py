"""Escala de cores (PNG do matplotlib, pptx_analises.legenda_png) guardada pelo conteúdo (rodada 26 de tempo).

Cada análise do Apêndice da memória leva a escala de cores ao lado das 4 vistas: 140 PNG do matplotlib (~37 ms
cada, ~5 s) refeitos a cada memória. Agora a mesma escala (mesmos dados, altura, idioma e código) sai da memória
da sessão ou do cache em disco da memória (pasta ativada por `ativa(pasta)` — interface: gerar_relatorio) e é só
copiada: os mesmos bytes do PNG feito na hora."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

MAX_MEMO = 400
_memo: dict = {}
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
    if ch in _memo:
        return _memo[ch]
    p = _pasta[0] / f"{ch}.png" if _pasta[0] is not None else None
    if p is not None and p.exists():
        try:
            return _guardar_memo(ch, p.read_bytes())
        except OSError:
            return None
    return None


def _guardar_memo(ch: str, dados: bytes) -> bytes:
    if len(_memo) >= MAX_MEMO:
        _memo.clear()
    _memo[ch] = dados
    return dados


def gravar(ch: str | None, dados: bytes) -> None:
    if ch is None:
        return
    _guardar_memo(ch, dados)
    if _pasta[0] is not None:
        from .png_fundo import _escrever
        try:
            _escrever(dados, _pasta[0] / f"{ch}.png")
        except OSError:
            pass
