"""Tempo r51: LookupTable.apply_cmap com a tabela de cada mapa guardada (interface/lut_rapida) — cada add_mesh aplica o
mapa do tema; ~1 060 vezes no relatório do andaime. A tabela, a opacidade e o colormap são os do pyvista; mais
rápido que o original."""
import numpy as np
import pyvista as pv

from interface import lut_rapida as LR
from testes.cronometro import mais_rapida


def _original(lut, mapa, n=256, inv=False):
    LR.instalar()
    return pv.LookupTable._apply_cmap_original(lut, mapa, n_values=n, flip=inv)


def test_tabela_igual_a_do_pyvista():
    LR.instalar()
    for mapa, n, inv in (("jet", 256, False), ("viridis", 256, False), ("turbo", 7, True), ("coolwarm", 33, False)):
        for _ in range(2):                                       # 1ª (calcula) e 2ª (guardada)
            a, b = pv.LookupTable(), pv.LookupTable()
            a.apply_cmap(mapa, n, inv)
            _original(b, mapa, n, inv)
            assert np.array_equal(a.values, b.values) and a.values.dtype == b.values.dtype
            assert a.n_values == b.n_values and a._values_manual is b._values_manual is False
            assert type(a._cmap) is type(b._cmap) and a._cmap.name == b._cmap.name


def test_opacidade_reaplicada_e_tabela_guardada_intacta():
    LR.instalar()
    a, b = pv.LookupTable(), pv.LookupTable()
    a.apply_opacity("linear")
    b.apply_opacity("linear")
    a.apply_cmap("jet", 64)
    _original(b, "jet", 64)
    assert np.array_equal(a.values, b.values)
    a.values[:] = a.values[::-1]                                 # como o flip_scalars do mapper (no lugar)
    c, d = pv.LookupTable(), pv.LookupTable()
    c.apply_cmap("jet", 64)
    _original(d, "jet", 64)
    assert np.array_equal(c.values, d.values)


def test_mapa_que_nao_e_nome_vai_pelo_original():
    LR.instalar()
    a, b = pv.LookupTable(), pv.LookupTable()
    a.apply_cmap(["red", "green", "blue"])
    _original(b, ["red", "green", "blue"])
    assert np.array_equal(a.values, b.values)


def test_figura_igual_com_e_sem():
    LR.instalar()

    def foto(trocar):
        orig = pv.LookupTable.apply_cmap
        if not trocar:
            pv.LookupTable.apply_cmap = pv.LookupTable._apply_cmap_original
        try:
            pl = pv.Plotter(off_screen=True, window_size=(200, 150))
            m = pv.Sphere()
            m["v"] = m.points[:, 2]
            pl.add_mesh(m, scalars="v", cmap="jet", n_colors=12)
            pl.add_mesh(pv.Cube(center=(2, 0, 0)), color="gray")
            img = pl.screenshot(return_img=True)
            pl.close()
            return img
        finally:
            pv.LookupTable.apply_cmap = orig
    assert np.array_equal(foto(True), foto(False))


def test_mais_rapida():
    LR.instalar()
    mais_rapida(lambda: [pv.LookupTable().apply_cmap("jet", 256) for _ in range(50)],
                lambda: [_original(pv.LookupTable(), "jet", 256) for _ in range(50)], fator=0.8)
