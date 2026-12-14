"""Mouse na figura de utilização (editor): arrastar textos (valores das barras, títulos, nota), duplo clique para
editar o texto, botão direito para ocultar o valor ou voltar à posição automática, roda para zoom na vista e arrastar o
fundo da vista para mover. Tudo vai para o dicionário de opções (nucleo.figura_razao.OPCOES); o editor refaz a figura.
"""
from __future__ import annotations

from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QInputDialog, QMenu

ZOOM = 1.2


def tipo_texto(gid: str | None) -> str | None:
    """'valor' (v0:b12, v0:p1_2), 'titulo_vista' (v0:titulo), 'figura' (titulo, nota) ou None."""
    if not gid:
        return None
    if gid in ("titulo", "nota"):
        return "figura"
    if gid.endswith(":titulo"):
        return "titulo_vista"
    if ":" in gid and gid.split(":", 1)[1][:1] in ("b", "p"):
        return "valor"
    return None


def transformacao(artista):
    """Coordenadas em que a posição do texto é guardada: dados (valor), eixos (título da vista), figura (título/nota)."""
    t = tipo_texto(artista.get_gid())
    if t == "valor":
        return artista.axes.transData
    if t == "titulo_vista":
        return artista.axes.transAxes
    return artista.figure.transFigure


def posicao(artista):
    """Posição atual do texto (para Annotation, a do texto, não a da ponta da chamada)."""
    return tuple(getattr(artista, "xyann", None) or artista.get_position())


class MouseFigura:
    """Liga os eventos do canvas. editor: precisa de .op (opções), .mudou(guardar=True) e .figura (Figure)."""

    def __init__(self, editor, canvas):
        self.ed, self.cv = editor, canvas
        self.arrasto = None              # (artista, transformação inversa, deslocamento)
        self.panorama = None             # (eixos, inversa, ponto inicial, xlim, ylim)
        for ev, f in (("button_press_event", self.apertou), ("motion_notify_event", self.moveu),
                      ("button_release_event", self.soltou), ("scroll_event", self.rodou)):
            canvas.mpl_connect(ev, f)

    # ---- o que está embaixo do mouse ----
    def texto_em(self, ev):
        for t in reversed(self.ed.figura.findobj(lambda a: tipo_texto(getattr(a, "get_gid", lambda: None)()))):
            try:
                if t.get_visible() and t.contains(ev)[0]:
                    return t
            except (AttributeError, ValueError):
                continue
        return None

    @staticmethod
    def vista_em(ev):
        ax = ev.inaxes
        return ax if ax is not None and (ax.get_gid() or "").startswith("v") else None

    # ---- eventos ----
    def apertou(self, ev):
        t = self.texto_em(ev)
        if ev.button == 1 and ev.dblclick and t is not None:
            self.editar_texto(t)
        elif ev.button == 3 and t is not None:
            self.menu_texto(t)
        elif ev.button == 1 and t is not None:
            inv = transformacao(t).inverted()
            p = inv.transform((ev.x, ev.y))
            x, y = posicao(t)
            self.arrasto = (t, inv, (x - p[0], y - p[1]))
        elif ev.button in (1, 2) and self.vista_em(ev) is not None:
            ax = self.vista_em(ev)
            self.panorama = (ax, ax.transData.inverted().frozen(), (ev.x, ev.y), ax.get_xlim(), ax.get_ylim())

    def moveu(self, ev):
        if self.arrasto:
            t, inv, (dx, dy) = self.arrasto
            p = inv.transform((ev.x, ev.y))
            t.set_position((p[0] + dx, p[1] + dy))
            self.cv.draw_idle()
        elif self.panorama:
            ax, inv, p0, xl, yl = self.panorama
            a, b = inv.transform(p0), inv.transform((ev.x, ev.y))
            ax.set_xlim(xl[0] - (b[0] - a[0]), xl[1] - (b[0] - a[0]))
            ax.set_ylim(yl[0] - (b[1] - a[1]), yl[1] - (b[1] - a[1]))
            self.cv.draw_idle()

    def soltou(self, ev):
        if self.arrasto:
            t = self.arrasto[0]
            self.arrasto = None
            self.ed.guardar()
            self.ed.op["posicoes"][t.get_gid()] = [float(v) for v in posicao(t)]
            self.ed.mudou()
        elif self.panorama:
            ax = self.panorama[0]
            self.panorama = None
            self.ed.guardar()
            self.guardar_limites(ax)
            self.ed.mudou()

    def rodou(self, ev):
        ax = self.vista_em(ev)
        if ax is None or ev.xdata is None:
            return
        f = 1 / ZOOM if ev.button == "up" else ZOOM
        x, y = ev.xdata, ev.ydata
        xl, yl = ax.get_xlim(), ax.get_ylim()
        self.ed.guardar()
        ax.set_xlim(x - (x - xl[0]) * f, x + (xl[1] - x) * f)
        ax.set_ylim(y - (y - yl[0]) * f, y + (yl[1] - y) * f)
        self.guardar_limites(ax)
        self.ed.mudou()

    def guardar_limites(self, ax):
        self.ed.op["limites"][ax.get_gid()] = [*map(float, ax.get_xlim()), *map(float, ax.get_ylim())]

    # ---- textos ----
    def editar_texto(self, t):
        novo, ok = QInputDialog.getText(self.cv, "Texto da figura", "Texto", text=t.get_text())
        if ok:
            self.ed.guardar()
            gid = t.get_gid()
            if gid == "titulo":
                self.ed.op["titulo"] = novo.strip()
            else:
                self.ed.op["textos"][gid] = novo
            self.ed.mudou()

    def menu_texto(self, t):
        gid = t.get_gid()
        m = QMenu(self.cv)
        a_edit = m.addAction("Editar texto…")
        a_pos = m.addAction("Voltar à posição automática")
        a_pos.setEnabled(gid in self.ed.op["posicoes"])
        a_txt = m.addAction("Voltar ao texto original")
        a_txt.setEnabled(gid in self.ed.op["textos"])
        a_oc = m.addAction("Ocultar este valor") if tipo_texto(gid) == "valor" else None
        r = m.exec(QCursor.pos())
        if r is None:
            return
        if r is a_edit:
            self.editar_texto(t)
            return
        self.ed.guardar()
        if r is a_pos:
            self.ed.op["posicoes"].pop(gid, None)
        elif r is a_txt:
            self.ed.op["textos"].pop(gid, None)
        elif r is a_oc:
            self.ed.op["ocultos"].append(gid)
        self.ed.mudou()
