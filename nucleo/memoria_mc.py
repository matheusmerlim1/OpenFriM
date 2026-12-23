"""Memória de cálculo completa (.docx), no formato das memórias de cálculo da equipe (MC/FDOC: capa, listas, sumário,
introdução, referências, metodologia, materiais, seções, condições de contorno, modelo, carregamentos, combinações,
resultados, verificação pela norma com as fórmulas desenvolvidas, deformações, reações, conclusão e apêndices).

As fórmulas saem como equações do Word (nucleo/equacao_word), com os valores substituídos — como as folhas de
verificação do SAP2000 e as memórias feitas à mão. As figuras vêm prontas da interface (`figuras`), cada uma com a
sua legenda numerada (campo SEQ do Word: a Lista de figuras se monta sozinha ao abrir).
"""

from __future__ import annotations
from nucleo.equacao_word import bloco, eq  # noqa: F401 (reexportado)
from nucleo.memoria import br  # noqa: F401 (reexportado)
from nucleo.projeto import ANALISES, Projeto  # noqa: F401 (reexportado)
from nucleo.projeto_rodadas import _props_tensao  # noqa: F401 (reexportado)
from nucleo.relatorio_analise import tem as _tem  # noqa: F401 (reexportado)
from nucleo.memoria_calculo.constantes import APOIOS, EQ_GERAIS, GDL, G_ACEL, PADRAO_DADOS  # noqa: F401
from nucleo.memoria_calculo.calculos import comprimento, flechas, nome_apoio, resultantes_padrao  # noqa: F401
from nucleo.memoria_calculo.documento import _Doc, _Numero, _tabela_inteira, imagens_analise  # noqa: F401
from nucleo.passo.base import _n  # noqa: F401
from nucleo.memoria_calculo.detalhes import (  # noqa: F401
    _detalhe_aisc360,
    _detalhe_asd,
    _detalhe_nbr,
    _secao_norma,
    detalhe_barra)
from nucleo.memoria_calculo.gerar import gerar  # noqa: F401
