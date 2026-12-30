"""Figuras matplotlib da memória guardadas (rodada 63 de tempo, 29/dez): o mesmo desenho não é refeito.

A planta das bases e os croquis dos chumbadores (secao_chumbador_fig) levavam ~1 s em cada memória do galpão (1 330
traços do matplotlib), também quando nada mudou. Agora a chave é o CONTEÚDO que o desenho recebe (o layout da
planta, as primitivas do croqui) mais o código que desenha (os .py do núcleo — chave_codigo — e os do desenho, que
ficam fora dela por estarem em memoria_calculo/), o idioma (e as traduções) e a versão do matplotlib. Os bytes do
PNG ficam na sessão (até MAX_SESSAO figuras) e, com o cache da memória ativo (nucleo.cache_disco, botão Relatório),
também em disco (tipo "graficos"): a memória seguinte, noutra sessão, copia os bytes em vez de desenhar. Os mesmos
bytes."""
from __future__ import annotations

import contextlib
import contextvars
from collections import OrderedDict
from pathlib import Path

TIPO = "graficos"
MAX_SESSAO = 64
_sessao: OrderedDict = OrderedDict()        # chave → bytes do PNG
_fontes: dict = {}                          # caminho do .py → bytes (lidos 1× por execução)
_proj = contextvars.ContextVar("figura_guardada_proj", default=None)   # o da memória em geração (gerar)


@contextlib.contextmanager
def projeto(proj):
    """Dentro: guardada() sem proj usa o cache em disco deste projeto (memoria_calculo.gerar)."""
    tok = _proj.set(proj)
    try:
        yield
    finally:
        _proj.reset(tok)


def _fonte(arquivo: str) -> bytes:
    if arquivo not in _fontes:
        try:
            _fontes[arquivo] = Path(arquivo).read_bytes()
        except OSError:
            _fontes[arquivo] = b""
    return _fontes[arquivo]


def chave(nome: str, conteudo, modulos: tuple = ()) -> str | None:
    """Chave da figura (None = algo no conteúdo sem hash estável: desenha sempre)."""
    import matplotlib
    from nucleo import cache_disco as CD
    from nucleo.idioma import PASTA, atual
    idi = atual()                                         # fora do português: as traduções (.json) também
    trad = [] if idi == "pt" else [_fonte(str(a)) for a in sorted(PASTA.glob(f"{idi}_*.json"))]
    try:
        return CD.hash_conteudo(CD.FORMATO, TIPO, nome, CD.chave_codigo("nucleo"),
                                [_fonte(getattr(m, "__file__", "") or "") for m in modulos],
                                idi, trad, matplotlib.__version__, conteudo)
    except CD.NaoHashavel:
        return None


def guardada(proj, ch: str | None, arq, desenhar, sessao: bool = True) -> Path:
    """Escreve em arq o PNG da chave ch: da sessão, do disco ou de desenhar(arq) (que grava o arquivo). proj None =
    o de projeto(); sessao=False: só o disco (quem chama tem a sua própria sessão, secao_memoria)."""
    from nucleo import cache_disco as CD
    proj = proj if proj is not None else _proj.get()
    arq = Path(arq)
    dados = _sessao.get(ch) if ch is not None and sessao else None
    if dados is None and ch is not None:
        dados = CD.ler(proj, TIPO, ch)
        if not isinstance(dados, bytes):
            dados = None
    if dados is not None:
        arq.write_bytes(dados)
    else:
        desenhar(arq)
        if ch is None:
            return arq
        dados = arq.read_bytes()
        CD.gravar(proj, TIPO, ch, dados)
    if not sessao:
        return arq
    _sessao[ch] = dados
    _sessao.move_to_end(ch)
    while len(_sessao) > MAX_SESSAO:
        _sessao.popitem(last=False)
    return arq
