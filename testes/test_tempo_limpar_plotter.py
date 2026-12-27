"""Tempo r50: plotter_lote.zerar limpa o plotter do lote com limpar_plotter.limpar em vez do pl.clear() do pyvista
(que tira os atores um a um: ~11 µs cada, ~8 500 atores nas 210 figuras do relatório do andaime). O estado depois é o
mesmo do clear e as figuras do relatório saem iguais byte a byte."""
import time

import numpy as np
import pyvista as pv

from interface.janela import limpar_plotter as LP
from interface.janela import plotter_lote as PL
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def _cena(pl, n=40):
    for k in range(n):
        pl.add_mesh(pv.Sphere(center=(k, 0, 0)), name=f"s{k}")
    pl.add_mesh(pv.Cube(), scalars=np.arange(6.0), show_scalar_bar=True, name="cubo")
    pl.add_point_labels(np.array([[0.0, 0, 0]]), ["a"], name="rot")
    pl.add_text("título", name="txt")
    pl.add_legend([("x", "red")])
    pl.add_light(pv.Light())


def _estado(pl):
    out = []
    for r in LP._renderizadores(pl):
        out.append((r.GetViewProps().GetNumberOfItems(), r.GetLights().GetNumberOfItems(), dict(r._labels),
                    sorted(r._scalar_bar_slots), dict(r._scalar_bar_slot_lookup), r._legend is None))
    sb = pl.scalar_bars
    out.append((sb._scalar_bar_ranges, sb._scalar_bar_mappers, sb._scalar_bar_actors, sb._scalar_bar_widgets,
                pl.mesh, pl.mapper, len(pl.renderers._background_renderers or [])))
    return out


def test_mesmo_estado_que_o_clear(app):  # noqa: F811
    estados = []
    for f in (lambda p: p.clear(), LP.limpar):
        pl = pv.Plotter(off_screen=True)
        _cena(pl)
        f(pl)
        estados.append(repr(_estado(pl)))
        pl.close()
    assert estados[0] == estados[1]


def test_com_eixos_cubicos_usa_o_clear(app, monkeypatch):  # noqa: F811
    pl = pv.Plotter(off_screen=True)
    _cena(pl, 2)
    pl.show_bounds()
    chamou = []
    orig = pv.Plotter.clear
    monkeypatch.setattr(pv.Plotter, "clear", lambda self: (chamou.append(1), orig(self))[1])
    LP.limpar(pl)
    assert chamou and pl.renderer.GetViewProps().GetNumberOfItems() == 0
    pl.close()


def test_mais_rapido(app):  # noqa: F811
    pl = pv.Plotter(off_screen=True)
    t = {"novo": [], "antes": []}
    for _ in range(5):                                   # intercalados; vale o mínimo de cada (só a limpeza)
        for nome, f in (("antes", lambda: pl.clear()), ("novo", lambda: LP.limpar(pl))):
            _cena(pl)
            t0 = time.perf_counter()
            f()
            t[nome].append(time.perf_counter() - t0)
    pl.close()
    assert min(t["novo"]) < 0.85 * min(t["antes"]), t      # o RemoveAllViewProps (~0,9 ms) fica nos dois


def _figuras(j, pasta, vistas, combo):
    pasta.mkdir(parents=True, exist_ok=True)
    out = []
    with PL.lote(j):
        for k, v in enumerate(vistas * 2):
            a = pasta / f"f{k}.png"
            j.imagem_analise(str(a), combo, v, camera="iso", marcar={"perfis": True})
            out.append(a)
        from interface.janela import captura as CA
        CA.terminar()
    return [a.read_bytes() for a in out]


def test_figuras_iguais(j, tmp_path, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    combo = list(j.combos_rodados())[0]
    vistas = ["Modelo (seções)", "Cargas", "Deformada", "Esforço M3", "Tensão de von Mises"]
    novas = _figuras(j, tmp_path / "novo", vistas, combo)
    monkeypatch.setattr(LP, "limpar", lambda pl: pl.clear())        # o de antes
    antes = _figuras(j, tmp_path / "antes", vistas, combo)
    assert len(novas) == 10 and antes == novas
