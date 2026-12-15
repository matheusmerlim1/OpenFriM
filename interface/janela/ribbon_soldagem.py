"""Botões de soldagem da aba 2 Perfil (como a aba Weldments do SOLIDWORKS): Chapa, Tratamento de canto, ferramentas
de solda e o pau de carga (Treliça de N tubos, Torre pela planta, Andaime e
edição tubo a tubo, Cabo só à tração)."""
from __future__ import annotations


def botoes(j, p, c):
    """p = painel da aba; c = fábrica de ações do ribbon (ícone, texto, função, dica)."""
    j.ac_chapa = c("chapa", "Chapa", lambda: j.esb.abrir_chapa(), "Chapa (Ressalto extrudado do SOLIDWORKS): contornos "
                   "do esboço × espessura, direção, material e malha — casca ligada às vigas")
    p.grande(j.ac_chapa)
    j.ac_canto = c("canto", "Canto", lambda: j.esb.escolher_canto(),
                   "Encontro de perfis (Tratamento de canto do SOLIDWORKS): clique no nó — meia-esquadria, topo 1/2, "
                   "folga e ligação rígida ou rotulada na análise")
    p.grande(j.ac_canto)
    for chave, ic, txt, dica in (
            ("aparar", "aparar_membro", "Aparar", "Aparar/Estender: leva a ponta do membro até outro (encurta ou alonga) e liga os dois"),
            ("tampa", "tampa", "Tampa", "Tampa de extremidade: chapa que fecha a ponta do perfil (End cap)"),
            ("reforco", "reforco", "Reforço", "Chapa triangular no canto entre duas barras (Gusset) — casca na análise"),
            ("solda", "solda", "Solda", "Cordão de solda: filete em volta da ponta da barra no encontro (Weld bead)"),
            ("corte", "corte", "Corte", "Corte extrudado: contornos de outro esboço atravessam a chapa (recorte, rasgo)"),
            ("furo", "furo", "Furo", "Furo de passagem para parafuso na chapa (ISO 273), um por clique"),
            ("chanfro", "chanfro", "Chanfro", "Chanfro nos cantos da chapa"),
            ("trelica", "trelica", "Treliça", "Pau de carga: a linha do esboço vira treliça de N tubos (2 plana, "
             "3 triângulo, 4 retângulo, 5+ polígono) com montantes e diagonais (seção constante ou afunilada)"),
            ("torre", "torre", "Torre", "Pau de carga: o contorno em planta (retângulo) sobe como torre — "
             "pilares nos cantos, horizontais, diagonais nas faces e em planta"),
            ("andaime", "andaime", "Andaime", "O retângulo em planta vira andaime de tubo Ø48,3 × 3,2 (ajustável): "
             "montantes por vão, longarinas, travessas e diagonais por nível"),
            ("tubo", "tubo", "Ajustar tubo", "Os tubos clicados passam a N tubos juntos (feixe) de Ø × parede — "
             "3 viram 2 ou 5 sem redesenhar; fica guardado ao refazer o andaime/treliça"),
            ("remover_tubo", "remover_tubo", "Remover tubo", "Tira tubos do andaime/treliça (continuam fora ao refazer)"),
            ("incluir_tubo", "incluir_tubo", "Incluir tubo", "Tubo novo entre dois nós, dentro do andaime/treliça"),
            ("cabo", "cabo", "Cabo", "Estai / cabo de içamento: barra que só trabalha à tração (frouxo se comprimido)")):
        setattr(j, f"ac_{chave}", c(ic, txt, lambda k=chave: j.esb.iniciar_solda(k), dica))
        p.grande(getattr(j, f"ac_{chave}"))
    j.ac_lista_soldas = c("lista_soldas", "Lista de soldas", lambda: j.esb.mostrar_lista_soldas(),
                          "Cordões de solda do modelo: perna, garganta, comprimento e massa (Weld table)")
    p.grande(j.ac_lista_soldas)
