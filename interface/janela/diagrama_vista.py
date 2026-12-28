"""Diagrama por trecho de barra na vista (razão, deslocamento e tensões em modo diagrama) com a geometria guardada
(Tempo r60): eixos e direções das faixas (nucleo.diagrama.geometria_elementos, ~40 ms no andaime de 11 mil barras)
só dependem do modelo e da malha — guardados por versão do modelo (interface.janela.versao_modelo.memo_varios) e
pelo conteúdo da geometria (Projeto.geometria devolve cópias); a cada desenho só a altura das faixas é refeita.
O mesmo resultado bit a bit de diagrama_elementos sem nada guardado."""
from __future__ import annotations

import numpy as np


def diagrama(j, pts, g, valores, tam):
    """diagrama_elementos(j.proj.sap, pts, g["elementos"], valores, g["barra"], tam) com a geometria guardada."""
    from nucleo.diagrama import diagrama_elementos, geometria_elementos
    from interface.janela.versao_modelo import memo_varios
    sap = j.proj.sap
    pts = np.asarray(pts, float)
    chave = (np.asarray(g["barra"]).tobytes(), np.asarray(g["elementos"]).tobytes(), pts.tobytes())
    geo = memo_varios(j, "diagrama_geometria", (sap,), chave,
                      lambda: geometria_elementos(sap, pts, g["elementos"], g["barra"]), 2)
    return diagrama_elementos(sap, pts, g["elementos"], valores, g["barra"], tam, geo=geo)


def eixos_vista(j, fs: list) -> tuple:
    """nucleo.diagrama.eixos_barras(sap, fs) guardado por versão do modelo (diagrama de esforço: trocar a combinação
    não refaz os eixos das barras)."""
    from nucleo.diagrama import eixos_barras
    from interface.janela.versao_modelo import memo_varios
    sap = j.proj.sap
    return memo_varios(j, "diagrama_eixos", (sap,), (np.asarray(fs, np.int64).tobytes(),),
                       lambda: eixos_barras(sap, fs), 2)
