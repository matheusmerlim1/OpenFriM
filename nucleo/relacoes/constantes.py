"""Tolerâncias, tipos de relação, glifos e tipos de cota do esboço."""
from __future__ import annotations

TOL = 0.5           # mm: pontos a menos disso são o mesmo ponto
LREF = 1000.0       # mm: escala dos resíduos de ângulo (fica comparável aos de comprimento)
TOL_RES = 1e-7      # resíduo aceito (mm)
RELACOES = {
    "horizontal": "Horizontal", "vertical": "Vertical", "ao_longo_x": "Ao longo de X", "ao_longo_y": "Ao longo de Y",
    "ao_longo_z": "Ao longo de Z", "coincidente": "Coincidente", "ponto_medio": "Ponto médio", "colinear": "Colinear",
    "paralela": "Paralela", "perpendicular": "Perpendicular", "igual": "Igual", "fixa": "Fixa",
    "simetrica": "Simétrica", "tangente": "Tangente", "concentrica": "Concêntrica", "coradial": "Coradial",
}
GLIFO = {"horizontal": "—", "vertical": "|", "ao_longo_x": "X", "ao_longo_y": "Y", "ao_longo_z": "Z",
         "coincidente": "◆", "ponto_medio": "M", "colinear": "≡", "paralela": "∥", "perpendicular": "⊥",
         "igual": "=", "fixa": "⚓", "simetrica": "⇋", "tangente": "T", "concentrica": "◎", "coradial": "◎=",
         "em_aresta": "⊏"}                         # linha convertida (Converter entidades): "Em aresta" do SW
COTAS = {"comprimento": "Comprimento", "distancia": "Distância", "distancia_h": "Distância horizontal",
         "distancia_v": "Distância vertical", "distancia_ponto_linha": "Distância ponto–linha",
         "distancia_linhas": "Distância entre linhas", "angulo": "Ângulo", "angulo_eixo": "Ângulo com o eixo u",
         "raio": "Raio", "diametro": "Diâmetro"}
