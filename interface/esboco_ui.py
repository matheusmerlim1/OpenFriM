"""Esboço na tela como no SOLIDWORKS (Esboço › Linha / Retângulo / Cota inteligente, plano, Normal a, canto de
confirmação ✓ ✗) e Membro estrutural (linhas do esboço → barras com o perfil escolhido).

Fluxo: Esboço (escolhe o plano; a vista fica normal a ele e mostra a grade) → Linha: clique no início e nos pontos
seguintes (encadeia; botão direito ou Esc termina a cadeia); a linha "puxa" do último ponto até o cursor com o
comprimento e a relação H/V; o clique gruda nas pontas/meios das linhas e nos nós que estão no plano, senão na grade.
Valores exatos: digite Δu/Δv ou comprimento/ângulo no painel e Enter. Cota inteligente (ou duplo clique / botão
Cota…): desenhe a linha à mão e depois dê o comprimento e o ângulo, como no SOLIDWORKS. ✓ sai do esboço mantendo as linhas; ✗ descarta o que foi feito nesta edição.
Membro estrutural: escolha o perfil, clique nas linhas (ou use as selecionadas no esboço) → ✓ cria/troca as barras.

Este módulo só reexporta os nomes; o código está em interface/esboco/ e em interface/icones.py.
"""
# Fachada: só reexporta os nomes (os testes e módulos antigos importam daqui).
from PySide6.QtWidgets import QDialog  # noqa: F401
from interface.icones import icone  # noqa: F401
from interface.icones_extra import _icone_extra  # noqa: F401
from interface.esboco.constantes import (  # noqa: F401
    ACOES, COR_LINHA, COR_LINK, COR_MEMBRO, COR_PREVIA, COR_SEL, FERRAMENTAS, LINHA_TIPO, NO_MODELO)
from interface.esboco.dialogos import DialogoCota, DialogoPlano  # noqa: F401
from interface.esboco.paineis import PainelEsboco, PainelEscolherPlano, rolagem  # noqa: F401
from interface.esboco.painel_membro import PainelMembro, grupos_perfis  # noqa: F401
from interface.esboco.canto import CantoConfirmacao  # noqa: F401
from interface.esboco.controle import ControleEsboco  # noqa: F401
