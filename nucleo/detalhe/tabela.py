"""Tabela da lista de corte na folha: dividida em colunas (blocos) da direita para a esquerda, cada bloco do alto
da moldura até em cima do que não pode ser coberto (carimbo, imagem do carimbo) — a tabela NUNCA invade o carimbo.
O que não cabe na folha 1 (sem tirar da isométrica mais do que LARG_MAX_TABELA da largura) segue em folhas de
continuação, com a tabela na folha inteira (menos o carimbo).

Larguras das colunas pelo texto mais comprido de cada uma (estimativa de LARG_CHAR × altura por caractere, que a
fonte da interface/PDF não passa — o teste confere com a fonte real)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from nucleo.detalhe.formatos import Ret

H_TXT = 2.0               # mm: altura do texto das células
H_LIN = 4.0               # mm: altura da linha
H_CAB = 6.0               # mm: altura do cabeçalho
H_TIT = 6.0               # mm: linha do título ("LISTA DE DETALHAMENTO") em cima do 1º bloco da folha
PAD = 1.2                 # mm: folga de cada lado do texto na célula
LARG_CHAR = 0.62          # largura média de um caractere / altura do texto (com folga para maiúsculas e algarismos)
FOLGA = 4.0               # mm entre a tabela e a moldura / o carimbo / outro bloco
LARG_MAX_TABELA = 0.62    # da largura da moldura que a tabela pode ocupar na folha 1 (o resto é da isométrica)


def largura_texto(s: str, h: float = H_TXT) -> float:
    return len(str(s)) * LARG_CHAR * h


def larguras(cab, linhas) -> list[float]:
    ws = []
    for k, c in enumerate(cab):
        m = max([largura_texto(c)] + [largura_texto(lin[k]) for lin in linhas])
        ws.append(m + 2 * PAD)
    return ws


@dataclass
class Bloco:
    ret: Ret                       # retângulo do bloco (cabeçalho + linhas)
    ini: int                       # índice da 1ª linha
    fim: int                       # 1 + índice da última


def dividir(moldura: Ret, proibidos: list[Ret], n_linhas: int, larg_bloco: float, x_min: float,
            reserva: float = 0.0) -> tuple[list, int]:
    """Blocos da direita para a esquerda sem cruzar os proibidos e sem passar de x_min; reserva = altura livre em
    cima do 1º bloco (o título da lista). → (blocos, linhas que couberam)."""
    blocos, k = [], 0
    x2 = moldura.x2 - FOLGA
    while k < n_linhas:
        topo = moldura.y2 - FOLGA - (reserva if not blocos else 0.0)
        x0 = x2 - larg_bloco
        if x0 < x_min - 1e-6:
            break
        base = moldura.y + FOLGA
        for p in proibidos:
            if p.x < x2 + FOLGA and p.x2 > x0 - FOLGA and p.y < topo:
                base = max(base, p.y2 + FOLGA)
        cabem = int(math.floor((topo - base - H_CAB) / H_LIN + 1e-9))
        if cabem > 0:
            n = min(cabem, n_linhas - k)
            blocos.append(Bloco(Ret(x0, topo - H_CAB - n * H_LIN, larg_bloco, H_CAB + n * H_LIN), k, k + n))
            k += n
        x2 = x0 - FOLGA
    return blocos, k


def distribuir(moldura: Ret, proibidos: list[Ret], n_linhas: int, larg_bloco: float,
               larg_max: float = LARG_MAX_TABELA, reserva: float = 0.0) -> list[list[Bloco]]:
    """Blocos de cada folha: [folha 1 (até larg_max da largura; reserva em cima do 1º bloco = título), continuação
    1, …]."""
    folhas = []
    x_min = moldura.x2 - larg_max * moldura.w
    feitas = 0
    while True:
        bl, k = dividir(moldura, proibidos, n_linhas - feitas, larg_bloco, x_min, reserva if not folhas else 0.0)
        for b in bl:
            b.ini += feitas
            b.fim += feitas
        folhas.append(bl)
        feitas += k
        if feitas >= n_linhas or (k == 0 and len(folhas) > 1):
            break
        x_min = moldura.x + FOLGA                     # continuação: a folha inteira
    return folhas
