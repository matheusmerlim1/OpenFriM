"""Navegação e atalhos no estilo do SOLIDWORKS.

Mouse (vista 3D):  botão do meio = girar (em torno do perfil/chapa sob o cursor — interface/giro_pivo.py) · Ctrl + meio = mover (pan) · Shift + meio = zoom · roda = zoom ·
                   esquerdo = selecionar/desenhar (fora do esboço também gira, como antes) · duplo clique = fim da linha.
Teclado (com o foco na vista): setas = girar 15° (Shift: 90°) · Ctrl + setas = mover · Alt + ←/→ = rolar ·
                   F = enquadrar · Z / Shift+Z = afastar / aproximar · Espaço = menu de orientação.
Vistas: Ctrl+1 frontal · Ctrl+2 posterior · Ctrl+3 esquerda · Ctrl+4 direita · Ctrl+5 superior · Ctrl+6 inferior ·
        Ctrl+7 isométrica · Ctrl+8 normal a (plano do esboço).
Esboço: S esboço · L linha · R retângulo · D cota inteligente · Esc termina a linha / tira a seleção / volta ao
        Selecionar · botão direito ou duplo clique termina a linha · Del apaga · Enter insere o valor digitado ·
        Ctrl+Z desfazer · Ctrl+Y refazer.
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QMenu

# Z para cima (como o template do projeto): frontal olha de -Y, superior olha de +Z
VISTAS = {  # nome: (direção da câmera ao alvo, para cima)
    "Frontal": ((0, 1, 0), (0, 0, 1)), "Posterior": ((0, -1, 0), (0, 0, 1)),
    "Esquerda": ((1, 0, 0), (0, 0, 1)), "Direita": ((-1, 0, 0), (0, 0, 1)),
    "Superior": ((0, 0, -1), (0, 1, 0)), "Inferior": ((0, 0, 1), (0, -1, 0)),
    "Isométrica": ((-1, 1, -1), (0, 0, 1)),
}
TECLA_VISTA = {Qt.Key_1: "Frontal", Qt.Key_2: "Posterior", Qt.Key_3: "Esquerda", Qt.Key_4: "Direita",
               Qt.Key_5: "Superior", Qt.Key_6: "Inferior", Qt.Key_7: "Isométrica", Qt.Key_8: "Normal a"}

ATALHOS = [
    ("Mouse", "Botão do meio", "Girar a vista (em torno do perfil ou chapa sob o cursor)"), ("Mouse", "Ctrl + botão do meio", "Mover a vista (pan)"),
    ("Mouse", "Shift + botão do meio", "Zoom"), ("Mouse", "Roda", "Zoom"),
    ("Mouse", "Duplo clique / botão direito", "Terminar a linha"),
    ("Vista", "Setas / Shift + setas", "Girar 15° / 90°"), ("Vista", "Ctrl + setas", "Mover a vista"),
    ("Vista", "Alt + ← / →", "Rolar"), ("Vista", "F", "Enquadrar tudo"), ("Vista", "Z / Shift + Z", "Afastar / aproximar"),
    ("Vista", "Espaço", "Menu de orientação"), ("Vista", "Ctrl+1 … Ctrl+6", "Frontal, posterior, esquerda, direita, "
                                                                         "superior, inferior"),
    ("Vista", "Ctrl+7", "Isométrica"), ("Vista", "Ctrl+8", "Normal a (plano do esboço)"),
    ("Esboço", "S", "Entrar / sair do esboço"), ("Esboço", "L", "Linha"), ("Esboço", "R", "Retângulo"),
    ("Esboço", "D", "Cota inteligente"), ("Esboço", "Esc", "Termina a linha · tira a seleção · volta ao Selecionar"),
    ("Esboço", "Delete", "Apagar as linhas selecionadas"), ("Esboço", "Enter", "Inserir o valor digitado"),
    ("Esboço", "Arrastar uma ponta (Selecionar)", "Mover o ponto"),
    ("Edição", "Ctrl+Z / Ctrl+Y", "Desfazer / refazer (esboço e membro estrutural)"),
    ("Edição", "Ctrl+B", "Recarregar: aplica o painel aberto (✓/✗) no modelo sem fechar"),
    ("Arquivo", "Ctrl+N / Ctrl+O / Ctrl+S", "Novo / abrir / salvar"), ("Análise", "F5 / F6", "Analisar / verificar norma"),
]


def deslocamento_zoom(fp, P, fator) -> np.ndarray:
    """Quanto mover câmera e ponto focal para que, ao ampliar `fator` vezes em torno do centro, o ponto P (no plano
    focal) continue no mesmo lugar da tela: o centro anda (P − fp)·(1 − 1/fator) em direção a P."""
    return (np.asarray(P, float) - np.asarray(fp, float)) * (1.0 - 1.0 / fator)


class Navegacao:
    """Liga o mouse e o teclado da vista 3D da janela j ao estilo do SOLIDWORKS."""

    def __init__(self, j):
        self.j = j
        self.modo_meio = None
        it = j.vista.iren.interactor if j.vista.iren is not None else None
        if it is not None:
            self._tag_meio = it.AddObserver("MiddleButtonPressEvent", self._meio_aperta, 20.0)
            self._tag_meio_solta = it.AddObserver("MiddleButtonReleaseEvent", self._meio_solta, 20.0)
            self._tag_roda_f = it.AddObserver("MouseWheelForwardEvent", self._roda, 20.0)
            self._tag_roda_t = it.AddObserver("MouseWheelBackwardEvent", self._roda, 20.0)

    # ---- mouse ---------------------------------------------------------------------------------------------------
    def _estilo(self):
        return self.j.vista.iren.interactor.GetInteractorStyle()

    def _meio_aperta(self, obj, ev):
        obj.GetCommand(self._tag_meio).SetAbortFlag(1)          # o padrão do VTK no meio era mover
        st = self._estilo()
        x, y = obj.GetEventPosition()
        st.FindPokedRenderer(x, y)
        if obj.GetControlKey():
            self.modo_meio = "pan"
            st.StartPan()
        elif obj.GetShiftKey():
            self.modo_meio = "zoom"
            st.StartDolly()
        else:
            self.modo_meio = "girar"
            st.StartRotate()

    def _meio_solta(self, obj, ev):
        obj.GetCommand(self._tag_meio_solta).SetAbortFlag(1)
        st = self._estilo()
        {"pan": st.EndPan, "zoom": st.EndDolly, "girar": st.EndRotate}.get(self.modo_meio, lambda: None)()
        self.modo_meio = None

    PASSO_RODA = 1.2          # fator de zoom por "clique" da roda

    def _roda(self, obj, ev):
        """Roda do mouse: zoom no ponto sob o cursor (como no SW), não no centro da vista."""
        frente = ev == "MouseWheelForwardEvent"
        obj.GetCommand(self._tag_roda_f if frente else self._tag_roda_t).SetAbortFlag(1)
        x, y = obj.GetEventPosition()
        self.zoom_no_ponto(x, y, self.PASSO_RODA if frente else 1 / self.PASSO_RODA)

    def ponto_na_tela(self, x, y) -> np.ndarray:
        """Ponto do mundo sob o pixel (x, y) (VTK, y para cima), na profundidade do ponto focal."""
        ren = self.j.vista.renderer
        fp = self.j.vista.camera.focal_point
        ren.SetWorldPoint(*fp, 1.0)
        ren.WorldToDisplay()
        z = ren.GetDisplayPoint()[2]
        ren.SetDisplayPoint(float(x), float(y), z)
        ren.DisplayToWorld()
        w = ren.GetWorldPoint()
        return np.array(w[:3]) / (w[3] if w[3] else 1.0)

    def zoom_no_ponto(self, x, y, fator):
        """Aproxima (fator > 1) ou afasta mantendo fixo o ponto sob o cursor."""
        cam = self.j.vista.camera
        P = self.ponto_na_tela(x, y)
        fp, pos = np.array(cam.focal_point), np.array(cam.position)
        desl = deslocamento_zoom(fp, P, fator)
        cam.focal_point = tuple(fp + desl)
        cam.position = tuple(pos + desl)
        if cam.parallel_projection:
            cam.parallel_scale = cam.parallel_scale / fator
        else:
            cam.Dolly(fator)
        self.j.vista.renderer.ResetCameraClippingRange()
        self.j.vista.render()

    # ---- câmera --------------------------------------------------------------------------------------------------
    def vista(self, nome: str):
        j = self.j
        if nome == "Normal a":
            if j.esb.ativo:
                j.esb.normal_a()
            return
        d, up = (np.array(v, float) for v in VISTAS[nome])
        pl = j.vista
        fp = np.array(pl.camera.focal_point)
        dist = max(pl.camera.distance, 1.0)
        pl.camera.position = tuple(fp - d / np.linalg.norm(d) * dist)
        pl.camera.focal_point = tuple(fp)
        pl.camera.up = tuple(up)
        if nome == "Isométrica":
            pl.disable_parallel_projection()
        else:
            pl.enable_parallel_projection()
        self.enquadrar()

    def enquadrar(self):
        pl = self.j.vista
        P = list(self.j.proj.sap.juntas.values()) if self.j.proj else []
        if self.j.proj:
            from nucleo.esboco import pontos_do_esboco
            P += pontos_do_esboco(self.j.proj.sap)
        if P:
            P = np.array(P)
            folga = 0.08 * max(float(np.ptp(P, axis=0).max()), 1000.0)
            lo, hi = P.min(axis=0) - folga, P.max(axis=0) + folga
            pl.reset_camera(bounds=(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
        else:
            pl.reset_camera()
        pl.render()

    def girar(self, azimute=0.0, elevacao=0.0, rolar=0.0):
        cam = self.j.vista.camera
        if azimute:
            cam.Azimuth(azimute)
        if elevacao:
            cam.Elevation(elevacao)
            cam.OrthogonalizeViewUp()
        if rolar:
            cam.Roll(rolar)
        self.j.vista.reset_camera_clipping_range()
        self.j.vista.render()

    def mover(self, dx, dy):
        """Pan em fração da vista (dx, dy em -1..1)."""
        cam = self.j.vista.camera
        fp, pos = np.array(cam.focal_point), np.array(cam.position)
        frente = fp - pos
        frente /= np.linalg.norm(frente)
        up = np.array(cam.up)
        direita = np.cross(frente, up)
        meia = cam.parallel_scale if cam.parallel_projection else np.linalg.norm(fp - pos) * np.tan(
            np.radians(cam.view_angle / 2))
        desl = (direita * dx + up * dy) * meia
        cam.focal_point = tuple(fp + desl)
        cam.position = tuple(pos + desl)
        self.j.vista.render()

    def zoom(self, fator):
        self.j.vista.camera.zoom(fator)
        self.j.vista.render()

    def menu_orientacao(self):
        m = QMenu(self.j)
        for nome in list(VISTAS) + ["Normal a"]:
            m.addAction(nome, lambda n=nome: self.vista(n))
        m.addSeparator()
        m.addAction("Enquadrar (F)", self.enquadrar)
        m.popup(QCursor.pos())
        return m

    # ---- teclado (foco na vista 3D) ------------------------------------------------------------------------------
    def tecla(self, ev) -> bool:
        k, mod = ev.key(), ev.modifiers()
        ctrl, shift, alt = bool(mod & Qt.ControlModifier), bool(mod & Qt.ShiftModifier), bool(mod & Qt.AltModifier)
        if ctrl and k in TECLA_VISTA:
            self.vista(TECLA_VISTA[k])
            return True
        setas = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, 1), Qt.Key_Down: (0, -1)}
        if k in setas:
            sx, sy = setas[k]
            if alt and sx:
                self.girar(rolar=15 * sx)
            elif ctrl:
                self.mover(-0.1 * sx, -0.1 * sy)
            else:
                passo = 90 if shift else 15
                self.girar(azimute=-passo * sx, elevacao=-passo * sy)
            return True
        if not ctrl and not alt:
            if k == Qt.Key_F:
                self.enquadrar()
                return True
            if k == Qt.Key_Z:
                self.zoom(1.25 if shift else 0.8)
                return True
            if k == Qt.Key_Space:
                self.menu_orientacao()
                return True
        return False

    def filtro(self, obj, ev) -> bool:
        """Chamado pelo eventFilter da janela para eventos da vista 3D."""
        if ev.type() == QEvent.MouseButtonDblClick and ev.button() == Qt.LeftButton and self.j.esb.ativo:
            self.j.esb.fim_cadeia()
            return True
        if ev.type() == QEvent.KeyPress:
            return self.tecla(ev)
        return False
