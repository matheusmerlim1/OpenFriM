"""Imagens geradas (Print da janela, Imagem da vista, relatório/memória): as legendas de caixa (cor por perfil/material,
faixas da razão, padrões de carga) numa faixa à direita, fora do modelo.

Na tela a legenda é arrastável e pode ficar por cima do modelo; na imagem ela cobria barras (18/dez). Aqui a vista 3D
passa a ocupar só a parte da esquerda (viewport do renderer) e as legendas vão para um renderer próprio na faixa
da direita, empilhadas de cima para baixo. Se o modelo inteiro cabia na imagem e deixa de caber na parte que
sobrou, a câmera é reenquadrada (mesma direção de vista); um detalhe ampliado pelo usuário (modelo já cortado) fica
com o enquadramento dele."""
from __future__ import annotations

import itertools

MARGEM = 0.012                     # fração da largura da imagem em volta das legendas


def legendas(ren) -> list:
    """Legendas de caixa (vtkLegendBoxActor) visíveis no renderer."""
    from vtkmodules.vtkRenderingAnnotation import vtkLegendBoxActor   # não 'import vtk'
    props = ren.GetViewProps()
    props.InitTraversal()
    out = []
    for _ in range(props.GetNumberOfItems()):
        p = props.GetNextProp()
        if isinstance(p, vtkLegendBoxActor) and p.GetVisibility():
            out.append(p)
    return out


def caixa_modelo(ren) -> tuple[float, float, float, float] | None:
    """Retângulo (x0, y0, x1, y1), em pixels da imagem, que contém o modelo projetado (cantos da caixa 3D dos objetos
    visíveis); None sem nada visível."""
    b = ren.ComputeVisiblePropBounds()
    if b[0] > b[1]:
        return None
    xs, ys = [], []
    for x, y, z in itertools.product(b[0:2], b[2:4], b[4:6]):
        ren.SetWorldPoint(x, y, z, 1.0)
        ren.WorldToDisplay()
        px, py, _ = ren.GetDisplayPoint()
        xs.append(px)
        ys.append(py)
    return min(xs), min(ys), max(xs), max(ys)


def caixa_legenda(leg, ren) -> tuple[float, float, float, float]:
    """Retângulo (x0, y0, x1, y1) da legenda, em pixels da imagem."""
    x0, y0 = leg.GetPositionCoordinate().GetComputedDisplayValue(ren)
    x1, y1 = leg.GetPosition2Coordinate().GetComputedDisplayValue(ren)
    return float(x0), float(y0), float(x1), float(y1)


def _dentro(c, v) -> bool:
    return c is None or (c[0] >= v[0] - 1 and c[1] >= v[1] - 1 and c[2] <= v[2] + 1 and c[3] <= v[3] + 1)


def separar(pl) -> dict | None:
    """Põe as legendas de caixa do plotter (fora da tela, câmera já posta) numa faixa à direita e reenquadra o modelo
    se preciso. Devolve {"modelo": caixa do modelo, "legendas": [caixas], "faixa": x inicial} em pixels, ou None
    se não houver legenda."""
    from vtkmodules.vtkRenderingCore import vtkRenderer   # não 'import vtk'
    ren = pl.renderer
    legs = legendas(ren)
    if not legs:
        return None
    win = pl.ren_win
    W, H = win.GetSize()
    pl.render()
    cabia = _dentro(caixa_modelo(ren), (0, 0, W, H))
    larg = min(max(leg.GetPosition2()[0] for leg in legs) + 2 * MARGEM, 0.45)
    ren.SetViewport(0.0, 0.0, 1.0 - larg, 1.0)
    faixa = vtkRenderer()
    faixa.SetViewport(1.0 - larg, 0.0, 1.0, 1.0)
    faixa.SetBackground(ren.GetBackground())
    faixa.InteractiveOff()
    win.AddRenderer(faixa)
    topo = 1.0 - 2 * MARGEM
    for leg in legs:
        w, h = leg.GetPosition2()
        ren.RemoveViewProp(leg)
        h = min(h, max(topo - MARGEM, 0.05))
        leg.SetPosition(MARGEM / larg, topo - h)                # coordenadas da faixa (fração do viewport dela)
        leg.SetPosition2(w / larg, h)
        faixa.AddViewProp(leg)
        topo -= h + MARGEM
    pl._faixa_legendas = faixa                                    # vivo enquanto o plotter existir
    pl.render()
    vista = (0, 0, (1.0 - larg) * W, H)
    if cabia and not _dentro(caixa_modelo(ren), vista):
        ren.ResetCamera()                                         # mesma direção, modelo inteiro na parte livre
        pl.render()
    return {"modelo": caixa_modelo(ren), "legendas": [caixa_legenda(leg, faixa) for leg in legs],
            "faixa": (1.0 - larg) * W}
