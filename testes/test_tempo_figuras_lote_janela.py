"""Figuras da memória pela janela num lote (rodada 12 de tempo, 23/dez): plotter reaproveitado e, por modelo, os
símbolos dos apoios, o mapa das barras-feixe, a geometria e o tamanho feitos 1× só. As imagens saem iguais às de
plotters novos fora do lote; mudar o modelo (outro objeto) faz tudo de novo."""
import numpy as np
from PIL import Image

from interface.janela import plotter_lote as PL
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def _px(arq):
    return np.asarray(Image.open(arq).convert("RGB"), int)


def test_figuras_no_lote_iguais_e_feitas_uma_vez_por_modelo(j, tmp_path):
    portico(j, "AISC 360-16")
    seq = [("apoios", "Modelo (seções)", dict(camera="iso", marcar={"apoios": True})),
           ("planta", "Modelo (seções)", dict(camera="xy")),
           ("defo", "Deformada", dict(camera="iso", escala_def=0.0)),
           ("m3", "Esforço M3", dict(camera="xz", escala_def=0.0)),
           ("cargas", "Cargas", dict(camera="iso", marcar={"valores": True}, setas_memoria=True))]
    combo = {"Cargas": "SC"}
    for nome, vista, kw in seq:
        j.imagem_analise(tmp_path / f"f_{nome}.png", combo.get(vista, "C1"), vista, (800, 500), **kw)
    with PL.lote(j):
        for nome, vista, kw in seq:
            j.imagem_analise(tmp_path / f"l_{nome}.png", combo.get(vista, "C1"), vista, (800, 500), **kw)
        memo = dict(j._memo_lote)
        assert len(j._plotters_lote) == 1
    assert {"tam", "geo_sap"} <= set(memo) and any(k.startswith("apoios:") for k in memo)
    assert all(v[0] is j.proj.sap for k, v in memo.items() if not k.startswith("atores:"))   # atores: por chave (r36)
    assert j._memo_lote == {} and j._plotters_lote is None
    for nome, _, _ in seq:
        a, b = _px(tmp_path / f"f_{nome}.png"), _px(tmp_path / f"l_{nome}.png")
        assert a.shape == b.shape and np.abs(a - b).max() <= 2, nome   # ruído de 1–2 níveis (o mesmo de 2 rodadas)
