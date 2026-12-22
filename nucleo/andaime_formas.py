"""Formas do Andaime que são tipos próprios da feature de nucleo/trelica3d.py (o "Retângulo" é o tipo "andaime"):
"envolve" (torre em volta de um objeto — nucleo/andaime_envolve.py), "plataforma" (plataforma de trabalho sobre um
contorno fechado do esboço — nucleo/andaime_plataforma.py) e "pegaviga" (grade de tubos presa por grampos numa viga
de aço que já está no modelo — nucleo/pega_viga.py). Junta o que a treliça/andaime precisa saber de cada uma
(nomes, papéis contínuos, parâmetros, o .$2k e os ganchos antes/depois de gerar) para o trelica3d tratar todas pelo
mesmo caminho. O Guarda-corpo (nucleo/guarda_corpo.py, 22/dez) não é forma do andaime (perfil por papel, não tubo
Ø × parede), mas passa pelos mesmos ganchos (segmentos, nomes, parâmetros, .$2k, antes/depois de gerar)."""
from __future__ import annotations

from nucleo import andaime as A
from nucleo import andaime_envolve as AV
from nucleo import andaime_plataforma as AP
from nucleo import guarda_corpo as GC
from nucleo import ligar_features as LF
from nucleo import mao_francesa as MF
from nucleo import pega_viga as PV

TIPO = AV.TIPO                         # a envolvente pode não ter linha do esboço (eixo digitado)
TIPOS = (AV.TIPO, AP.TIPO, PV.TIPO)
COM_SEGMENTOS = TIPOS + (MF.TIPO, GC.TIPO)   # segmentos saem daqui (mão francesa e guarda-corpo: não são formas)
SEM_LINHA = (AV.TIPO, PV.TIPO, MF.TIPO)  # vivem sem linha do esboço (o pega viga usa a barra da viga)
NOMES = {**AV.NOMES, **AP.NOMES, **PV.NOMES, **GC.NOMES}
CONTINUOS = {**AV.CONTINUOS, **AP.CONTINUOS, **PV.CONTINUOS, **GC.CONTINUOS}
PADRAO = {**AV.PADRAO, **AP.PADRAO, **PV.PADRAO, **A.PADRAO_X, **LF.PADRAO, **GC.PADRAO}
# A.PADRAO_X: os parâmetros a mais do Retângulo (nucleo.andaime)
NUM = AV.NUM + AP.NUM + PV.NUM + A.NUM_X + GC.NUM
TXT = AV.TXT + AP.TXT + PV.TXT + LF.TXT + A.TXT_X + GC.TXT
PAPEIS_EXTRA = GC.PAPEIS                # papéis a mais na ordem de geração (trelica3d.gerar)
deslocamentos = AV.deslocamentos       # afastados da envolvente; a plataforma usa os do andaime (andaime_exc)


def deslocador(t: dict):
    """Função dos afastamentos dos tubos da feature (assinatura de nucleo.andaime_exc.deslocamentos) ou None = a do
    andaime."""
    if t.get("tipo") == MF.TIPO:
        return MF.deslocador(t)
    return {AV.TIPO: AV.deslocamentos, PV.TIPO: PV.deslocamentos}.get(t.get("tipo"))


def segmentos(t: dict, ls: list, ks: list, m=None) -> list:
    """Segmentos (a, b, papel) de uma das formas ou da mão francesa: ls = linhas do esboço, ks = índices das linhas
    dela; m = modelo (o pega viga relê a viga)."""
    if t["tipo"] == AP.TIPO:
        return AP.segmentos(t, ls, ks)
    if t["tipo"] == PV.TIPO:
        return PV.segmentos(t, m)
    if t["tipo"] == GC.TIPO:
        return GC.segmentos(t, ls, ks)
    if t["tipo"] == MF.TIPO:
        return MF.segmentos(t, ls[ks[0]] if ks else None)
    return AV.segmentos(t, ls[ks[0]] if ks else None)


def antes_de_remover(m, t: dict) -> None:
    """Gancho de nucleo.trelica3d.remover_barras: o pega viga tira os grampos de viga (links) e emenda a viga."""
    if t.get("tipo") == PV.TIPO:
        PV.remover_grampos(m, t)
    elif t.get("tipo") == GC.TIPO:                     # guarda-corpo: a carga do "só peso" sai; nós a emendar
        GC.antes_de_remover(m, t)


def depois_de_remover(m, t: dict) -> None:
    """Gancho do fim de nucleo.trelica3d.remover_barras: o guarda-corpo emenda as barras que partiu nos postes."""
    if t.get("tipo") == GC.TIPO:
        GC.emendar_partidos(m, t)


def depois_de_gerar(m, t: dict, guardado: dict) -> list[int]:
    """Gancho do fim de nucleo.trelica3d.gerar (antes de pôr as cargas de volta): o pega viga põe os grampos de viga;
    a mão francesa, os apoios. Devolve as barras que recebem as cargas guardadas."""
    if t.get("tipo") == PV.TIPO:
        return PV.grampos(m, t)
    if t.get("tipo") == GC.TIPO:
        return GC.apoios(m, t)
    return MF.apoios(m, t, guardado) if t.get("tipo") == MF.TIPO else t["barras"]


def ligar(m, t: dict, tubos: list, barras: list) -> tuple[list[int], list[int]]:
    """Abraçadeiras entre os tubos afastados da feature (chamada por nucleo.trelica3d.gerar): a mão francesa liga os
    seus pares; o pega viga, os do andaime + montante–transversal (nucleo.pega_viga_grelha.LIGA); os demais, os do
    andaime (nucleo.andaime_exc.LIGA)."""
    from nucleo import andaime_exc as AE
    if t.get("tipo") == MF.TIPO:
        return MF.ligar(m, t, tubos, barras)
    if t.get("tipo") == PV.TIPO:
        return AE.ligar(m, tubos, barras, liga=PV.LIGA, d_max=PV.PG.d_max(t))
    return AE.ligar(m, tubos, barras)
