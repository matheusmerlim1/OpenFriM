"""Perfil na tela: seletor do ponto de inserção desenhado na própria seção (clica no ponto — como o "Localizar
perfil" do Membro estrutural do SOLIDWORKS) e a malha 3D dos perfis (forma real, alinhada e girada)."""
from __future__ import annotations

import numpy as np
import pyvista as pv
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from nucleo import perfil_3d as P
from nucleo.modelador import NOME_INSERCAO

COR_PERFIL = "#b0bec5"


class SeletorInsercao(QWidget):
    """Seção do perfil escolhido com os 9 pontos da caixa + centroide. Clique escolhe; o ponto escolhido fica laranja
    (é por onde passa a linha do esboço). A rotação gira o desenho."""
    mudou = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(230, 230)                     # cabem as cotas
        self.secao: dict = {"Shape": "I/Wide Flange", "t3": 250, "t2": 150, "tf": 12, "tw": 8}
        self.cardinal = 10
        self.ang = 0.0
        self.setMouseTracking(True)
        self._sob = None
        self.setToolTip("Clique no ponto da seção por onde passa a linha do esboço")

    def definir(self, secao: dict | None = None, cardinal: int | None = None, ang: float | None = None):
        if secao:
            self.secao = secao
        if cardinal is not None:
            self.cardinal = int(cardinal)
        if ang is not None:
            self.ang = float(ang)
        self.update()

    def _geo(self):
        """Anéis e pontos de escolha na tela (já girados e escalados)."""
        rs = P.aneis(self.secao)
        todos = np.vstack(rs)
        w, h = (todos.max(axis=0) - todos.min(axis=0)) / 2
        pts = {k: np.array([f3 * w, f2 * h]) for k, (f3, f2) in P.CAIXA.items()}
        pts[10] = P.centroide_secao(rs)
        a = np.radians(self.ang)
        R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        raio = max(float(np.hypot(w, h)), 1e-9)
        esc = 0.32 * min(self.width(), self.height()) / raio      # margem para as cotas
        c = np.array([self.width() / 2, self.height() / 2])

        def tela(p):
            q = R @ np.asarray(p, float) * esc
            return QPointF(c[0] + q[0], c[1] - q[1])          # a2 para cima na tela
        return rs, pts, tela

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#fafafa"))
        rs, pts, tela = self._geo()
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        for r in rs:
            path.addPolygon(QPolygonF([tela(q) for q in r] + [tela(r[0])]))
        p.setPen(QPen(QColor("#455a64"), 1.5))
        p.setBrush(QColor("#cfd8dc"))
        p.drawPath(path)
        self._cotas(p, rs, tela)
        caixa = [tela(pts[k]) for k in (1, 3, 9, 7)]
        p.setPen(QPen(QColor("#90a4ae"), 1, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawPolygon(QPolygonF(caixa))
        for k, q in pts.items():
            t = tela(q)
            sel = k == self.cardinal or (k == 10 and self.cardinal == 11)
            cor = QColor("#ef6c00") if sel else (QColor("#1565c0") if k == self._sob else QColor("#607d8b"))
            p.setPen(QPen(cor, 1.5))
            p.setBrush(cor if sel else QColor("white"))
            r = 6.5 if sel else 4.5
            if k == 10:
                p.drawEllipse(t, r, r)
                p.drawLine(QPointF(t.x() - r - 3, t.y()), QPointF(t.x() + r + 3, t.y()))
                p.drawLine(QPointF(t.x(), t.y() - r - 3), QPointF(t.x(), t.y() + r + 3))
            else:
                p.drawRect(QRectF(t.x() - r, t.y() - r, 2 * r, 2 * r))
        p.setPen(QColor("#37474f"))
        p.drawText(QRectF(4, self.height() - 18, self.width() - 8, 16), Qt.AlignCenter,
                   f"{NOME_INSERCAO.get(self.cardinal, self.cardinal)}" + (f" · {self.ang:g}°" if self.ang else ""))
        p.end()

    def _cotas(self, p, rs, tela):
        """Cotas do perfil (as do Editar perfil) junto com os pontos de alinhamento, giradas com o desenho."""
        from interface.cotas_perfil import desenhar_cotas
        from nucleo import perfil_editavel as E
        try:
            forma, v = E.dimensoes_de(self.secao)
            re_ = E.aneis(forma, v)
        except Exception:                                   # noqa: BLE001 — perfil sem dimensões paramétricas
            return
        tE, tP = np.vstack(re_), np.vstack(rs)
        dc = (tP.min(axis=0) + tP.max(axis=0)) / 2 - (tE.min(axis=0) + tE.max(axis=0)) / 2
        (x0, y0), (x1, y1) = tE.min(axis=0), tE.max(axis=0)
        o = tela((0.0, 0.0))
        um = tela((1.0, 0.0))
        esc = float(np.hypot(um.x() - o.x(), um.y() - o.y()))
        a = np.radians(self.ang)

        def T(x, y):
            return tela((x + dc[0], y + dc[1]))

        def girar(d):                                       # afastamento (pixels) girado com o perfil
            dx, dy = d.x(), -d.y()
            return QPointF(dx * np.cos(a) - dy * np.sin(a), -(dx * np.sin(a) + dy * np.cos(a)))
        desenhar_cotas(p, forma, v, T, (x0, y0, x1, y1), esc, self.font(), self.width(), girar)

    def _mais_perto(self, pos):
        _, pts, tela = self._geo()
        d = {k: np.hypot(tela(q).x() - pos.x(), tela(q).y() - pos.y()) for k, q in pts.items()}
        k = min(d, key=d.get)
        return k if d[k] < 18 else None

    def mouseMoveEvent(self, ev):
        k = self._mais_perto(ev.position())
        if k != self._sob:
            self._sob = k
            self.update()

    def mousePressEvent(self, ev):
        k = self._mais_perto(ev.position())
        if k is not None:
            self.escolher(k)

    def escolher(self, k: int):
        self.cardinal = int(k)
        self.update()
        self.mudou.emit(self.cardinal)


def malha_perfis(itens, ids=None) -> pv.PolyData | None:
    """itens = [(anéis 3D na ponta i, vetor do eixo)] → superfície dos perfis (paredes laterais + tampas). ids (um por
    item, ex. o nº da barra): vão para cell_data["barra"] — clicar no sólido seleciona a barra (18/dez)."""
    pts, faces, por_face = [], [], []
    n0 = 0
    for q, item in enumerate(itens):                                               # (anéis i, eixo) ou (anéis i, eixo, anéis j)
        aneis3d, vet = item[0], np.asarray(item[1], float)
        fim = item[2] if len(item) > 2 else [np.asarray(r, float) + vet for r in aneis3d]
        for k, r in enumerate(aneis3d):
            n = len(r)
            pts.append(r)
            pts.append(fim[k])
            for i in range(n):                                       # paredes
                a, b = n0 + i, n0 + (i + 1) % n
                faces += [4, a, b, b + n, a + n]
            nf = n
            if k == 0 and len(aneis3d) == 1:                         # tampas (seção cheia)
                faces += [n] + list(range(n0, n0 + n)) + [n] + list(range(n0 + n, n0 + 2 * n))
                nf += 2
            if ids is not None:
                por_face += [ids[q]] * nf
            n0 += 2 * n
    if not pts:
        return None
    malha = pv.PolyData(np.vstack(pts), faces=np.array(faces))
    if ids is not None:
        malha.cell_data["barra"] = np.array(por_face, dtype=np.int64)
    return malha.triangulate()


def malha_modelo(m, barras=None) -> pv.PolyData | None:
    barras = list(m.barras) if barras is None else barras
    itens, ids = [], []
    e = getattr(m, "esboco", None) or {}
    from nucleo import cantos as K
    cortes = K.planos_de_corte(m, e) if e.get("cantos") or e.get("aparos") else {}   # canto e Aparar/Estender
    locais = {}                                   # anéis por seção e cardinal, uma vez (P.solido)
    for f in barras:
        try:
            rs, vet = P.solido(m, f, locais)
        except (KeyError, ZeroDivisionError, ValueError, FloatingPointError):
            continue
        ci, cj = cortes.get((f, "i")), cortes.get((f, "j"))
        if ci is None and cj is None:
            itens.append((rs, vet))
        else:
            ai, aj = K.cortar(rs, vet, ci, cj)
            itens.append((ai, vet, aj))
        ids.append(f)
    return malha_perfis(itens, ids)


COR_SEL_SOLIDO = "#64b5f6"        # perfil selecionado: azul claro (contrasta com o laranja/cores das seções)
COR_SEL_ARESTA = "#0d47a1"
COR_ARESTA = "#263238"


def solido_pronto(malha):
    """O que desenhar_solido calcula antes do add_mesh: (malha, sólido com as normais separadas nas quinas, arestas
    vivas); None sem malha. Rodada 16: as figuras da memória guardam isto por conjunto de barras (selecao._solido)."""
    if malha is None or not malha.n_points:
        return None
    sol = malha.compute_normals(split_vertices=True, feature_angle=30.0, auto_orient_normals=False,
                                consistent_normals=False)
    ed = malha.extract_feature_edges(feature_angle=30.0, boundary_edges=True, non_manifold_edges=False,
                                     manifold_edges=False)
    return malha, sol, ed


def desenhar_solido(pl, malha, cor, arestas=COR_ARESTA, opacidade=1.0, largura=1.3, nome=None, pronto=None):
    """Sólido do perfil como no SW: cada face com o seu tom (normais separadas nas quinas, então mesa e alma não se
    confundem) e as arestas vivas em traço escuro — dá para ler as dimensões do perfil. pronto = solido_pronto(malha)
    já calculado (o add_mesh não muda a malha: o sombreamento é um filtro do pipeline)."""
    pronto = solido_pronto(malha) if pronto is None else pronto
    if pronto is None:
        return None
    malha, sol, ed = pronto
    a = pl.add_mesh(sol, color=cor, opacity=opacidade, smooth_shading=True, ambient=0.28, diffuse=0.72,
                    specular=0.12, pickable="barra" in malha.cell_data, name=nome)   # sólido do modelo: clicável
    if ed.n_points:
        pl.add_mesh(ed, color=arestas, line_width=largura, pickable=False,
                    name=(nome + "_arestas") if nome else None)
    return a
