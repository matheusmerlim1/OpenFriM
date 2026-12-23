"""Textos das dicas animadas dos campos da Análise otimizada e do Salvar resultados como (22/dez) — mesmo formato de
interface.dicas_campos_textos (rótulo → (animação, explicação)); juntados lá em DICAS."""
from __future__ import annotations

DICAS_OTIMIZADA: dict[str, tuple[str, str]] = {
    "Passo da cota": ("numero",
        "De quanto em quanto a cota varia em torno do valor atual (mm). Ex.: 100 com 5 abaixo e 5 acima numa "
        "altura de 1 300 mm roda 800, 900, … 1 800 mm."),
    "Ordem dos perfis": ("opcao",
        "Como os perfis da mesma família são enfileirados para pegar os menores e os maiores: pela massa por "
        "metro (kg/m) ou pela altura da seção (d)."),
    "Mesma série": ("perfil",
        "Só os perfis da mesma altura nominal do atual (ex.: W 200 × 15 a W 200 × 52), variando a massa."),
    "Fator de utilização máximo": ("numero",
        "Razão máxima aceita em TODAS as normas marcadas. 0,80 = a barra mais solicitada usa no máximo 80 % "
        "da resistência; a ótima é a variante mais leve que fica abaixo dele."),
    "Motor da análise": ("opcao",
        "Motor da análise de cada variante. O interno é o mais rápido em 1ª ordem; o OpenSees é o mesmo do "
        "Analisar."),
    "Combinações das normas": ("opcao",
        "Geradas pela norma (pelo tipo de cada padrão de carga, como o Comparar normas) ou as marcadas no "
        "modelo com Verificar aço."),
    "Faixa de valores": ("faixa",
        "Arraste as alças: a da esquerda dá quantos valores abaixo do atual, a da direita quantos acima. O "
        "total de rodadas é o produto das faixas marcadas."),
}
