"""Outro modelo na janela (Abrir, Novo): solta o que ainda apontava para o modelo anterior — rodada 66 de tempo
(29/dez). Medido no galpão de 2 122 barras com 1ª e 2ª ordem de 72 combinações, verificação, relatório e detalhamento:
ao abrir outro modelo o anterior (rodadas, esforços, verificação — ~2 GB) ficava vivo, preso no painel de resultados
(a chave e a última chamada das tabelas guardavam o Projeto), e a memória só voltava ao fechar o programa.
Os caches do núcleo com teto que guardam a estrutura FATORADA da 1ª ordem (nucleo.solver_lote, cascas e moldes da
2ª ordem) e as rodadas da flambagem do KL global (nucleo.flambagem_memoria) também eram do modelo anterior: no galpão
~180 + ~80 MB de memória comprometida que nenhum outro modelo usa (reabrir o mesmo arquivo lê a flambagem do cache em
disco). Os números das análises não mudam: só se refaz o que estava guardado.
Com o novo modelo na tela (laço de eventos livre), o coletor roda uma vez e o heap do C devolve ao sistema as páginas
livres (devolver): galpão, depois de abrir outro modelo, ~50–160 MB a menos de memória comprometida."""
from __future__ import annotations

import ctypes
import gc
import sys


def soltar(j) -> None:
    """Esquece as referências ao Projeto aberto antes de trocar de modelo (nada a desenhar aqui)."""
    painel = getattr(j, "res_painel", None)
    if painel is not None:
        painel.limpar()                                 # _ult/_chave: (proj, proj.sap, rod, aisc)
    if getattr(j, "proj", None) is None:                # 1º modelo da janela: nada guardado de outro
        return
    from nucleo import flambagem_memoria, solver_lote
    solver_lote.limpar()
    flambagem_memoria.limpar()
    from interface.temporizador import depois
    depois(0, j, devolver)                              # depois de _carregar: o Projeto anterior já sem dono


def devolver() -> bool:
    """Coletor + páginas livres do heap do C de volta ao sistema (_heapmin do UCRT; malloc_trim da glibc). False se
    a plataforma não tem como (web, macOS): só o coletor."""
    gc.collect()
    try:
        if sys.platform == "win32":
            ctypes.cdll.ucrtbase._heapmin()
            return True
        if sys.platform.startswith("linux"):
            ctypes.CDLL("libc.so.6").malloc_trim(0)
            return True
    except (OSError, AttributeError):
        pass
    return False
