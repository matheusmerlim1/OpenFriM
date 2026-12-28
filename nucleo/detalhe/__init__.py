"""Detalhamento automático (aba 9 Detalhamento): folhas de desenho geradas do modelo, como o desenho do SOLIDWORKS.

Folha 1 = vista isométrica + lista de corte (com balões); folha 2 = vistas frontal, superior e lateral (1º diedro)
com as cotas características (vãos entre eixos, totais, elevações). O que o usuário ajusta na tela (posição das
vistas, cotas e balões, textos, escalas, notas, itens ocultos) é o ESTADO de edição (nucleo/detalhe/estado.py),
guardado no projeto; o resto é refeito do modelo a cada vez.

Coordenadas de papel: mm, origem no canto inferior esquerdo da folha, y para cima (como no DXF); a interface vira o
y. Módulos: formatos (folha, carimbo, escalas), projecao (vistas), cotas, lista (lista de corte), tabela, baloes,
folha (montagem), estado (edições e gravação), dxf (exportação)."""
