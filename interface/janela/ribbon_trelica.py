"""Aba "3 Treliça e pau de carga" do CommandManager: TUDO de andaime e pau de carga numa aba só (pedido de 23/dez:
"ITENS DE ANDAIME TEM QUE FICAR NA ABA 3 ONDE TEM TRELIÇA E TUDO MAIS"; regra "andaime é tudo de andaime").

Mesma lógica das abas 2 Perfil e 4 Concreto, da esquerda para a direita, grupos separados por um traço:
    Criar             — Treliça, Torre, Andaime, Plataforma, Contraventamento, Mão francesa, Pega viga, Guarda-corpo,
                        Tubo de andaime, Cabo, Combinar em treliça
    Ajustar           — Ajustar tubo, Remover tubo, Incluir tubo, Ligar tubos do andaime nas abraçadeiras
    Cargas de andaime — Cargas EN 12811-1 (veio da aba 5)
    Verificar         — Verificar abraçadeiras, Analisar abraçadeiras (veio da aba 7)
    Norma             — EN 12811-1:2003 (a página de referência, veio da aba 8)
O que serve também ao aço (cargas gerais, Analisar, Verificar norma, AISC/NBR) fica nas abas 5 a 8. As listas de
botões (PAU_DE_CARGA, PLATAFORMA, …) continuam em interface/janela/ribbon_soldagem.py."""
from __future__ import annotations

from interface.janela.ribbon_soldagem import GUARDA_CORPO, PAU_DE_CARGA, PEGA_VIGA, PLATAFORMA, _grandes

TITULO = "3 Treliça e pau de carga"
DICA_ABA = ("Pau de carga e andaime: treliça de N tubos, torre, andaime, contraventamento, ajuste tubo a tubo, cabos, "
            "cargas e verificação pela EN 12811-1")
LIGAR = "Ligar tubos do andaime nas abraçadeiras"
# grupo → botões, na ordem da faixa (test_padrao_abas / test_andaime_aba3 conferem)
GRUPOS = {
    "Criar": ("Treliça", "Torre", "Andaime", "Plataforma", "Contraventamento", "Mão francesa", "Pega viga",
              "Guarda-corpo", "Tubo de andaime", "Cabo", "Combinar em treliça"),
    "Ajustar": ("Ajustar tubo", "Remover tubo", "Incluir tubo", LIGAR),
    "Cargas de andaime": ("Cargas EN 12811-1",),
    "Verificar": ("Verificar abraçadeiras", "Analisar abraçadeiras"),
    "Norma": ("EN 12811-1:2003",),
}


def _criar(j, p, c):
    _grandes(j, p, c, PAU_DE_CARGA[:3] + PLATAFORMA + PAU_DE_CARGA[3:5] + PEGA_VIGA + GUARDA_CORPO)
    j.ac_tubo_andaime = c("tubo_andaime", "Tubo de andaime", lambda: j.esb.abrir_membro(elemento="tubo"),
                          "Linhas do esboço viram tubo de andaime (23/dez, saiu do Membro estrutural): Ø48,3 × 3,2 "
                          "aço, Ø48,3 × 4,0 alumínio ou outro Ø × parede, e quantos tubos juntos na linha (feixe); "
                          "grupos, material e ✓ como no Membro estrutural")
    p.grande(j.ac_tubo_andaime)
    _grandes(j, p, c, PAU_DE_CARGA[8:])                     # Cabo: cria elemento → junto dos que criam (23/dez)
    j.ac_combinar = c("combinar_trelica", "Combinar em treliça",
                      lambda: j.esb.iniciar_combinar(sorted(j.barras_realcadas())),
                      "Barras soltas (ex.: os membros importados do SOLIDWORKS, um por perfil, linhas partidas) viram "
                      "UMA Treliça editável: o programa reconhece banzos, montantes, diagonais, passo e perfis; "
                      "escolha as barras (árvore ou clique na vista), confira a prévia e ✓ (Ctrl+Z desfaz)",
                      demo="trelica")
    p.grande(j.ac_combinar)


def _ajustar(j, p, c):
    _grandes(j, p, c, PAU_DE_CARGA[5:8])
    j.ac_ligar_tubos = c("abracadeira", LIGAR, lambda: j.ligar_tubos(),   # saiu do menu Arquivo (23/dez)
                         "Tubos soltos do andaime (lidos do SOLIDWORKS, um ao lado do outro): nó em cada eixo e uma "
                         "barra curta = abraçadeira em cada encontro de tubos encostados")
    p.grande(j.ac_ligar_tubos)


def _cargas(j, p, c):
    from interface import en12811_ui as EU                     # EU.abrir na hora do clique (testes trocam)
    j.ac_cargas_en = c("cargas_andaime", "Cargas EN 12811-1", lambda: EU.abrir(j),
                       "Andaime pela EN 12811-1: classe de carga, níveis de trabalho, vento, item içado, guarda-corpo "
                       "e imperfeição → padrões EN_ e combinações ENU (cálculo) / ENK (característica)",
                       demo="abracadeira")
    p.grande(j.ac_cargas_en)


def _verificar(j, p, c):
    from interface.janela import abracadeiras as jab
    j.ac_verificar_abrac = c("abrac_verificar", "Verificar abraçadeiras", lambda: j.verificar_abracadeiras(),
                             "Mostra todas as abraçadeiras do andaime (bolinhas, com a contagem): clique na bolinha "
                             "remove; clique em dois tubos adiciona no cruzamento ou no ponto de menor distância "
                             "(Ctrl+Z desfaz; Esc sai)", demo="abracadeira")
    p.grande(j.ac_verificar_abrac)
    j.ac_analisar_abrac = c("abrac_analisar", "Analisar abraçadeiras", lambda: j.abracadeiras(),
                            "Abraçadeiras do andaime pela EN 12811-1 (Tabela C.1): fator de 0 a 1 em cada conexão "
                            "(seta: todas, só a maior, clicar num ponto ou verificar/editar)", demo="abracadeira")
    p.grande(j.ac_analisar_abrac, jab.menu_abracadeiras(j, c))


def _norma(j, p, c):
    from nucleo.normas import en12811 as EN
    p.grande(c("norma_andaime", EN.NOME, lambda: j.abrir_referencia(EN.NOME),
               f"{EN.TITULO}: andaime de tubo e abraçadeira — coeficientes, abraçadeiras (Anexo C), tubos (9), "
               "flechas", demo="norma"))


def aba_pau_de_carga(j, cm, c):
    """Aba 3: criar | ajustar | cargas de andaime | verificar | norma (a mesma lógica das abas 2 e 4)."""
    p = cm.aba(TITULO, DICA_ABA)
    for k, montar in enumerate((_criar, _ajustar, _cargas, _verificar, _norma)):
        if k:
            p.separador()
        montar(j, p, c)
    return p
