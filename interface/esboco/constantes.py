"""Cores, ferramentas e ações do esboço (como no SOLIDWORKS)."""
from __future__ import annotations
from nucleo import esboco_cliques as C
from interface.esboco.cores import PALETA_CLARA as _P

# cores no fundo CLARO; na vista o desenho pega a paleta do fundo atual (interface/esboco/cores.py: paleta(j))
COR_LINHA = _P["linha"]        # linha de esboço sem perfil (azul, como esboço sub-definido no SOLIDWORKS)
COR_MEMBRO = _P["membro"]      # linha que já é membro estrutural
COR_SEL = _P["sel"]            # selecionada (laranja: destaca sobre a linha azul ou preta)
COR_PREVIA = _P["previa"]
FERRAMENTAS = {"selecionar": "Selecionar", "linha": "Linha", "retangulo": "Retângulo", "cota": "Cota inteligente",
               **{k: v[0] for k, v in C.FERRAMENTAS.items()}, "aparar": "Aparar entidades",
               "estender": "Estender entidades", "tesoura": "Cortar (tesoura)"}
# ações sobre a seleção (botões, não modos)
ACOES = {"construcao": "Geometria de construção (liga/desliga nas selecionadas)", "deslocar": "Deslocar entidades…",
         "espelhar": "Espelhar entidades (eixo = linha de centro selecionada)", "padrao_linear": "Padrão linear…",
         "padrao_circular": "Padrão circular…", "converter": "Converter entidades (linhas/barras de outro plano → "
                                                             "projetadas neste)"}
LINHA_TIPO = ("linha", "linha_centro")            # ferramentas de linha encadeada
COR_LINK = _P["link"]                             # links (nós presos sem barra): roxo, tracejado
NO_MODELO = "No modelo"
