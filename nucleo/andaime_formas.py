"""Formas do Andaime que são tipos próprios da feature de nucleo/trelica3d.py (o "Retângulo" é o tipo "andaime"):
"envolve" (torre em volta de um objeto — nucleo/andaime_envolve.py) e "plataforma" (plataforma de trabalho sobre um
contorno fechado do esboço — nucleo/andaime_plataforma.py). Junta o que a treliça/andaime precisa saber de cada uma
(nomes, papéis contínuos, parâmetros e o .$2k) para o trelica3d tratar todas pelo mesmo caminho."""
from __future__ import annotations

from nucleo import andaime_envolve as AV
from nucleo import andaime_plataforma as AP

TIPO = AV.TIPO                         # a única que pode não ter linha do esboço (eixo digitado)
TIPOS = (AV.TIPO, AP.TIPO)
NOMES = {**AV.NOMES, **AP.NOMES}
CONTINUOS = {**AV.CONTINUOS, **AP.CONTINUOS}
PADRAO = {**AV.PADRAO, **AP.PADRAO}
NUM = AV.NUM + AP.NUM
TXT = AV.TXT + AP.TXT
deslocamentos = AV.deslocamentos       # afastados da envolvente; a plataforma usa os do andaime (andaime_exc)


def segmentos(t: dict, ls: list, ks: list) -> list:
    """Segmentos (a, b, papel) da feature de uma das formas: ls = linhas do esboço, ks = índices das linhas dela."""
    if t["tipo"] == AP.TIPO:
        return AP.segmentos(t, ls, ks)
    return AV.segmentos(t, ls[ks[0]] if ks else None)
