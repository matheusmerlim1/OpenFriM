"""Rodada 11 de tempo (23/dez): setas_area.limpar lê pl.actors uma vez (o pyvista monta o dicionário de todos os
atores a cada acesso; eram 32 por chamada, em toda figura). Tira as mesmas setas e deixa o resto."""
import pyvista as pv

from interface.janela import setas_area as SA


class _Contador(pv.Plotter):
    acessos = 0

    @property
    def actors(self):
        type(self).acessos += 1
        return super().actors


def test_limpar_le_os_atores_uma_vez():
    pl = _Contador(off_screen=True)
    for i in (0, 3, 15):
        pl.add_mesh(pv.Sphere(), name=f"setas_area_{i}")
        pl.add_mesh(pv.Sphere(), name=f"setas_area_hastes_{i}")
    pl.add_mesh(pv.Sphere(), name="outro")
    pl.add_mesh(pv.Sphere(), name="setas_area_16")                    # fora das n = 16
    _Contador.acessos = 0
    SA.limpar(pl)
    assert _Contador.acessos == 1
    assert sorted(pl.actors) == ["outro", "setas_area_16"]
    pl.close()
