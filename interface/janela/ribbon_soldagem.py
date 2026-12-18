"""Botões da aba 2 Perfil — soldagem (Chapa, Canto, Aparar/Estender de perfil, ferramentas de solda, Lista de soldas) — e a aba própria
3 Treliça e pau de carga (pedido de 16/dez): Treliça de N tubos, Torre, Andaime, Contraventamento entre duas linhas,
Mão francesa, Plataforma e Pega viga (17/dez), Combinar em treliça (18/dez) | edição tubo a tubo | Cabo só à tração | Verificar abraçadeiras (17/dez)."""
from __future__ import annotations

SOLDAGEM = (
    ("aparar", "aparar_membro", "Aparar", "Aparar/Estender: leva a ponta do membro até outro (encurta ou alonga) e "
     "liga os dois"),
    ("tampa", "tampa", "Tampa", "Tampa de extremidade: chapa que fecha a ponta do perfil (End cap)"),
    ("reforco", "reforco", "Reforço", "Gusset: chapa no canto entre duas barras (clique no nó ou nas duas barras) — "
     "triangular, poligonal ou curva, na mesa de cima, de baixo ou na alma, com prévia; casca na análise"),
    ("solda", "solda", "Solda", "Cordão de solda: filete em volta da ponta da barra no encontro (Weld bead)"),
    ("corte", "corte", "Corte", "Corte extrudado: contornos de outro esboço atravessam a chapa (recorte, rasgo)"),
    ("furo", "furo", "Furo", "Furo de passagem para parafuso na chapa (ISO 273), um por clique"),
    ("chanfro", "chanfro", "Chanfro", "Chanfro nos cantos da chapa"))
PAU_DE_CARGA = (
    ("trelica", "trelica", "Treliça", "Pau de carga: a linha do esboço vira treliça de N tubos (2 plana, "
     "3 triângulo, 4 retângulo, 5+ polígono) com montantes e diagonais (seção constante ou afunilada)"),
    ("torre", "torre", "Torre", "Pau de carga: o contorno em planta (retângulo) sobe como torre — "
     "pilares nos cantos, horizontais, diagonais nas faces e em planta"),
    ("andaime", "andaime", "Andaime", "O retângulo em planta vira andaime de tubo Ø48,3 × 3,2 (ajustável): "
     "montantes por vão, longarinas, travessas e diagonais por nível. Forma \"Em volta de um objeto\": torre de "
     "tubos envolvendo um pilar/coluna (eixo inclinado vale) — montantes, raio, altura e passo ajustáveis"),
    ("contrav", "contrav", "Contraventamento", "Clique em duas linhas (ex.: dois pilares): horizontais e diagonais "
     "entre elas (X, zigue-zague ou simples), com o tubo escolhido"),
    ("mao", "mao", "Mão francesa", "Braço em balanço de tubos saindo da torre: viga e inclinada em feixe (nº de "
     "tubos e passo), pendurais, transversais no ponto de carga, repetição (quantidade e distância), uma ou duas "
     "faces e ligação na torre — reforço = mais tubos, pendurais ou transversais"),
    ("tubo", "tubo", "Ajustar tubo", "Os tubos clicados passam a N tubos juntos (feixe) de Ø × parede — "
     "3 viram 2 ou 5 sem redesenhar; fica guardado ao refazer o andaime/treliça"),
    ("remover_tubo", "remover_tubo", "Remover tubo", "Tira tubos do andaime/treliça (continuam fora ao refazer)"),
    ("incluir_tubo", "incluir_tubo", "Incluir tubo", "Tubo novo entre dois pontos (nó ou meio de barra), dentro do "
     "andaime/treliça"),
    ("cabo", "cabo", "Cabo", "Estai / cabo de içamento: barra que só trabalha à tração (frouxo se comprimido)"))
PLATAFORMA = (("plataforma", "plataforma", "Plataforma", "Plataforma de trabalho de tubo e abraçadeira sobre um contorno "
               "FECHADO do esboço (qualquer polígono): montantes, longarinas, travessas, guarda-corpo e diagonais — "
               "altura, vãos e travessas ajustáveis (é o Andaime na forma \"Plataforma sobre esboço\")"),)
PEGA_VIGA = (("pegaviga", "pega_viga", "Pega viga", "Tubos presos por grampo de viga num perfil I/H/W/U já "
              "modelado (clique na viga): transversais embaixo ou em cima da mesa, partidas na alma ou inteiras, "
              "longarinas com abraçadeira e um par de grampos por transversal — medidas reais do perfil, aviso de "
              "colisão e de falta de espaço para o grampo"),)


def botoes(j, p, c):
    """p = painel da aba; c = fábrica de ações do ribbon (ícone, texto, função, dica)."""
    j.ac_chapa = c("chapa", "Chapa / Área", lambda: j.esb.abrir_chapa(), "Chapa / Área (antigos Chapa e Áreas; "
                   "Ressalto extrudado do SOLIDWORKS): contornos de um esboço ou das barras clicadas × espessura — "
                   "na análise: só carga, diafragma, corpo rígido, membrana, placa ou casca; carga de área opcional")
    p.grande(j.ac_chapa)
    j.ac_canto = c("canto", "Canto", lambda: j.esb.escolher_canto(),
                   "Tratamento de canto (Trim do SOLIDWORKS): bolinha em cada encontro de perfis; clique na bolinha — "
                   "meia-esquadria, topo 1/2, ordem de corte, folga e ligação rígida ou rotulada")
    p.grande(j.ac_canto)
    j.ac_aparar_perfil = c("aparar_perfil", "Aparar/Estender", lambda: j.esb.iniciar_solda("aparar_perfil"),
                           "Aparar/Estender de perfil (Trim/Extend do SOLIDWORKS): corta ou alonga os perfis até "
                           "uma face/plano ou até outros perfis — aparar no limite, meia-esquadria, topo 1 ou 2; "
                           "fica como feature na árvore (só com perfis no modelo)")
    p.grande(j.ac_aparar_perfil)
    _grandes(j, p, c, SOLDAGEM)
    j.ac_lista_soldas = c("lista_soldas", "Lista de soldas", lambda: j.esb.mostrar_lista_soldas(),
                          "Cordões de solda do modelo: perna, garganta, comprimento e massa (Weld table)")
    p.grande(j.ac_lista_soldas)
    habilitar_perfis(j)


def habilitar_perfis(j):
    """Canto e Aparar/Estender só ficam ativos com algum perfil (barra) modelado (pedido de 18/dez)."""
    proj = getattr(j, "proj", None)
    tem = bool(proj and proj.sap.barras)
    for nome in ("ac_canto", "ac_aparar_perfil"):
        ac = getattr(j, nome, None)
        if ac is not None:
            ac.setEnabled(tem)


def _grandes(j, p, c, grupo):
    for chave, ic, txt, dica in grupo:
        setattr(j, f"ac_{chave}", c(ic, txt, lambda k=chave: j.esb.iniciar_solda(k), dica))
        p.grande(getattr(j, f"ac_{chave}"))


def aba_pau_de_carga(j, cm, c):
    """Aba 3: gerar a estrutura (Treliça, Torre, Andaime, Contraventamento, Mão francesa) | mexer nos tubos | Cabo."""
    p = cm.aba("3 Treliça e pau de carga", "Pau de carga e andaime: treliça de N tubos, torre, andaime, "
               "contraventamento, ajuste tubo a tubo e cabos")
    _grandes(j, p, c, PAU_DE_CARGA[:3] + PLATAFORMA + PAU_DE_CARGA[3:5] + PEGA_VIGA)
    j.ac_combinar = c("trelica", "Combinar em treliça", lambda: j.esb.iniciar_combinar(sorted(j.barras_realcadas())),
                      "Barras soltas (ex.: os membros importados do SOLIDWORKS, um por perfil, linhas partidas) viram "
                      "UMA Treliça editável: o programa reconhece banzos, montantes, diagonais, passo e perfis; escolha "
                      "as barras (árvore ou clique na vista), confira a prévia e ✓ (Ctrl+Z desfaz)")
    p.grande(j.ac_combinar)
    p.separador()
    _grandes(j, p, c, PAU_DE_CARGA[5:8])
    p.separador()
    _grandes(j, p, c, PAU_DE_CARGA[8:])
    p.separador()
    j.ac_verificar_abrac = c("abracadeira", "Verificar abraçadeiras", lambda: j.verificar_abracadeiras(),
                             "Mostra todas as abraçadeiras do andaime (bolinhas, com a contagem): clique na bolinha "
                             "remove; clique em dois tubos adiciona no cruzamento ou no ponto de menor distância "
                             "(Ctrl+Z desfaz; Esc sai)")
    p.grande(j.ac_verificar_abrac)


def botoes_entradas(j, p, c):
    """Aba 4 (17/dez): separador + Carga por clique (força, momento, distribuída, concentrada, apoio — prévia na
    vista antes de confirmar) e Conferir entradas (apoios, ligações, cargas, casos e unidades, com destaque)."""
    from interface.janela.conferir_entradas import abrir_conferir
    p.separador()
    j.ac_carga_clique = c("forca", "Carga por clique", lambda: j.abrir_carga_clique(),
                          "Escolha o tipo (força ou momento no nó, distribuída ou concentrada na barra, apoio), o "
                          "padrão, a direção e o valor e clique nos nós/barras (Ctrl + arrastar = janela). A vista "
                          "mostra as setas com o valor antes de aplicar; Ctrl+Z desfaz")
    p.grande(j.ac_carga_clique)
    j.ac_conferir = c("diagnostico", "Conferir entradas", lambda: abrir_conferir(j),
                      "Lista e destaca na vista o que parece errado: nós soltos, apoio insuficiente (por direção), "
                      "liberações instáveis, cargas fora da barra / zero / unidade suspeita, padrão sem carga, "
                      "combinação vazia. Roda sozinho ao analisar (só avisa)")
    p.grande(j.ac_conferir)
