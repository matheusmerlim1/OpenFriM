"""Botões de soldagem da aba 2 Perfil (como a aba Weldments do SOLIDWORKS): Chapa e Tratamento de canto."""
from __future__ import annotations


def botoes(j, p, c):
    """p = painel da aba; c = fábrica de ações do ribbon (ícone, texto, função, dica)."""
    j.ac_chapa = c("area", "Chapa", lambda: j.esb.abrir_chapa(), "Chapa (Ressalto extrudado do SOLIDWORKS): contornos "
                   "do esboço × espessura, direção, material e malha — casca ligada às vigas")
    p.grande(j.ac_chapa)
    j.ac_canto = c("membro", "Tratamento de canto", lambda: j.esb.escolher_canto(),
                   "Encontro de perfis (Tratamento de canto do SOLIDWORKS): clique no nó — meia-esquadria, topo 1/2, "
                   "folga e ligação rígida ou rotulada na análise")
    p.grande(j.ac_canto)
