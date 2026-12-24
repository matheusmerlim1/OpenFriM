"""Rodada 20 de tempo (23/dez): nas figuras da memória os resultados ficam na geometria indeformada — o mesmo sólido
dos perfis em todas as combinações e vistas. (1) Combinações com malhas de mesmo conteúdo (mapas diferentes) montam
os trechos uma vez (interface/janela/solidos_base.base); (2) as normais do sólido (compute_normals) saem da geometria
guardada e só o "resultado" de cada ponto é copiado (solidos_base.com_normais). Tudo IGUAL bit a bit ao de antes:
pontos, faces, normais (por ponto e por célula), resultado e elemento."""
from types import SimpleNamespace

import numpy as np

from interface.janela import solidos_base as SB
from interface.janela.grafico import GraficoMixin
from nucleo import modelos_prontos as MP
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _janela(tmp_path, sap):
    return SimpleNamespace(proj=Projeto(tmp_path / "m.$2k", tmp_path / "t", sap))


def _iguais(a, b):
    assert a.n_points == b.n_points and a.n_cells == b.n_cells
    assert np.array_equal(np.asarray(a.points), np.asarray(b.points))
    assert np.array_equal(np.asarray(a.faces), np.asarray(b.faces))
    assert list(a.point_data.keys()) == list(b.point_data.keys())
    assert list(a.cell_data.keys()) == list(b.cell_data.keys())
    for k in a.point_data.keys():
        x, y = np.asarray(a.point_data[k]), np.asarray(b.point_data[k])
        assert x.dtype == y.dtype and np.array_equal(x, y), k
    for k in a.cell_data.keys():
        x, y = np.asarray(a.cell_data[k]), np.asarray(b.cell_data[k])
        assert x.dtype == y.dtype and np.array_equal(x, y), k


def test_normais_iguais_ao_compute_normals(tmp_path):
    sap = MG.portico_misto()
    j = _janela(tmp_path, sap)
    r = np.random.default_rng(9)
    for combo in j.proj.combos[:4]:
        g = j.proj.geometria(combo)
        for pts in (g["pontos"], g["pontos"] + r.normal(0, 25, g["pontos"].shape)):
            for _ in range(2):                               # 2ª vez: geometria guardada, outro resultado
                esc = r.normal(size=len(g["elementos"]))
                sol = GraficoMixin.solidos_deformados(j, combo, pts, esc)
                antes = np.asarray(sol.point_data["resultado"]).copy()
                _iguais(SB.com_normais(j, sol), sol.compute_normals(**SB.NORMAIS))
                assert np.array_equal(np.asarray(sol.point_data["resultado"]), antes)   # o sólido não muda


def test_normais_guardadas_nao_mudam_quando_o_desenho_mexe_na_copia(tmp_path):
    sap = MP.gerar("predio", {"vaos_x": 2, "vaos_y": 1, "pavimentos": 2, "contraventamento": True})
    j = _janela(tmp_path, sap)
    c = j.proj.combos[0]
    g = j.proj.geometria(c)
    a = SB.com_normais(j, GraficoMixin.solidos_deformados(j, c, g["pontos"], np.ones(len(g["elementos"]))))
    a.point_data["M3"] = a.point_data["resultado"]                  # como o _desenhar faz com o título
    a.point_data["resultado"][:] = -7.0
    sol = GraficoMixin.solidos_deformados(j, c, g["pontos"], np.arange(len(g["elementos"]), dtype=float))
    _iguais(SB.com_normais(j, sol), sol.compute_normals(**SB.NORMAIS))


def test_malhas_de_mesmo_conteudo_montam_uma_vez(tmp_path, monkeypatch):
    sap = MG.andaime_grande(2, 1, 2, n_combos=3)
    j = _janela(tmp_path, sap)
    combos = j.proj.combos[:3]
    assert len({id(j.proj.mapa(c)) for c in combos}) == 3            # um mapa por combinação, mesma malha
    n = []
    orig = SB._montar
    monkeypatch.setattr(SB, "_montar", lambda *a: n.append(1) or orig(*a))
    g = j.proj.geometria(combos[0])
    esc = np.arange(len(g["elementos"]), dtype=float)
    sols = [GraficoMixin.solidos_deformados(j, c, j.proj.geometria(c)["pontos"], esc) for c in combos * 2]
    assert len(n) == 1
    for s in sols[1:]:
        _iguais(s, sols[0])
    # nó movido: outra malha (mesmos cortes), trechos montados de novo e iguais aos de uma janela nova
    f = next(iter(sap.barras))
    sap.juntas[sap.barras[f]["j"]] = sap.juntas[sap.barras[f]["j"]] + np.array([0.0, 0.0, 300.0])
    j.proj.atualizar()
    c = j.proj.combos[0]
    pts = j.proj.geometria(c)["pontos"]
    esc = np.arange(len(j.proj.geometria(c)["elementos"]), dtype=float)
    a = GraficoMixin.solidos_deformados(j, c, pts, esc)
    assert len(n) == 2
    _iguais(a, GraficoMixin.solidos_deformados(SimpleNamespace(proj=j.proj), c, pts, esc))


def test_normais_de_solido_sem_origem_e_estado_da_tela_sem_os_guardados(tmp_path):
    from interface.janela.cache_figuras import VOLATEIS
    sap = MG.portico_misto()
    j = _janela(tmp_path, sap)
    c = j.proj.combos[0]
    g = j.proj.geometria(c)
    esc = np.arange(len(g["elementos"]), dtype=float)
    GraficoMixin.solidos_deformados(j, c, g["pontos"], esc)
    b = SB.base(j, c)
    for D in (np.zeros_like(g["pontos"]), np.full_like(g["pontos"], 3.0)):   # sólido feito fora: pelos pontos
        sol = SB.deformados(b, D, esc * 2)
        _iguais(SB.com_normais(j, sol), sol.compute_normals(**SB.NORMAIS))
    assert {"_solidos_base", "_solidos_conteudo", "_solidos_normais", "_solido_origem"} <= VOLATEIS
