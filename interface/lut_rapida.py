"""Tabela de cores do pyvista feita uma vez por mapa (tempo r51, 27/dez).

Todo DataSetMapper novo (cada add_mesh) aplica o mapa de cores do tema (LookupTable.apply_cmap: busca o colormap do
matplotlib, avalia 256 cores e converte); com escalares, de novo com o mapa da escala. No relatório do andaime são
~1 060 chamadas, ~0,23 s na linha da tela. Aqui a tabela (uint8) de cada (mapa, nº de cores, invertida) é calculada
uma vez e copiada para cada LookupTable — os mesmos bytes, a mesma opacidade reaplicada e o mesmo colormap no
atributo `_cmap` (um objeto novo do matplotlib, como antes). Mapa que não é nome (lista, Colormap): o de sempre."""
from __future__ import annotations

_tabelas: dict = {}           # (mapa, n, invertida) → tabela uint8 (n, 4)


def instalar() -> None:
    """Troca LookupTable.apply_cmap pela versão com a tabela guardada (idempotente)."""
    from pyvista.plotting.lookup_table import LookupTable
    if getattr(LookupTable.apply_cmap, "_openfrim_lut", False):
        return
    original = LookupTable.apply_cmap

    def apply_cmap(self, cmap, n_values: int = 256, flip: bool = False):
        if not isinstance(cmap, str):
            return original(self, cmap, n_values=n_values, flip=flip)
        from pyvista.plotting.colors import get_cmap_safe
        cmap_obj = get_cmap_safe(cmap)
        k = (cmap, int(n_values), bool(flip))
        tab = _tabelas.get(k)
        if tab is None:                               # a conta do apply_cmap do pyvista (sem a opacidade)
            import numpy as np
            v = cmap_obj(np.linspace(0, 1, n_values)) * 255
            tab = _tabelas[k] = np.asarray(v[::-1] if flip else v).astype(np.uint8)
        self.values = tab.copy()                      # cópia: quem inverte a tabela no lugar não muda a guardada
        self._values_manual = False
        opacity, interpolate, kind = self._opacity_parm
        if opacity is not None:
            self.apply_opacity(opacity=opacity, interpolate=interpolate, kind=kind)
        self._cmap = cmap_obj
        return None

    apply_cmap._openfrim_lut = True
    apply_cmap.__doc__ = original.__doc__
    LookupTable.apply_cmap = apply_cmap
    LookupTable._apply_cmap_original = original
