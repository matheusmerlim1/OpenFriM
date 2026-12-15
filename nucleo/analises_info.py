"""O que é cada análise e quando usar (dica ao passar o mouse no combo Análise, pedido de 16/dez)."""
from __future__ import annotations

DICAS = {
    "1a": ("1ª ordem elástica — equilíbrio na forma ORIGINAL da estrutura, material sempre elástico (linear). "
           "Rápida e superpõe cargas.\nIndicada para: estruturas rígidas e pouco esbeltas, pré-dimensionamento, "
           "verificação pela AISC/NBR quando a norma já cobre os efeitos de 2ª ordem por fatores (B1/B2) ou o "
           "deslocamento lateral é pequeno."),
    "2a": ("2ª ordem elástica (P-Delta) — o equilíbrio é refeito na forma DEFORMADA: a carga vertical sobre o "
           "deslocamento gera momento extra. Material elástico.\nIndicada para: pórticos e torres esbeltas, "
           "andaimes, paus de carga, pilares com muita carga axial — é o que a AISC 360 (Método da Análise Direta) "
           "pede. Na dúvida, use esta."),
    "flamb": ("Flambagem elástica (autovalores) — calcula o FATOR de carga em que a estrutura perde a estabilidade "
              "e o modo (a forma) da flambagem. Não dá esforços.\nIndicada para: saber o quanto falta para "
              "instabilizar (fator < ~3–5 pede 2ª ordem), achar comprimentos de flambagem e travamentos que "
              "faltam."),
    "inel2": ("2ª ordem inelástica (fibras) — forma deformada + material que escoa (seção dividida em fibras): "
              "mostra plastificação e a carga de colapso. Mais lenta; precisa do OpenSees.\nIndicada para: "
              "reserva de resistência, estruturas existentes/sobrecarregadas, estudos além do elástico — não "
              "substitui a verificação pela norma."),
}


def dica(chave: str) -> str:
    """Texto da análise (vazio se não houver)."""
    return DICAS.get(chave, "")
