"""Figuras das análises do SMath reduzidas e comprimidas ANTES, enquanto o Word é escrito (rodada 39 de tempo).

No relatório do andaime o SMath embute 640 fotos das análises (4 ângulos × 160): cada uma reduzida (LANCZOS) e
comprimida em PNG otimizado (~15 ms; relatorio._figura_b64, em 8 threads desde a r34) — ~1,5 s de espera depois
do Word. O Pillow solta o GIL: a mesma conta pode correr em threads durante o Word (Python puro, ~2 s).
`antecipar(analises)` (relatorio_fundo, no começo dos documentos, dentro de png_fundo.manter) pega os bytes de
cada foto guardados pelo png_fundo (os mesmos que o SMath vai tomar) e manda a conta com a largura que o SMath vai
pedir (Relatorio.imagens com 2 colunas e a escala de cores ao lado, como gerar_smath e memoria_andaime_sm).
Relatorio._figura usa a conta (feita ou em andamento: o Future vai para a região, como as das threads dele) só se
o arquivo, a largura e os bytes forem os mesmos (`tomar`); a que nem começou é cancelada e vai para as threads do
SMath (como antes). O texto é o mesmo, byte a byte (testes/test_tempo_smath_figuras_antes.py). `soltar()` no fim."""
from __future__ import annotations

import os
import threading

LARGURA_LEGENDA = 130          # a escala de cores à direita (gerar_smath: lateral=(leg, 130))
COLUNAS = 2

_trava = threading.Lock()
_estado: dict = {}             # {"pool": ThreadPoolExecutor, "fut": {(caminho, largura): (bytes, w, h, Future)}}


def _chave(arq, larg: int) -> tuple:
    return os.path.normcase(os.path.abspath(str(arq))), int(larg)


def largura_vista(com_legenda: bool) -> int:
    """A largura de cada foto em Relatorio.imagens(…, colunas=2, lateral=(leg, 130) ou None)."""
    from .relatorio import LARGURA_PAGINA
    lat = LARGURA_LEGENDA + 9 if com_legenda else 0
    return (LARGURA_PAGINA - lat - 9 * (COLUNAS - 1)) // COLUNAS


def medidas(dados: bytes, larg: int) -> tuple[int, int]:
    """(w, h) da foto na folha — as contas de Relatorio._figura."""
    import io
    from PIL import Image
    with Image.open(io.BytesIO(dados)) as im:
        largura, altura = im.size
    w = min(larg, largura)
    return w, max(1, round(altura * w / largura))


def antecipar(analises: list[dict] | None) -> int:
    """Manda às threads as fotos das análises (até 4 por análise) cujos bytes o png_fundo guarda; devolve quantas."""
    from nucleo import paralelo as PA
    from nucleo.estado_arquivo import existe
    from nucleo.png_fundo import tomar
    from .relatorio import MAX_THREADS_FIGURA, MB_FIGURA, _figura_b64
    if not analises or _estado:
        return 0
    n = min(MAX_THREADS_FIGURA // 2, PA.trabalhadores(MAX_THREADS_FIGURA // 2, MB_FIGURA))   # o SMath abre as
    if n <= 1:                                         # dele (8) com estas ainda no fim; no Word, ~2 s, 4 threads
        return 0                                       # fazem ~600 das 640 fotos do andaime
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(n, thread_name_prefix="smath_antes")
    fut: dict = {}
    for a in analises:
        larg = largura_vista(bool(a.get("legenda")))
        for _, arq in [v for v in a.get("vistas", []) if v[1] and existe(v[1])][:4]:
            ch = _chave(arq, larg)
            dados = None if ch in fut else tomar(arq)  # dentro de manter(): não solta os bytes
            if dados:
                w, h = medidas(dados, larg)
                fut[ch] = (dados, w, h, pool.submit(_figura_b64, dados, w, h))
    with _trava:
        _estado.update(pool=pool, fut=fut)
    return len(fut)


def tomar(arq, larg: int, dados: bytes):
    """(w, h, texto ou Future dele) da conta mandada para este arquivo e esta largura com os MESMOS bytes; None =
    fazer agora (não mandada, outros bytes, ou ainda na fila — cancelada)."""
    if not _estado:
        return None
    with _trava:
        e = _estado.get("fut", {}).pop(_chave(arq, larg), None)
    if e is None:
        return None
    lidos, w, h, f = e
    if not (lidos is dados or lidos == dados) or f.cancel():
        f.cancel()
        return None
    return w, h, (f.result() if f.done() and f.exception() is None else f)


def soltar() -> None:
    """Fim dos documentos: cancela o que ninguém pediu e fecha as threads."""
    with _trava:
        pool = _estado.get("pool")
        _estado.clear()
    if pool is not None:
        pool.shutdown(wait=True, cancel_futures=True)
