"""Dados das cintas de elevação (link-cinta): tabela comercial, fatores de modo e rigidez padrão — fácil de mudar.

Cinta plana de poliéster com olhais, NBR 15637-1:2023 / EN 1492-1, fator de segurança 7:1. A capacidade (WLL, carga
máxima de trabalho) é a de uso VERTICAL e a cor da cinta indica essa capacidade (código de cores da norma). O fator de
modo M multiplica a capacidade vertical conforme a forma de uso: enforcada (laço em volta do perfil) M = 0,8; reta, com
manilha ou olhal, M = 1,0. Os valores de cor e de M são os usuais de catálogo de fabricante — conferir na tabela do
fabricante da cinta usada.
"""
from __future__ import annotations

NORMA = "NBR 15637-1:2023 / EN 1492-1"
FATOR_SEGURANCA = 7                     # 7:1 (ruptura mínima = 7 × WLL)
G = 9.80665                             # 1 t de capacidade = 9,80665 kN

# fixação da cinta → (texto na tela, fator de modo M)
FIXACOES = {
    "enforcada": ("Enforcada em volta do perfil", 0.8),
    "manilha": ("Com manilha / olhal (reta)", 1.0),
}
FIXACAO_PADRAO = "enforcada"

# (cor, capacidade em uso vertical em t, cor na tela) — da menor para a maior
CINTAS = (
    ("Violeta", 1.0, "#7b1fa2"),
    ("Verde", 2.0, "#2e7d32"),
    ("Amarela", 3.0, "#f9a825"),
    ("Cinza", 4.0, "#757575"),
    ("Vermelha", 5.0, "#c62828"),
    ("Marrom", 6.0, "#6d4c41"),
    ("Azul", 8.0, "#1565c0"),
    ("Laranja", 10.0, "#ef6c00"),
)

# Rigidez axial EA (N) padrão: o poliéster alonga ~3 % na carga de trabalho; numa cinta de ~3 t (29,4 kN) isso dá
# EA ≈ 29,4 kN / 0,03 ≈ 1 000 kN. A rigidez só muda a divisão de carga quando há mais de um caminho (estrutura
# hiperestática); para uma cinta só, a força não depende dela. Editável por cinta.
EA_PADRAO = 1.0e6
EXPLICACAO_EA = ("Rigidez axial EA da cinta (força para 100 % de alongamento). Padrão 1 000 kN: o poliéster alonga "
                 "cerca de 3 % na carga de trabalho — numa cinta de ~3 t (29,4 kN), 29,4 / 0,03 ≈ 1 000 kN. Só muda a "
                 "divisão de carga entre caminhos (estrutura hiperestática). Use o alongamento do catálogo do "
                 "fabricante se tiver.")

PASSO_COMPRIMENTO = 0.5                 # m: comprimento comercial arredondado para cima a cada 0,5 m
COMPRIMENTO_MINIMO = 1.0                # m: menor cinta de catálogo

NOTA = ("Cores e fatores de modo (enforcada M = 0,8; manilha/olhal M = 1,0) de catálogo de fabricante, cinta plana de "
        f"poliéster com olhais ({NORMA}, FS {FATOR_SEGURANCA}:1, capacidade em uso vertical): conferir na tabela do "
        "fabricante. Use protetor de canto nas quinas do perfil. T k = força característica (sem majoração).")
