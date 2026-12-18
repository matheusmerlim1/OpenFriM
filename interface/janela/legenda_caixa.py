"""Legendas de caixa da vista (cor por perfil/material, faixas da razão) arrastáveis com o mouse.

A caixa é o vtkLegendBoxActor do pyvista (add_legend); por cima vai um vtkBorderWidget: clicar dentro da legenda e
arrastar move a caixa, e a posição solta fica salva em cfg "grafico/<chave>_pos" (fração da vista, canto inferior
esquerdo). Imagens geradas e vistas fora da tela só desenham a caixa, na posição salva.
"""
from __future__ import annotations

CHAVES = ("legenda_secoes", "legenda_razao")


def posicao(cfg, chave: str):
    """(x, y) salvo para a legenda `chave`, ou None (posição padrão do pyvista)."""
    try:
        x, y = (float(t) for t in str(cfg.value(f"grafico/{chave}_pos", "")).split(";"))
    except ValueError:
        return None
    return (x, y) if 0.0 <= x <= 0.98 and 0.0 <= y <= 0.98 else None


def guardar(cfg, chave: str, x: float, y: float) -> None:
    """Grava a posição (limitada à vista) da legenda `chave`."""
    x, y = min(max(x, 0.0), 0.95), min(max(y, 0.0), 0.95)
    cfg.setValue(f"grafico/{chave}_pos", f"{x:.4f};{y:.4f}")


def esquecer(cfg) -> None:
    """Volta todas as legendas de caixa para a posição padrão."""
    for chave in CHAVES:
        cfg.remove(f"grafico/{chave}_pos")


def soltar(jan) -> None:
    """Desliga os widgets de arrasto (antes de redesenhar a vista)."""
    for w in (getattr(jan, "_w_caixas", None) or {}).values():
        try:
            w.Off()
        except Exception:  # noqa: BLE001 — só visual
            pass
    jan._w_caixas = {}


def legenda_caixa(jan, pl, entradas, face: str, tam, chave: str, interactor=None):
    """Desenha a legenda de caixa e, na vista principal com mouse, a deixa arrastável. Devolve o ator (ou None)."""
    leg = pl.add_legend(entradas, bcolor="white", face=face, size=tam, loc="lower right")
    if leg is None:
        return None
    pos = posicao(jan.cfg, chave)
    if pos:
        leg.SetPosition(*pos)
    if pl is not getattr(jan, "vista", None):
        return leg
    if interactor is None:
        iren = getattr(pl, "iren", None)
        interactor = getattr(iren, "interactor", None) if iren is not None else None
    if interactor is None:                                   # vista fora da tela (testes, imagens): sem mouse
        return leg
    from vtkmodules.vtkInteractionWidgets import vtkBorderRepresentation, vtkBorderWidget   # não 'import vtk'
    w = vtkBorderWidget()
    w.SetInteractor(interactor)
    w.SetCurrentRenderer(pl.renderer)
    rep = vtkBorderRepresentation()
    w.SetRepresentation(rep)
    rep.SetPosition(*leg.GetPosition())
    rep.SetPosition2(*leg.GetPosition2())
    rep.SetShowBorderToActive()                              # contorno só com o mouse em cima (como o SW)
    w.SelectableOff()                                        # clicar dentro = mover
    w.SetResizable(False)

    def mexeu(*_):
        leg.SetPosition(*rep.GetPosition())
        pl.render()

    def soltou(*_):
        x, y = rep.GetPosition()
        leg.SetPosition(x, y)
        guardar(jan.cfg, chave, x, y)

    w.AddObserver("InteractionEvent", mexeu)
    w.AddObserver("EndInteractionEvent", soltou)
    w.On()
    if not isinstance(getattr(jan, "_w_caixas", None), dict):
        jan._w_caixas = {}
    jan._w_caixas[chave] = w
    return leg
