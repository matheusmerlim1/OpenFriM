"""Plotter.clear() do pyvista sem tirar os atores um a um (tempo r50, 27/dez).

plotter_lote.zerar limpa o plotter do lote ao fim de cada figura do relatório (210 figuras no andaime). O
Renderer.clear_actors do pyvista chama remove_actor para cada ator (~11 µs: decorador de argumentos, busca dos
mapeadores das barras de cores, update_bounds_axes e Modified a cada um) e no fim o próprio clear já tira todas
as props de uma vez (RemoveAllViewProps) e o Plotter.clear zera as barras de cores (scalar_bars.clear). Sobra do
trabalho por ator só o rótulo guardado (_labels, pela chave do endereço). Aqui: os rótulos saem pela mesma
chave e o resto é o mesmo clear do pyvista. Com gráficos (charts), caixa envolvente ou eixos cúbicos (que o
update_bounds_axes refaz) vale o clear original."""
from __future__ import annotations

from pyvista.plotting.renderer import MAX_N_COLOR_BARS


def _renderizadores(pl) -> list:
    rs = pl.renderers
    return [*rs, rs._shadow_renderer]


def _simples(r) -> bool:
    return (r is not None and r._actors is not None and r._charts is None and r._box_object is None
            and r.bounding_box_actor is None and r.cube_axes_actor is None)


def limpar(pl) -> None:
    """O mesmo estado que pl.clear() deixa (atores, luzes, rótulos, barras de cores, fundo, mesh/mapper)."""
    rens = _renderizadores(pl)
    if not all(_simples(r) for r in rens):
        pl.clear()
        return
    for r in rens:
        props = r.GetViewProps()
        if props.GetNumberOfItems() and r._labels:
            for i in range(props.GetNumberOfItems()):
                r._labels.pop(props.GetItemAsObject(i).GetAddressAsString(""), None)
        r.remove_all_lights()
        r.RemoveAllViewProps()
        r.Modified()
        r._scalar_bar_slots = set(range(MAX_N_COLOR_BARS))
        r._scalar_bar_slot_lookup = {}
    pl.renderers.clear_background_renderers()
    pl.scalar_bars.clear()
    pl.mesh = None
    pl.mapper = None
