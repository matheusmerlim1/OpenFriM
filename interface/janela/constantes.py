"""Constantes da janela principal: vistas, faixas de cor da razão (SAP2000) e câmeras."""
from __future__ import annotations
import numpy as np


VERSAO = "0.6.10"
VISTAS = ["Modelo (seções)", "Cargas (todas)", "Cargas", "Deformada", "Esforço P", "Esforço V2", "Esforço V3", "Esforço T", "Esforço M2",
          "Esforço M3", "Tensão normal", "Tensão axial", "Tensão de flexão", "Tensão de von Mises", "Razão (norma)",
          "Modo de flambagem"]
TENSAO_VISTA = {"Tensão normal": "normal", "Tensão axial": "axial", "Tensão de flexão": "flexao",
                "Tensão de von Mises": "von_mises"}
# faixas de cor da razão como no SAP2000 (0–0,5 / 0,5–0,7 / 0,7–0,9 / 0,9–1,0 / > 1,0)
FAIXAS_AISC = [(0.5, "#5ab4e6", "0,00–0,50"), (0.7, "#3cb44b", "0,50–0,70"), (0.9, "#f0e130", "0,70–0,90"),
               (1.0, "#f58231", "0,90–1,00"), (np.inf, "#e6194b", "> 1,00")]
CAMERAS = {"3D": "iso", "Planta XY": "xy", "Elevação XZ": "xz", "Elevação YZ": "yz"}


class _PadraoVazio:
    nos, barras = (), ()


Padrao_vazio = _PadraoVazio()


def faixa_aisc(r: float) -> str:
    return next(c for lim, c, _ in FAIXAS_AISC if r <= lim)
