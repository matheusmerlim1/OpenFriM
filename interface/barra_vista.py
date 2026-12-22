"""Barra de vista "heads-up" do SOLIDWORKS: ícones pequenos no alto, no centro da área gráfica, desenhados na própria
vista (atores 2D do VTK, sem caixa nem fundo) — Ajustar à tela, Ajustar à seleção, Isométrica, Superior, Frontal, Direita, Normal a.

A geometria (posição dos botões, qual botão está sob o mouse) é pura e testável sem janela; `desenhar(pl)` só
acrescenta os atores à vista."""
from __future__ import annotations

from nucleo.idioma import texto  # dicas da vista no idioma escolhido (português: o próprio texto)
import numpy as np

# (chave, dica, letra da vista — só referência; o ícone marca a face vista)
BOTOES = [
    ("ajustar", "Ajustar à tela (F)", ""),
    ("selecao", "Ajustar à seleção: centraliza o que foi clicado (sem nada, o modelo todo)", ""),
    ("iso", "Isométrica (Ctrl+7)", ""),
    ("xy", "Superior — Planta XY (Ctrl+5)", "S"),
    ("xz", "Frontal — Elevação XZ (Ctrl+1)", "F"),
    ("yz", "Direita — Elevação YZ (Ctrl+4)", "D"),
    ("esboco", "Normal a — de frente para o plano do esboço (Ctrl+8)", ""),
]
TAM = 22          # px de cada ícone
ESPACO = 8        # px entre ícones
TOPO = 6          # px da borda de cima
SEPARA = 10       # px a mais entre "Ajustar" e as vistas (separador do SW)
COR = (0.22, 0.25, 0.28)
COR_SOB = (0.10, 0.45, 0.85)


def cor_tema(janela) -> tuple:
    """Cor dos ícones: escura no tema claro, clara no escuro."""
    c = janela._cores() if hasattr(janela, "_cores") else None
    return COR if not c or c["texto"] == "black" else (0.85, 0.88, 0.9)


def botoes(com_esboco: bool = True) -> list:
    """"Normal a" só faz sentido no esboço (pedido 10/dez): fora dele o botão não aparece."""
    return [b for b in BOTOES if com_esboco or b[0] != "esboco"]


def centros(com_esboco: bool = True) -> dict:
    """Centro de cada botão em pixels relativos ao meio da borda de cima (y para cima, como no VTK)."""
    bs = botoes(com_esboco)
    n = len(bs)
    larg = n * TAM + (n - 1) * ESPACO + SEPARA
    x = -larg / 2 + TAM / 2
    out = {}
    for i, (ch, _, _) in enumerate(bs):
        out[ch] = (x, -TOPO - TAM / 2)
        x += TAM + ESPACO + (SEPARA if ch == "selecao" else 0)   # separador depois dos dois "Ajustar"
    return out


def botao_em(x, y, tamanho, com_esboco: bool = True) -> str | None:
    """Botão sob o ponto (pixels do VTK, y para cima) numa vista de `tamanho` (w, h)."""
    w, h = tamanho
    r = TAM / 2 + 2
    for ch, (cx, cy) in centros(com_esboco).items():
        if abs(x - (w / 2 + cx)) <= r and abs(y - (h + cy)) <= r:
            return ch
    return None


def tracos(ch, com_esboco: bool = True) -> list:
    """Linhas do ícone (listas de pontos em pixels relativos ao meio da borda de cima)."""
    cx, cy = centros(com_esboco)[ch]
    t = TAM / 2

    def P(lst):
        return [(cx + a * t, cy + b * t) for a, b in lst]

    if ch == "ajustar":                     # lupa com moldura (Zoom to Fit)
        ang = np.linspace(0, 2 * np.pi, 17)
        circ = [(-0.15 + 0.45 * np.cos(a), 0.15 + 0.45 * np.sin(a)) for a in ang]
        return [P(circ), P([(0.17, -0.17), (0.8, -0.8)]),
                P([(-0.9, 0.55), (-0.9, 0.9), (-0.55, 0.9)]), P([(0.55, 0.9), (0.9, 0.9), (0.9, 0.55)]),
                P([(-0.9, -0.55), (-0.9, -0.9), (-0.55, -0.9)])]
    if ch == "selecao":                     # moldura tracejada (cantos) com uma barra realçada no meio
        cantos = [P([(-0.9, 0.5), (-0.9, 0.9), (-0.5, 0.9)]), P([(0.5, 0.9), (0.9, 0.9), (0.9, 0.5)]),
                  P([(-0.9, -0.5), (-0.9, -0.9), (-0.5, -0.9)]), P([(0.5, -0.9), (0.9, -0.9), (0.9, -0.5)])]
        return cantos + [P([(-0.45, -0.45), (0.45, 0.45)]), P([(-0.35, -0.55), (0.55, 0.35)]),
                         P([(-0.55, -0.35), (0.35, 0.55)])]
    if ch == "esboco":                      # plano com a seta normal saindo dele
        return [P([(-0.85, -0.6), (0.35, -0.6), (0.85, 0.1), (-0.35, 0.1), (-0.85, -0.6)]),
                P([(0.0, -0.25), (0.0, 0.9)]), P([(-0.2, 0.6), (0.0, 0.9), (0.2, 0.6)])]
    # cubo isométrico; nas vistas ortogonais a face vista fica hachurada (como os cubos de vista do SW)
    a, b = 0.75, 0.42
    cubo = [P([(0, -0.95), (-a, -0.95 + b), (-a, 0.95 - b), (0, 0.95), (a, 0.95 - b), (a, -0.95 + b), (0, -0.95)]),
            P([(0, -0.95), (0, 0.95 - 2 * b)]), P([(-a, 0.95 - b), (0, 0.95 - 2 * b), (a, 0.95 - b)])]
    m = 0.95 - 2 * b                        # vértice do meio (frente)
    if ch == "xy":                          # face de cima
        for f in (0.33, 0.67):
            cubo.append(P([(a * f, m + b * f), (-a + a * f, 0.95 - b + b * f)]))   # paralelas à aresta esquerda
    elif ch == "xz":                        # face da esquerda (frente)
        for f in (0.33, 0.67):
            y0 = -0.95 + f * (m + 0.95)
            cubo.append(P([(0, y0), (-a, y0 + b)]))
    elif ch == "yz":                        # face da direita
        for f in (0.33, 0.67):
            y0 = -0.95 + f * (m + 0.95)
            cubo.append(P([(0, y0), (a, y0 + b)]))
    return cubo


class BarraVista:
    def __init__(self, j):
        self.j = j
        self.sob = None

    def _cor(self) -> tuple:
        return cor_tema(self.j)

    def _com_esboco(self) -> bool:
        esb = getattr(self.j, "esb", None)
        return bool(esb is not None and (esb.ativo or getattr(esb, "membro", False)))

    def desenhar(self, pl):
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D, vtkTextActor
        import pyvista as pv
        com = self._com_esboco()
        if not com:
            pl.remove_actor("hud_esboco")
        for ch, dica, letra in botoes(com):
            pts, linhas = [], []
            for tr in tracos(ch, com):
                linhas.append([len(tr)] + list(range(len(pts), len(pts) + len(tr))))
                pts += [(x, y, 0.0) for x, y in tr]
            pd = pv.PolyData(np.array(pts, float), lines=np.hstack(linhas))
            mp = vtkPolyDataMapper2D()
            mp.SetInputData(pd)
            at = vtkActor2D()
            at.SetMapper(mp)
            at.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
            at.GetPositionCoordinate().SetValue(0.5, 1.0)          # ancorado no meio da borda de cima
            pr = at.GetProperty()
            pr.SetColor(*(COR_SOB if self.sob == ch else self._cor()))
            pr.SetLineWidth(2.0 if self.sob == ch else 1.4)
            pl.add_actor(at, name=f"hud_{ch}", reset_camera=False, pickable=False)
        if self.sob is not None:
            tx = vtkTextActor()
            tx.SetInput(texto(dict((c, d) for c, d, _ in BOTOES)[self.sob]))
            tp = tx.GetTextProperty()
            tp.SetFontSize(12)
            tp.SetColor(*self._cor())
            escuro = sum(self._cor()) > 1.5                     # tema escuro: ícones claros
            tp.SetBackgroundColor(*((0.16, 0.17, 0.19) if escuro else (1.0, 1.0, 0.92)))
            tp.SetBackgroundOpacity(1.0)                          # dica legível por cima do título da vista
            tp.SetFrame(True)
            tp.SetFrameColor(*self._cor())
            tp.SetJustificationToCentered()
            tp.SetVerticalJustificationToTop()
            w, h = pl.renderer.GetSize()                   # posição absoluta: a dica só existe com o mouse em cima
            tx.SetDisplayPosition(int(w / 2 + centros(com)[self.sob][0]), int(h - TOPO - TAM - 6))
            pl.add_actor(tx, name="hud_dica", reset_camera=False, pickable=False)
        else:
            pl.remove_actor("hud_dica")

    def _tamanho(self):
        return tuple(self.j.vista.renderer.GetSize())

    def passar(self, x, y) -> bool:
        ch = botao_em(x, y, self._tamanho(), self._com_esboco())
        if ch != self.sob:
            self.sob = ch
            v = self.j.vista
            self.desenhar(v)
            v.render()
        return ch is not None

    def clicar(self, x, y) -> bool:
        ch = botao_em(x, y, self._tamanho(), self._com_esboco())
        if ch is None:
            return False
        if ch == "ajustar":
            self.j.enquadrar()
        elif ch == "selecao":
            enquadrar_selecao(self.j)
        else:
            self.j.camera(ch)
            self.j.desenhar()                    # atualiza o nome da vista embaixo à esquerda
        return True


def pontos_selecionados(j) -> list:
    """Pontos 3D do que está selecionado: barras clicadas/realçadas (vista, árvore, PropertyManager) e, no esboço,
    as linhas selecionadas. Vazio = nada selecionado."""
    if not getattr(j, "proj", None):
        return []
    m = j.proj.sap
    pts = [m.juntas[m.barras[f][e]] for f in (j.barras_realcadas() if hasattr(j, "barras_realcadas") else ())
           if f in m.barras for e in ("i", "j")]
    esb = getattr(j, "esb", None)
    if esb is not None and esb.ativo:
        pts += [esb.linhas[k][e] for k in esb.sel if k < len(esb.linhas) for e in ("a", "b")]
    return pts


def enquadrar_selecao(j):
    """Ajustar à seleção (pedido de 16/dez): a vista centraliza o que foi selecionado, sem mudar a direção; sem
    seleção, ajusta o modelo todo (como o Ajustar à tela)."""
    pts = pontos_selecionados(j)
    if not pts:
        return j.enquadrar()
    P = np.asarray(pts, float)
    lo, hi = P.min(axis=0), P.max(axis=0)
    folga = max(0.15 * float(np.linalg.norm(hi - lo)), 300.0)       # barra curta não vira um zoom absurdo
    pl = j.vista
    pl.reset_camera(bounds=(lo[0] - folga, hi[0] + folga, lo[1] - folga, hi[1] + folga, lo[2] - folga, hi[2] + folga))
    pl.render()
    return None
