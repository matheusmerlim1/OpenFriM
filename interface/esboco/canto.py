"""Canto de confirmação (✓ / ✗) sobre a vista, como no SOLIDWORKS."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

if TYPE_CHECKING:
    from interface.esboco.controle import ControleEsboco


class CantoConfirmacao(QObject):
    """Canto de confirmação do SOLIDWORKS: ✓ e ✗ grandes e esmaecidos desenhados na própria vista (sem caixa nem
    fundo), no canto superior direito; ficam fortes com o mouse em cima. Atores 2D do VTK ancorados no canto, então
    acompanham o tamanho da janela sozinhos."""
    TAM = 34          # px de cada ícone
    MARGEM = 18       # px da borda
    ESPACO = 14       # px entre os ícones
    OPACO = 0.45      # esmaecido (sem o mouse)

    def __init__(self, pai, esb: ControleEsboco):
        super().__init__(pai)
        self.esb = esb
        self.modo = None
        self.sob = None                # "ok" | "x" | None — ícone sob o mouse
        self._atores = {}

    # geometria (pixels, origem no canto superior direito da vista; y para cima como no VTK)
    def _centros(self) -> dict:
        t, mg, es = self.TAM, self.MARGEM, self.ESPACO
        cx_x = -mg - t / 2
        c = {"x": (cx_x, -mg - t / 2)}
        if self.modo in ("esboco", "membro", "plano_pm", "chapa", "canto_perfil", "soldagem"):
            c["ok"] = (cx_x - t - es, -mg - t / 2)
        return c

    def _tracos(self, nome) -> list:
        t = self.TAM / 2
        cx, cy = self._centros()[nome]
        if nome == "ok":
            P = [(-0.8, 0.05), (-0.3, -0.5), (0.85, 0.7)]
            return [[(cx + a * t, cy + b * t) for a, b in P]]
        return [[(cx - 0.7 * t, cy + 0.7 * t), (cx + 0.7 * t, cy - 0.7 * t)],
                [(cx - 0.7 * t, cy - 0.7 * t), (cx + 0.7 * t, cy + 0.7 * t)]]

    def dicas(self) -> dict:
        if self.modo == "esboco":
            return {"ok": "Sair do esboço (manter)", "x": "Descartar as alterações do esboço"}
        if self.modo == "membro":
            return {"ok": "OK — criar as barras", "x": "Cancelar"}
        if self.modo == "plano_pm":
            return {"ok": "OK — criar o plano", "x": "Cancelar o plano"}
        if self.modo == "chapa":
            return {"ok": "OK — criar a chapa", "x": "Cancelar"}
        if self.modo == "canto_perfil":
            return {"ok": "OK — gravar e sair do Tratamento de canto", "x": "Sair (descarta o canto aberto)"}
        if self.modo == "soldagem":
            return {"ok": "OK — aplicar", "x": "Cancelar"}
        return {"x": "Cancelar a escolha do plano"}

    def mostrar(self, modo):
        self.modo, self.sob = modo, None
        v = getattr(self.esb.j, "vista", None)
        if v is not None:
            if modo is None:
                for n in ("canto_ok", "canto_x", "canto_dica"):
                    v.remove_actor(n)
            else:
                self.desenhar(v)
            v.render()

    def isVisible(self) -> bool:           # compatibilidade com quem perguntava se o canto estava na tela
        return self.modo is not None

    def desenhar(self, pl):
        """Acrescenta os ícones à vista (chamado no fim de cada desenho)."""
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkCoordinate, vtkPolyDataMapper2D, vtkTextActor
        if self.modo is None:
            return
        cores = {"ok": (0.26, 0.63, 0.28), "x": (0.90, 0.30, 0.30)}
        for nome in self._centros():
            pts, linhas = [], []
            for tr in self._tracos(nome):
                linhas.append([len(tr)] + list(range(len(pts), len(pts) + len(tr))))
                pts += [(a, b, 0.0) for a, b in tr]
            pd = pv.PolyData(np.array(pts, float), lines=np.hstack(linhas))
            mp = vtkPolyDataMapper2D()
            mp.SetInputData(pd)
            at = vtkActor2D()
            at.SetMapper(mp)
            at.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
            at.GetPositionCoordinate().SetValue(1.0, 1.0)              # ancorado no canto superior direito
            pr = at.GetProperty()
            pr.SetColor(*cores[nome])
            pr.SetLineWidth(6 if nome == "ok" else 5)
            pr.SetOpacity(1.0 if self.sob == nome else self.OPACO)
            pl.add_actor(at, name=f"canto_{nome}", reset_camera=False, pickable=False)
            self._atores[nome] = at
        if self.sob is not None:
            tx = vtkTextActor()
            tx.SetInput(self.dicas()[self.sob])
            tp = tx.GetTextProperty()
            tp.SetFontSize(13)
            tp.SetColor(0.15, 0.2, 0.22)
            tp.SetJustificationToRight()
            tp.SetVerticalJustificationToTop()
            ref = vtkCoordinate()                                       # posição relativa ao canto superior direito
            ref.SetCoordinateSystemToNormalizedViewport()
            ref.SetValue(1.0, 1.0)
            c = tx.GetPositionCoordinate()
            c.SetCoordinateSystemToViewport()
            c.SetReferenceCoordinate(ref)
            c.SetValue(-self.MARGEM, -self.MARGEM - self.TAM - 8)
            pl.add_actor(tx, name="canto_dica", reset_camera=False, pickable=False)
        else:
            pl.remove_actor("canto_dica")

    def icone_em(self, x, y, tamanho) -> str | None:
        """Ícone sob o ponto (pixels do VTK, y para cima) numa vista de `tamanho` (w, h)."""
        if self.modo is None:
            return None
        w, h = tamanho
        r = self.TAM / 2 + 6
        for nome, (cx, cy) in self._centros().items():
            if abs(x - (w + cx)) <= r and abs(y - (h + cy)) <= r:
                return nome
        return None

    def _tamanho(self):
        return tuple(self.esb.j.vista.renderer.GetSize())

    def passar(self, x, y) -> bool:
        """Mouse andou: realça o ícone sob ele. True se está sobre um ícone."""
        nome = self.icone_em(x, y, self._tamanho())
        if nome != self.sob:
            self.sob = nome
            v = self.esb.j.vista
            self.desenhar(v)
            v.render()
        return nome is not None

    def clicar(self, x, y) -> bool:
        nome = self.icone_em(x, y, self._tamanho())
        if nome == "ok":
            self._ok()
        elif nome == "x":
            self._x()
        return nome is not None

    def _ok(self):
        if self.modo == "esboco":
            self.esb.sair(True)
        elif self.modo == "membro":
            self.esb.aplicar_membro()
        elif self.modo == "plano_pm":
            self.esb.aplicar_plano_pm()
        elif self.modo == "chapa":
            self.esb.aplicar_chapa()
        elif self.modo == "canto_perfil":
            self.esb.sair_canto(gravar_aberto=True)
        elif self.modo == "soldagem":
            self.esb.aplicar_solda() if self.esb.ferr_solda != "aparar" else self.esb.fechar_solda()

    def _x(self):
        if self.modo == "esboco":
            self.esb.sair(False)
        elif self.modo == "membro":
            self.esb.fechar_membro()
        elif self.modo == "plano_pm":
            self.esb.fechar_plano_pm()
        elif self.modo == "chapa":
            self.esb.fechar_chapa()
        elif self.modo == "canto_perfil":
            self.esb.sair_canto()
        elif self.modo == "soldagem":
            self.esb.fechar_solda()
        elif self.modo == "plano":
            self.esb.cancelar_escolha()
