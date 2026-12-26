"""Plotter das figuras de reserva entre relatórios (rodada 40 de tempo): no fim do lote o plotter livre fica na janela
(RESERVA_PLOTTER) em vez de fechar (~0,2 s) e o lote seguinte o usa (sem criar ~0,3 s nem o 1º desenho ~0,08 s);
reservar() cria e desenha um com o diálogo do relatório aberto; liberar() fecha. Sem RESERVA_PLOTTER, como antes.
As figuras saem iguais às de um plotter novo."""
import os

import numpy as np
import pytest
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pv = pytest.importorskip("pyvista")

from interface.janela import plotter_lote as PL  # noqa: E402
from testes.test_memoria_mc import portico  # noqa: E402
from testes.test_simulacoes import app, j  # noqa: E402,F401

A, B = (320, 200), (280, 160)


class _J:
    RESERVA_PLOTTER = True


class _SemReserva:
    pass


def _fig(pl):
    pl.clear()
    pl.set_background("white")
    pl.add_mesh(pv.Cube(), color="red")
    pl.camera_position = [(5, 4, 3), (0, 0, 0), (0, 0, 1)]
    return np.asarray(pl.screenshot(), int)


def _ref(tam):
    novo = pv.Plotter(off_screen=True, window_size=tam)
    r = _fig(novo)
    novo.close()
    return r


def _contar(monkeypatch) -> list:
    criados = []
    orig = pv.Plotter.__init__
    monkeypatch.setattr(pv.Plotter, "__init__", lambda self, *a, **k: (criados.append(1), orig(self, *a, **k))[1])
    return criados


def test_reserva_entre_lotes_sem_criar_nem_fechar(monkeypatch):
    criados = _contar(monkeypatch)
    jan = _J()
    with PL.lote(jan):
        a = PL.novo(jan, A)
        PL.devolver(jan, a)
    assert jan._plotters_lote is None and a.render_window is not None and jan._plotter_reserva[1][0] is a
    with PL.lote(jan):
        b = PL.novo(jan, B)                               # outro tamanho: a reserva muda de tamanho
        assert b is a and tuple(b.window_size) == B and not hasattr(jan, "_plotter_reserva")
        PL.devolver(jan, b)
    assert len(criados) == 1
    PL.liberar(jan)
    assert a.render_window is None and not hasattr(jan, "_plotter_reserva")
    PL.liberar(jan)                                       # sem reserva: nada


def test_sem_reserva_fecha_como_antes():
    jan = _SemReserva()
    with PL.lote(jan):
        a = PL.novo(jan, A)
        PL.devolver(jan, a)
    assert a.render_window is None and not hasattr(jan, "_plotter_reserva")
    PL.reservar(jan)
    assert not hasattr(jan, "_plotter_reserva")


def test_em_uso_no_fim_do_lote_fecha():
    jan = _J()
    with PL.lote(jan):
        a = PL.novo(jan, A)                               # não devolvido (erro no meio da figura)
    assert a.render_window is None and not hasattr(jan, "_plotter_reserva")


def test_figuras_da_reserva_iguais_as_de_um_novo(monkeypatch):
    ref_a, ref_b = _ref(A), _ref(B)
    criados = _contar(monkeypatch)
    jan = _J()
    PL.reservar(jan, A)                                   # como o diálogo do relatório: criado e já desenhado
    PL.reservar(jan, B)                                   # já há reserva: nada
    assert len(criados) == 1
    for _ in range(2):                                  # 2 relatórios
        with PL.lote(jan):
            for tam, ref in ((A, ref_a), (B, ref_b), (A, ref_a)):
                pl = PL.novo(jan, tam)
                assert np.array_equal(_fig(pl), ref)
                PL.devolver(jan, pl)
    assert len(criados) == 1
    PL.liberar(jan)


def test_janela_figuras_iguais_com_reserva(j, tmp_path, monkeypatch):
    """Na janela: figuras do 1º lote (plotter novo), do 2º (reserva) e depois de reservar() iguais byte a byte."""
    from interface.janela import cache_figuras as CF
    monkeypatch.setattr(CF, "usar", lambda *a, **k: False)     # desenhar sempre (não copiar a figura guardada)
    portico(j, "AISC 360-16")
    assert type(j).RESERVA_PLOTTER
    seq = [("apoios", "Modelo (seções)", dict(camera="iso", marcar={"apoios": True})),
           ("defo", "Deformada", dict(camera="iso", escala_def=0.0)),
           ("m3", "Esforço M3", dict(camera="xz", escala_def=0.0))]
    PL.liberar(j)
    for rodada in ("novo", "reserva"):
        with PL.lote(j):
            for nome, vista, kw in seq:
                j.imagem_analise(tmp_path / f"{rodada}_{nome}.png", "C1", vista, (800, 500), **kw)
        assert j._plotter_reserva is not None
    PL.liberar(j)
    PL.reservar(j)
    with PL.lote(j):
        for nome, vista, kw in seq:
            j.imagem_analise(tmp_path / f"dialogo_{nome}.png", "C1", vista, (800, 500), **kw)
    PL.liberar(j)
    for nome, _, _ in seq:
        a = np.asarray(Image.open(tmp_path / f"novo_{nome}.png"), int)
        for outro in ("reserva", "dialogo"):
            b = np.asarray(Image.open(tmp_path / f"{outro}_{nome}.png"), int)
            assert a.shape == b.shape and np.abs(a - b).max() <= 1, (nome, outro)   # ruído ±1 do renderizador
