"""O que é cada análise e cada motor e quando usar (dica ao passar o mouse no combo Análise, pedido de 16/dez)."""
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


DICAS_MOTOR = {
    "opensees": ("OpenSees — programa de elementos finitos da Universidade da Califórnia (Berkeley), externo e "
                 "gratuito. Faz todas as análises do OpenFriM, inclusive a 2ª ordem inelástica com fibras.\n"
                 "Indicado para: uso geral e para quando precisar da análise inelástica. É o padrão."),
    "interno": ("Solver interno — cálculo do próprio OpenFriM (matriz de rigidez em Python), sem instalar nada. "
                "Faz 1ª ordem, 2ª ordem (P-Delta) e flambagem elástica.\nIndicado para: modelos pequenos e médios, "
                "conferência rápida e máquinas sem o OpenSees."),
    "pynite": ("PyNite — pacote Python livre de pórticos 3D. Faz 1ª e 2ª ordem elásticas; não tem cascas, "
               "diafragmas, vínculos entre nós nem ligações semirrígidas (avisa em vez de calcular errado).\n"
               "Indicado para: conferir o resultado de outro motor num pórtico de barras."),
    "code_aster": ("Code_Aster — programa de elementos finitos da EDF (França), externo e gratuito. Faz 1ª ordem, "
                   "2ª ordem (P-Delta) e flambagem (inclui flambagem lateral com torção).\nIndicado para: conferir "
                   "o OpenSees com um programa independente e para modelos com muitas cascas. Mais lento."),
}


def dica(chave: str) -> str:
    """Texto da análise (vazio se não houver)."""
    return DICAS.get(chave, "")


def dica_motor(chave: str) -> str:
    """Texto do motor de cálculo (vazio se não houver)."""
    return DICAS_MOTOR.get(chave, "")
