"""Cores, ferramentas e ações do esboço (como no SOLIDWORKS)."""
from __future__ import annotations
from nucleo import esboco_cliques as C

COR_LINHA = "#0000ff"          # linha de esboço sem perfil (azul, como esboço sub-definido no SOLIDWORKS)
COR_MEMBRO = "#37474f"         # linha que já é membro estrutural
COR_SEL = "#4da6ff"            # selecionada (azul-claro, como no SOLIDWORKS)
COR_PREVIA = "#00897b"
FERRAMENTAS = {"selecionar": "Selecionar", "linha": "Linha", "retangulo": "Retângulo", "cota": "Cota inteligente",
               **{k: v[0] for k, v in C.FERRAMENTAS.items()}, "aparar": "Aparar entidades",
               "estender": "Estender entidades", "tesoura": "Cortar (tesoura)"}
# ações sobre a seleção (botões, não modos)
ACOES = {"construcao": "Geometria de construção (liga/desliga nas selecionadas)", "deslocar": "Deslocar entidades…",
         "espelhar": "Espelhar entidades (eixo = linha de centro selecionada)", "padrao_linear": "Padrão linear…",
         "padrao_circular": "Padrão circular…", "converter": "Converter entidades (linhas/barras de outro plano → "
                                                             "projetadas neste)"}
LINHA_TIPO = ("linha", "linha_centro")            # ferramentas de linha encadeada
COR_LINK = "#8e24aa"                              # links (nós presos sem barra): roxo, tracejado
NO_MODELO = "No modelo"
