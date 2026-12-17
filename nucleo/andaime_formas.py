"""Formas do Andaime que são tipos próprios da feature de nucleo/trelica3d.py (o "Retângulo" é o tipo "andaime"):
"envolve" (torre em volta de um objeto — nucleo/andaime_envolve.py), "plataforma" (plataforma de trabalho sobre um
contorno fechado do esboço — nucleo/andaime_plataforma.py) e "pegaviga" (grade de tubos presa por grampos numa viga
de aço que já está no modelo — nucleo/pega_viga.py). Junta o que a treliça/andaime precisa saber de cada uma
(nomes, papéis contínuos, parâmetros, o .$2k e os ganchos antes/depois de gerar) para o trelica3d tratar todas pelo
mesmo caminho."""
from __future__ import annotations

from nucleo import andaime_envolve as AV
from nucleo import andaime_plataforma as AP
from nucleo import pega_viga as PV

TIPO = AV.TIPO                         # a envolvente pode não ter linha do esboço (eixo digitado)
TIPOS = (AV.TIPO, AP.TIPO, PV.TIPO)
SEM_LINHA = (AV.TIPO, PV.TIPO)         # formas que vivem sem linha do esboço (o pega viga usa a barra da viga)
NOMES = {**AV.NOMES, **AP.NOMES, **PV.NOMES}
CONTINUOS = {**AV.CONTINUOS, **AP.CONTINUOS, **PV.CONTINUOS}
PADRAO = {**AV.PADRAO, **AP.PADRAO, **PV.PADRAO}
NUM = AV.NUM + AP.NUM + PV.NUM
TXT = AV.TXT + AP.TXT + PV.TXT
deslocamentos = AV.deslocamentos       # afastados da envolvente; a plataforma usa os do andaime (andaime_exc)


def deslocador(tipo: str):
    """Função dos afastamentos dos tubos da forma (assinatura de nucleo.andaime_exc.deslocamentos) ou None = a do
    andaime."""
    return {AV.TIPO: AV.deslocamentos, PV.TIPO: PV.deslocamentos}.get(tipo)


def segmentos(t: dict, ls: list, ks: list, m=None) -> list:
    """Segmentos (a, b, papel) da feature de uma das formas: ls = linhas do esboço, ks = índices das linhas dela; m =
    modelo (o pega viga relê a viga)."""
    if t["tipo"] == AP.TIPO:
        return AP.segmentos(t, ls, ks)
    if t["tipo"] == PV.TIPO:
        return PV.segmentos(t, m)
    return AV.segmentos(t, ls[ks[0]] if ks else None)


def antes_de_remover(m, t: dict) -> None:
    """Gancho de nucleo.trelica3d.remover_barras: o pega viga tira os grampos de viga (links) e emenda a viga."""
    if t.get("tipo") == PV.TIPO:
        PV.remover_grampos(m, t)


def depois_de_gerar(m, t: dict) -> list[int]:
    """Gancho do fim de nucleo.trelica3d.gerar (antes de pôr as cargas de volta): o pega viga põe os grampos de viga.
    Devolve as barras da feature."""
    return PV.grampos(m, t) if t.get("tipo") == PV.TIPO else t["barras"]
