"""Escalas de cores do relatório desenhadas ANTES, num processo à parte (rodada 39 de tempo, 26/dez).

No relatório do andaime (160 análises) as 160 escalas de cores em PNG (pptx_analises.legenda_png, matplotlib,
~10 ms cada, ~1,6 s) eram desenhadas na linha de fundo dos documentos, já com a janela esperando o Word — e o
matplotlib prende o GIL (numa thread junto às figuras, a linha da tela perdia mais do que a thread ganhava). Agora,
durante as figuras do relatório (linha da tela, ~15 s presos no VTK e na placa de vídeo), cada escala conhecida
(imagens_pptx: a escala vem com as 4 vistas da análise) vai a UM processo trabalhador (spawn) que a desenha com a
MESMA função (pptx_analises.bytes_legenda, no mesmo idioma) e GRAVADA onde legenda_da_analise a põe e no cache em
disco das escalas (cada gravação ~1 ms, 320 no andaime). Pronta, vai para a memória do cache das escalas e os bytes
do destino para o png_fundo: legenda_png a acha como uma escala do cache já gravada (não desenha nem regrava); se
ainda não voltou, pega com tomar(). Os bytes são os mesmos (testes/test_tempo_legenda_processo.py).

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


def _desenhar(leg: dict, altura_px: int, idioma: str, destinos: list) -> tuple[bytes, list]:
    """No trabalhador: o PNG da escala no idioma do programa (a mesma função do processo principal), gravado nos
    destinos (o arquivo ao lado das fotos e o do cache em disco; png_fundo._escrever: troca atômica) → (bytes,
    destinos gravados)."""
    from pathlib import Path
    from . import idioma as I
    from .png_fundo import _escrever
    from .pptx_analises import bytes_legenda
    if I.atual() != idioma:
        I.definir(idioma)
    dados = bytes_legenda(leg, altura_px)
    ok = []
    for d in destinos:
        try:
            _escrever(dados, Path(d))
            ok.append(d)
        except OSError:
            pass
    return dados, ok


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
            th = _estado.get("th")
            _estado.clear()
        ex.shutdown(wait=True, cancel_futures=True)
        if th is not None:
            th.shutdown(wait=True)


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


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p)))


def antecipar_analise(a: dict) -> None:
    """antecipar() da escala de uma análise de imagens_pptx, gravada onde legenda_da_analise a põe."""
    if _estado and a.get("legenda"):
        from .pptx_analises import arquivo_legenda
        antecipar(a["legenda"], destino=arquivo_legenda(a))


def antecipar(leg: dict | None, altura_px: int = ALTURA_PX, destino=None) -> None:
    """Manda a escala ao trabalhador (fora do bloco, já guardada no cache ou já mandada: nada). Pronta, ela vai para
    a memória do cache das escalas e o destino (gravado pelo trabalhador) para o png_fundo — legenda_png a acha
    como uma escala do cache, já gravada (não regrava)."""
    if not leg or not _estado:
        return
    from . import legenda_cache as LC
    from .idioma import atual
    ch = LC.chave(leg, altura_px)
    if ch is None:
        return
    pend = _estado.get("fut", {}).get(ch)
    if pend is not None or LC.ler(ch) is not None:
        if destino is not None:                       # a mesma escala de outra análise: o arquivo dela também
            _copiar(ch, destino, pend)
        return
    destinos = [str(d) for d in (destino, LC.arquivo(ch)) if d is not None]
    with _trava:
        ex = _estado.get("ex")
        if ex is None:
            return
        try:
            f = ex.submit(_desenhar, leg, int(altura_px), atual(), destinos)
        except Exception:  # noqa: BLE001 — processo quebrado: desenhada aqui
            return
        _estado["fut"][ch] = f
    f.add_done_callback(lambda f, ch=ch, destino=destino: _pronta(ch, destino, f))


def _copiar(ch: str, destino, pend) -> None:
    """Grava a escala `ch` também em `destino` numa thread (tempo-58: a mesma escala de outra análise era gravada
    pelo Word, ~2 ms cada — 224 no andaime): espera a do trabalhador (pend) ou a pega do cache; os bytes vão ao
    png_fundo (legenda_png a acha gravada). esperar_copia(destino) espera por ela."""
    k = _norm(destino)
    with _trava:
        if "ex" not in _estado or k in _estado.setdefault("copias", {}):
            return
        th = _estado.get("th")
        if th is None:
            from concurrent.futures import ThreadPoolExecutor
            th = _estado["th"] = ThreadPoolExecutor(1, thread_name_prefix="escala_copia")
        _estado["copias"][k] = th.submit(_gravar_copia, ch, str(destino), pend)


def _gravar_copia(ch: str, destino: str, pend) -> None:
    from pathlib import Path
    from . import legenda_cache as LC
    from .png_fundo import _escrever, guardar_bytes
    dados = None
    if pend is not None:
        try:
            dados = pend.result(timeout=ESPERA_S)[0]
        except Exception:  # noqa: BLE001 — cancelada, demorou ou falhou: o Word grava, como antes
            return
    dados = dados if isinstance(dados, bytes) else LC.ler(ch)
    if dados is not None:
        _escrever(dados, Path(destino))
        guardar_bytes(destino, dados)


def esperar_copia(destino) -> None:
    """Espera a cópia da escala para `destino` (se mandada); erro: nada (quem chama grava)."""
    if not _estado:
        return
    with _trava:
        f = _estado.get("copias", {}).pop(_norm(destino), None)
    if f is not None:
        try:
            f.result(timeout=2 * ESPERA_S)
        except Exception:  # noqa: BLE001
            pass


def _pronta(ch: str, destino, f) -> None:
    """Escala pronta no trabalhador (linha do executor): memória do cache e bytes do destino no png_fundo."""
    try:
        if f.cancelled() or f.exception() is not None:
            return
        dados, ok = f.result()
        from . import legenda_cache as LC
        from .png_fundo import guardar_bytes
        LC.pronta(ch, dados)                          # memória (e o pacote, tempo-59)
        if destino is not None and _norm(destino) in {_norm(d) for d in ok}:
            guardar_bytes(destino, dados)
    except Exception:  # noqa: BLE001 — só um atalho: sem ele, legenda_png desenha/grava como antes
        pass


def gravado(arq, gravados) -> bool:
    """O trabalhador gravou `arq` (um dos destinos devolvidos por tomar)?"""
    return arq is not None and _norm(arq) in {_norm(d) for d in gravados}


def tomar(ch: str | None) -> tuple[bytes | None, list]:
    """(bytes, destinos gravados) da escala desenhada no trabalhador; (None, []) = desenhar aqui (não mandada, não
    pega, demorou, falhou)."""
    if ch is None or not _estado:
        return None, []
    with _trava:
        fut = _estado.get("fut", {}).pop(ch, None)
    if fut is None or (not fut.done() and fut.cancel()):
        return None, []
    try:
        dados, ok = fut.result(timeout=ESPERA_S)
    except Exception:  # noqa: BLE001 — demorou, falhou ou o processo caiu: desenhada aqui
        return None, []
    return (dados, ok) if isinstance(dados, bytes) else (None, [])
