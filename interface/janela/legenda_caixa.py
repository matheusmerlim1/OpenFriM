"""Legendas de caixa da vista (cor por perfil/material, faixas da razão) arrastáveis com o mouse.

A caixa é o vtkLegendBoxActor do pyvista (add_legend); por cima vai um vtkBorderWidget: clicar dentro da legenda e
arrastar move a caixa, e a posição solta fica salva em cfg "grafico/<chave>_pos" (fração da vista, canto inferior
esquerdo). Imagens geradas e vistas fora da tela só desenham a caixa, na posição salva.

Contraste (UX A10, 25/dez): o texto de cada entrada saía na cor da entrada (amarelo sobre branco 1,35:1, azul-claro
2,31:1) e a caixa era branca também no tema escuro. Agora a cor fica só no símbolo (escalares do símbolo) e o texto
e o fundo seguem o fundo da vista (texto/rotulo_fundo do tema claro ou escuro de interface.tema: vista, print da
janela e figuras exportadas acertam sozinhos).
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


def _fundo_escuro(pl) -> bool:
    try:
        r, g, b = pl.renderer.GetBackground()
    except Exception:  # noqa: BLE001 — sem renderer: claro
        return False
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.4


_FACES: dict = {}


def _face(face):
    """make_legend_face(face) — Tempo r60: a de um nome guardada (~2 ms cada: retângulo, transformações) e copiada
    (a mesma geometria); a cada desenho eram 5 na legenda da razão."""
    from pyvista.plotting.renderer import make_legend_face
    if not isinstance(face, str):
        return make_legend_face(face)
    if face not in _FACES:
        _FACES[face] = make_legend_face(face)
    return _FACES[face]


def cor_so_no_simbolo(leg, entradas, face: str, texto) -> None:
    """Símbolo com a cor da entrada (escalares RGB) e texto na cor do tema, legível em qualquer cor de entrada."""
    import numpy as np
    from pyvista import Color
    for i, (_, cor) in enumerate(entradas):
        simb = _face(face).copy()
        simb.point_data["cor"] = np.tile(np.array(Color(cor).int_rgb, dtype=np.uint8), (simb.n_points, 1))
        simb.point_data.active_scalars_name = "cor"
        leg.SetEntrySymbol(i, simb)
        leg.SetEntryColor(i, -1.0, -1.0, -1.0)             # cor negativa: o texto usa a propriedade de texto
    leg.ScalarVisibilityOn()
    leg.GetEntryTextProperty().SetColor(*Color(texto).float_rgb)


def legenda_caixa(jan, pl, entradas, face: str, tam, chave: str, interactor=None):
    """Desenha a legenda de caixa e, na vista principal com mouse, a deixa arrastável. Devolve o ator (ou None)."""
    from interface import tema as T
    cores = T.cores("escuro" if _fundo_escuro(pl) else "claro")
    leg = pl.add_legend(entradas, bcolor=cores["rotulo_fundo"], face=face, size=tam, loc="lower right")
    if leg is None:
        return None
    cor_so_no_simbolo(leg, entradas, face, cores["texto"])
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
