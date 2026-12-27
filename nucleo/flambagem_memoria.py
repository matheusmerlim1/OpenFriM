"""Flambagem do KL global guardada na MEMÓRIA por assinatura do modelo e da combinação (rodada 56 de tempo, 27/dez).

A flambagem global do KL (nucleo.normas.kl_global) de uma combinação depende só do modelo (sem as OUTRAS
combinações e sem as opções da norma) e da própria combinação (nome e casos expandidos em padrões × fatores). Antes,
cada relatório por várias normas (comparacao.modelo_intacto devolve proj.rodadas ao que era) e cada Comparar normas
refazia a flambagem de todas as combinações geradas — galpão de 1 913 barras, NBR + AISC (26 combinações): ~10,5 s
em CADA relatório, mesmo com o mesmo modelo; criar as combinações de serviço (Anexo C) ou gerar as de outra norma
mudava a assinatura do modelo inteiro (a chave das rodadas) e as que já existiam também eram refeitas.

Aqui: chave = hash(assinatura da análise sem as combinações, combinação, expansão dela) → a Rodada da flambagem do
solver interno (a mesma, sem cópia dos resultados: bit a bit). Vale para qualquer Projeto do processo (o sombra da
flambagem de fundo, nucleo.flambagem_fundo, também alimenta). Teto: MAX_ITENS rodadas e MB_TETO MB (as mais
antigas saem). A mesma chave serve à rodada da flambagem no cache em disco (cache_disco.chave_rodada)."""
from __future__ import annotations

import threading
from collections import OrderedDict
from contextlib import contextmanager

import numpy as np

from .hash_estavel import NaoHashavel, hash_conteudo

MAX_ITENS = 64
MB_TETO = 400.0
CHAVE_BASE = "_flamb_base"              # em Projeto.__dict__ dentro de congelada()

_itens: OrderedDict = OrderedDict()     # chave → (Rodada, MB)
_mb = [0.0]
_trava = threading.Lock()
_uso = {"lidas": 0}


def vale(analise: str, motor: str) -> bool:
    return (analise, motor) == ("flamb", "interno")


def base(proj) -> str | None:
    """Hash do que a análise lê do modelo, sem as combinações (nucleo.assinatura_analise.campos sem "combos");
    dentro de congelada() calculado só na 1ª vez que é pedido (a 1ª ordem não paga: andaime de 11 mil barras 0,4 s)."""
    fixo = proj.__dict__.get(CHAVE_BASE)
    if fixo is not None and fixo.get("feito"):
        return fixo["base"]
    from .assinatura_analise import campos
    try:
        c = campos(proj.sap)
        c.pop("combos", None)
        b = hash_conteudo("flamb-base", c)
    except NaoHashavel:
        b = None
    if fixo is not None:
        fixo.update(base=b, feito=True)
    return b


@contextmanager
def congelada(proj):
    """O modelo não muda aqui dentro (rodar_varias): a base é calculada uma vez só, se for pedida."""
    if CHAVE_BASE in proj.__dict__:
        yield
        return
    proj.__dict__[CHAVE_BASE] = {"feito": False}
    try:
        yield
    finally:
        proj.__dict__.pop(CHAVE_BASE, None)


def chave(proj, combo: str) -> str | None:
    """Chave da flambagem de combo; None = sem chave estável (não guarda)."""
    b = base(proj)
    if b is None:
        return None
    from .sap.modelo_sap import expandir
    try:
        exp = expandir(proj.sap, combo)
        tipo = (proj.sap.combos.get(combo) or {}).get("tipo")
        return hash_conteudo("flamb", b, combo, tipo, [(str(p), float(f)) for p, f in exp])
    except (ValueError, NaoHashavel, AttributeError, TypeError):
        return None


def _tam_mb(rod) -> float:
    n = 0
    for r in rod.passos:
        for v in vars(r).values():
            if isinstance(v, np.ndarray):
                n += v.nbytes
        n += sum(d.nbytes for _, d in (getattr(r, "modos", None) or []) if isinstance(d, np.ndarray))
    return n / 2 ** 20


def ler(proj, combo: str, analise: str, motor: str):
    """A Rodada guardada (cópia rasa com os mesmos resultados) ou None."""
    if not vale(analise, motor):
        return None
    ch = chave(proj, combo)
    if ch is None:
        return None
    with _trava:
        it = _itens.get(ch)
        if it is None:
            return None
        _itens.move_to_end(ch)
        _uso["lidas"] += 1
    from .cache_disco_base import _limpa
    return _limpa(it[0])


def gravar(proj, rod) -> None:
    """Guarda a rodada da flambagem do interno (outras: nada)."""
    if not vale(rod.analise, rod.motor) or not rod.passos:
        return
    ch = chave(proj, rod.combo)
    if ch is None:
        return
    from .cache_disco_base import _limpa
    mb = _tam_mb(rod)
    if mb > MB_TETO:
        return
    with _trava:
        velho = _itens.pop(ch, None)
        if velho is not None:
            _mb[0] -= velho[1]
        _itens[ch] = (_limpa(rod), mb)
        _mb[0] += mb
        while _itens and (len(_itens) > MAX_ITENS or _mb[0] > MB_TETO):
            _, (_, m) = _itens.popitem(last=False)
            _mb[0] -= m


def limpar() -> None:
    with _trava:
        _itens.clear()
        _mb[0] = 0.0
        _uso["lidas"] = 0


def estado() -> dict:
    """{"itens", "mb", "lidas"} (testes e medição)."""
    with _trava:
        return {"itens": len(_itens), "mb": _mb[0], "lidas": _uso["lidas"]}
