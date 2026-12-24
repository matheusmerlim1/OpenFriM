"""Rodada 26 de tempo: o sólido dos perfis de cada figura (solidos_base.com_origem) juntava os trechos e fundia os
pontos iguais (PolyData.merge, ~40 ms) a cada desenho — nas figuras da memória, a mesma geometria indeformada em todas
as combinações e vistas (galpão médio: ~8 s). Agora a (malha, deformada) é fundida uma vez, com o nº de cada ponto no
lugar do valor, e cada desenho só copia o valor do ponto de origem. Igual bit a bit ao merge de antes."""
from types import SimpleNamespace

import numpy as np

from interface.janela import solidos_base as SB
from interface.janela.grafico import GraficoMixin
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG
from testes.modelos_galpao import galpao
from testes.test_tempo_solidos_normais import _iguais


def _janela(tmp_path, sap):
    return SimpleNamespace(proj=Projeto(tmp_path / "m.$2k", tmp_path / "t", sap))


def test_fundido_uma_vez_igual_ao_merge(tmp_path, monkeypatch):
    r = np.random.default_rng(26)
    for sap in (MG.portico_misto(), galpao(2, 4, n_combos=3, n_strength=1)):
        j = _janela(tmp_path, sap)
        fundir = []
        orig = SB.deformados
        monkeypatch.setattr(SB, "deformados", lambda *a, **k: (fundir.append(1), orig(*a, **k))[1])
        n = 0
        for combo in j.proj.combos[:3]:
            g = j.proj.geometria(combo)
            b = SB.base(j, combo)
            for pts in (g["pontos"], g["pontos"], g["pontos"] + r.normal(0, 25, g["pontos"].shape)):
                for esc in (r.normal(size=len(g["elementos"])), None):
                    sol = GraficoMixin.solidos_deformados(j, combo, pts, esc)
                    _iguais(sol, orig(b, np.asarray(pts, float) - g["pontos"], esc))
                    sol.point_data["resultado"][:] = -7.0          # o desenho mexendo na cópia não estraga a guardada
                    n += 1
        monkeypatch.setattr(SB, "deformados", orig)
        assert len(fundir) < n / 2
