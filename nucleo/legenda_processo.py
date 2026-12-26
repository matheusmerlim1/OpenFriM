"""Escalas de cores do relatório desenhadas ANTES, num processo à parte (rodada 39 de tempo, 26/dez).

No relatório do andaime (160 análises) as 160 escalas de cores em PNG (pptx_analises.legenda_png, matplotlib,
~10 ms cada, ~1,6 s) eram desenhadas na linha de fundo dos documentos, já com a janela esperando o Word — e o
matplotlib prende o GIL (numa thread junto às figuras, a linha da tela perdia mais do que a thread ganhava). Agora,
durante as figuras do relatório (linha da tela, ~15 s presos no VTK e na placa de vídeo), cada escala conhecida
(imagens_pptx: a escala vem com as 4 vistas da análise) vai a UM processo trabalhador (spawn) que a desenha com a
MESMA função (pptx_analises.bytes_legenda, no mesmo idioma); o Word/SMath pega os bytes prontos (tomar) em vez de
desenhar. Os bytes são os mesmos (testes/test_tempo_legenda_processo.py).

Fora do bloco `antecipadas()` nada muda. Escala ainda não pega pelo trabalhador → cancelada e desenhada aqui; a que
está no trabalhador espera até ESPERA_S, senão desenhada aqui (o mesmo PNG); trabalhador que falha → desenhada
aqui. Poucas análises (< MIN_ANALISES), pouca RAM, sem processos (navegador, OPENFRIM_SEM_PARALELO): como antes."""
from __future__ import annotations

import os
import sys
import threading
from contextlib import contextmanager

MIN_ANALISES = 16               # abaixo disso o processo (abrir ~1 s, carregar o matplotlib) não paga
MB_PROCESSO = 150.0             # Python + numpy + matplotlib carregados (folgado)
ESPERA_S = 0.5                  # espera máxima por uma escala que já está no trabalhador
ALTURA_PX = 520                 # a de legenda_da_analise (Word e SMath)

_trava = threading.Lock()
_estado: dict = {}              # {"ex": ProcessPoolExecutor, "fut": {chave: Future}}


def _aquecer() -> int:
    """No trabalhador: carrega o matplotlib e o desenho da escala enquanto as primeiras figuras são feitas."""
    from . import pptx_analises
    from matplotlib.backends import backend_agg
    del pptx_analises, backend_agg
    return os.getpid()


def _desenhar(leg: dict, altura_px: int, idioma: str) -> bytes:
    """No trabalhador: o PNG da escala no idioma do programa (a mesma função do processo principal)."""
    from . import idioma as I
    from .pptx_analises import bytes_legenda
    if I.atual() != idioma:
        I.definir(idioma)
    return bytes_legenda(leg, altura_px)


def vale(n_analises: int) -> bool:
    """Abrir o processo das escalas para um relatório com n_analises análises?"""
    if n_analises < MIN_ANALISES or sys.platform == "emscripten" or os.environ.get("OPENFRIM_SEM_PARALELO"):
        return False
    from . import paralelo as PA
    return PA.orcamento_mb() >= MB_PROCESSO


@contextmanager
def antecipadas(n_analises: int):
    """Bloco do relatório em que antecipar() manda as escalas ao trabalhador; no fim o processo é fechado."""
    ex = None
    if vale(n_analises) and not _estado:
        ex = _abrir()
    if ex is None:
        yield False
        return
    with _trava:
        _estado.update(ex=ex, fut={})
    try:
        yield True
    finally:
        with _trava:
            _estado.clear()
        ex.shutdown(wait=True, cancel_futures=True)


def _abrir():
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    try:
        ex = ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn"))
        ex.submit(_aquecer)
    except Exception:  # noqa: BLE001 — sem processo: as escalas são desenhadas aqui, como antes
        return None
    return ex


def ativo() -> bool:
    return bool(_estado)


def antecipar(leg: dict | None, altura_px: int = ALTURA_PX) -> None:
    """Manda a escala ao trabalhador (fora do bloco, já guardada no cache ou já mandada: nada)."""
    if not leg or not _estado:
        return
    from . import legenda_cache as LC
    from .idioma import atual
    ch = LC.chave(leg, altura_px)
    if ch is None or ch in _estado.get("fut", {}) or LC.ler(ch) is not None:
        return
    with _trava:
        ex = _estado.get("ex")
        if ex is None:
            return
        try:
            _estado["fut"][ch] = ex.submit(_desenhar, leg, int(altura_px), atual())
        except Exception:  # noqa: BLE001 — processo quebrado: desenhada aqui
            pass


def tomar(ch: str | None) -> bytes | None:
    """Os bytes da escala desenhada no trabalhador; None = desenhar aqui (não mandada, não pega, demorou, falhou)."""
    if ch is None or not _estado:
        return None
    with _trava:
        fut = _estado.get("fut", {}).pop(ch, None)
    if fut is None or (not fut.done() and fut.cancel()):
        return None
    try:
        dados = fut.result(timeout=ESPERA_S)
    except Exception:  # noqa: BLE001 — demorou, falhou ou o processo caiu: desenhada aqui
        return None
    return dados if isinstance(dados, bytes) else None
