"""Botão "Cargas pré-estabelecidas" da aba Concreto (pedido de 22/dez: "coloque tudo numa mesma aba de concreto.
coloque normas tb, cargas pré estabelecidas tudo"). A aba é montada em interface/janela/ribbon.py; aqui só o botão,
no mesmo padrão de ribbon_cargas/ribbon_soldagem: c = fábrica de ações (ícone, texto, função, dica), p = painel."""
from __future__ import annotations

DICA = ("Biblioteca de cargas padrão: pesos específicos (concreto, aço, madeira, alvenaria…), sobrecargas de uso "
        "(edifícios, plataformas, escadas, offshore), permanentes típicas (forro, telha, grating, tubulação), "
        "guarda-corpo e vento NBR 6123 simplificado — com a norma e o item de cada valor. Escolha o item, ajuste o "
        "valor, o padrão (DEAD/LIVE/WIND) e aplique em barras (largura de influência), nós ou áreas")


def botoes_cargas_concreto(j, p, c):
    """Põe o botão no painel p da aba (o coordenador chama dentro da aba Concreto)."""
    from interface.cargas_pre_ui import abrir
    j.ac_cargas_pre = c("cargas_pre", "Cargas pré-estabelecidas", lambda: abrir(j), DICA, demo="distribuida")
    p.grande(j.ac_cargas_pre)
    return j.ac_cargas_pre
