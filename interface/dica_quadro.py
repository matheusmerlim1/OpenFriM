"""Pincel das cenas do balão animado (interface.dica_cena): projeção pseudo-3D, tubos (e feixes de tubos),
abraçadeiras, textos que nunca saem da área nem ficam cortados, e o mini PropertyManager com o valor que o cursor
muda. Conta o que desenhou (``n``) e guarda os textos (``textos``) — os testes conferem que o resultado cresce e que
nenhum texto fica cortado."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen, QPolygonF

FUNDO, GRADE, BORDA = "#fbfcfe", "#e8edf3", "#b0bec5"
EXISTE = "#90a4ae"          # o que já estava no modelo
ESBOCO = "#1565c0"          # linha do esboço
SELEC = "#4da6ff"           # clicado (selecionado)
TEXTO = "#263238"
COR = {"montante": "#455a64", "longarina": "#1e88e5", "travessa": "#00897b", "diagonal": "#ef6c00",
       "pendural": "#8e24aa", "viga": "#1e88e5", "transversal": "#00897b", "grampo": "#d81b60",
       "abrac": "#fb8c00", "cabo": "#6d4c41", "carga": "#e53935", "novo": "#2e7d32"}


def cor_razao(r: float) -> str:
    """Cor da escala 0–1 (azul → verde → amarelo → laranja → vermelho), como a legenda da vista."""
    cores = ("#1e88e5", "#43a047", "#c0ca33", "#fb8c00", "#e53935")
    return cores[min(int(max(r, 0.0) * 5), 4)]


class Proj:
    """Projeção paralela: ponto (x, y, z) do modelo da cena → pixel. o = pixel da origem; ex, ey, ez = pixels por
    unidade em cada eixo."""

    def __init__(self, o, ex, ey, ez=(0.0, -1.0)):
        self.o, self.ex, self.ey, self.ez = o, ex, ey, ez

    def __call__(self, x, y=0.0, z=0.0) -> QPointF:
        return QPointF(self.o[0] + x * self.ex[0] + y * self.ey[0] + z * self.ez[0],
                       self.o[1] + x * self.ex[1] + y * self.ey[1] + z * self.ez[1])


def parte(s: float, i: int, n: int) -> float:
    """Progresso do i-ésimo de n itens que aparecem um depois do outro enquanto a parte vai de 0 a 1."""
    return min(max(s * n - i, 0.0), 1.0)


class Quadro:
    """Um quadro da cena: QPainter (já com antialias), tamanho e Estado (interface.dica_cena)."""

    def __init__(self, p, largura: int, altura: int, e):
        self.p, self.W, self.H, self.e = p, largura, altura, e
        self.n = 0
        self.textos: list = []

    # ---- básicos ------------------------------------------------------------------------------------------------
    def px(self, x: float, y: float) -> QPointF:
        """0–1 da área → pixel (mesmas coordenadas dos alvos do cursor)."""
        return QPointF(x * self.W, y * self.H)

    def fundo(self):
        p = self.p
        p.fillRect(QRectF(0, 0, self.W, self.H), QColor(FUNDO))
        p.setPen(QPen(QColor(GRADE), 1))
        for k in range(1, 8):
            p.drawLine(QPointF(k * self.W / 8, 0), QPointF(k * self.W / 8, self.H))
        for k in range(1, 5):
            p.drawLine(QPointF(0, k * self.H / 5), QPointF(self.W, k * self.H / 5))

    def borda(self):
        self.p.setPen(QPen(QColor(BORDA), 1))
        self.p.setBrush(Qt.NoBrush)
        self.p.drawRect(QRectF(0, 0, self.W - 1, self.H - 1))

    def _pen(self, cor, w=2.0, tracejado=False, alfa=255):
        c = QColor(cor)
        c.setAlpha(alfa)
        q = QPen(c, w, Qt.DashLine if tracejado else Qt.SolidLine)
        q.setCapStyle(Qt.RoundCap)
        self.p.setPen(q)
        self.p.setBrush(Qt.NoBrush)

    # ---- elementos ----------------------------------------------------------------------------------------------
    def linha(self, a: QPointF, b: QPointF, cor=EXISTE, w=2.0, s=1.0, tracejado=False, alfa=255):
        """Tubo/linha de a até b; s < 1 = ainda crescendo (só o começo). Nada se s ≤ 0."""
        if s <= 0:
            return
        self._pen(cor, w, tracejado, alfa)
        self.p.drawLine(a, a + (b - a) * min(s, 1.0))
        self.n += 1

    def feixe(self, a: QPointF, b: QPointF, k: int, cor, w=1.6, s=1.0, passo=2.6, normal=None):
        """k tubos juntos (feixe), lado a lado na tela, perpendiculares a a–b (ou na direção ``normal``)."""
        if s <= 0:
            return
        if normal is None:
            d = b - a
            L = math.hypot(d.x(), d.y()) or 1.0
            normal = QPointF(-d.y() / L, d.x() / L)
        for i in range(k):
            o = normal * ((i - (k - 1) / 2) * passo)
            self.linha(a + o, b + o, cor, w, s)

    def ponto(self, q: QPointF, cor=COR["abrac"], r=3.0, s=1.0):
        """Abraçadeira / nó (bolinha); s = cresce de 0 ao raio."""
        if s <= 0:
            return
        p = self.p
        p.setPen(QPen(QColor("#37474f"), 0.8))
        p.setBrush(QColor(cor))
        p.drawEllipse(q, r * min(s, 1.0), r * min(s, 1.0))
        p.setBrush(Qt.NoBrush)
        self.n += 1

    def poligono(self, pts, cor, alfa=60, borda=None, w=1.2):
        c = QColor(cor)
        c.setAlpha(alfa)
        self.p.setPen(QPen(QColor(borda), w) if borda else Qt.NoPen)
        self.p.setBrush(c)
        self.p.drawPolygon(QPolygonF(list(pts)))
        self.p.setBrush(Qt.NoBrush)
        self.n += 1

    def seta(self, a: QPointF, b: QPointF, cor=COR["carga"], w=1.8, s=1.0):
        """Seta de a até b (carga, vento)."""
        if s <= 0:
            return
        b = a + (b - a) * min(s, 1.0)
        self.linha(a, b, cor, w)
        d = b - a
        L = math.hypot(d.x(), d.y()) or 1.0
        u, v = QPointF(d.x() / L, d.y() / L), QPointF(-d.y() / L, d.x() / L)
        self.p.drawPolyline(QPolygonF([b - u * 5 + v * 3.5, b, b - u * 5 - v * 3.5]))

    def _caber(self, largura_de, wmax: float) -> QFont:
        """Diminui a fonte do pintor até largura_de(fontMetrics) caber em wmax px (fonte grande, escala do Windows,
        plataforma sem fontes): o texto encolhe em vez de ser cortado. Devolve a fonte de antes (para restaurar)."""
        p = self.p
        antes = QFont(p.font())
        f = QFont(antes)
        while largura_de(p.fontMetrics()) > wmax and f.pointSizeF() > 3.0:
            f.setPointSizeF(f.pointSizeF() - 0.5)
            p.setFont(f)
        return antes

    def texto(self, q: QPointF, s: str, cor=TEXTO, alinh="c", fundo=True, negrito=False) -> QRectF:
        """Texto com o canto/centro em q, empurrado para dentro da área (nunca cortado: se não cabe na largura, a
        fonte diminui); fundo claro por baixo."""
        p = self.p
        f = QFont(p.font())
        f.setBold(negrito)
        p.setFont(f)
        antes = self._caber(lambda fm: fm.horizontalAdvance(s), self.W - 6.0)
        fm = p.fontMetrics()
        w, h = fm.horizontalAdvance(s) + 4, fm.height()
        x = q.x() - w / 2 if alinh == "c" else (q.x() - w if alinh == "d" else q.x())
        x = min(max(x, 1.0), self.W - 1.0 - w)
        y = min(max(q.y() - h / 2, 1.0), self.H - 1.0 - h)
        r = QRectF(x, y, w, h)
        if fundo:
            c = QColor(FUNDO)
            c.setAlpha(215)
            p.fillRect(r, c)
        p.setPen(QColor(cor))
        p.drawText(r, Qt.AlignCenter, s)
        self.textos.append((r, s, fm.horizontalAdvance(s)))
        antes.setBold(False)
        p.setFont(antes)
        return r

    def rotulo(self, itens: list):
        """itens = [(nome da parte, ponto, texto)]: mostra só o texto da parte mais recente já começada."""
        for nome, q, s in reversed(itens):
            if self.e.tem(nome):
                self.texto(q, s, "#0d47a1")
                return

    # ---- mini PropertyManager ----------------------------------------------------------------------------------
    def painel(self, x: float, y: float, rotulo: str, valor: str, larg: float = 0.40, destaque: bool = False,
               seta: bool = True):
        """Caixinha do PropertyManager em (x, y) (0–1, canto de cima à esquerda): rótulo e o valor com ▲▼.
        O ▲ fica em seta_painel(x, y, larg) — o alvo do cursor. Texto comprido alarga a caixa para a esquerda (a
        borda da direita e o ▲ ficam no lugar)."""
        p = self.p
        base = QFont(p.font())
        f = QFont(base)
        f.setPointSizeF(f.pointSizeF() - 0.5)
        p.setFont(f)

        def precisa(fm):
            return max(fm.horizontalAdvance(rotulo) + 8, fm.horizontalAdvance(valor) + (26 if seta else 12))
        self._caber(precisa, (x + larg) * self.W - 2.0)
        fm = p.fontMetrics()
        w = max(larg * self.W, precisa(fm))
        r = QRectF((x + larg) * self.W - w, y * self.H, w, 30)
        p.fillRect(r, QColor("#ffffff"))
        p.setPen(QPen(QColor("#90a4ae"), 1))
        p.drawRect(r)
        p.setPen(QColor("#546e7a"))
        rr = QRectF(r.x() + 3, r.y() + 1, r.width() - 6, 13)
        p.drawText(rr, Qt.AlignLeft | Qt.AlignVCenter, rotulo)
        self.textos.append((rr, rotulo, p.fontMetrics().horizontalAdvance(rotulo)))
        caixa = QRectF(r.x() + 3, r.y() + 15, r.width() - (20 if seta else 6), 13)
        p.fillRect(caixa, QColor("#fff59d" if destaque else "#f5f7fa"))
        p.setPen(QColor(TEXTO))
        p.drawText(caixa.adjusted(3, 0, -2, 0), Qt.AlignLeft | Qt.AlignVCenter, valor)
        self.textos.append((caixa.adjusted(3, 0, -2, 0), valor, p.fontMetrics().horizontalAdvance(valor)))
        p.setFont(base)
        if seta:
            sx, sy = r.right() - 9, r.y() + 21
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#546e7a"))
            p.drawPolygon(QPolygonF([QPointF(sx - 4, sy - 1), QPointF(sx + 4, sy - 1), QPointF(sx, sy - 6)]))
            p.drawPolygon(QPolygonF([QPointF(sx - 4, sy + 2), QPointF(sx + 4, sy + 2), QPointF(sx, sy + 7)]))
            p.setBrush(Qt.NoBrush)

    def botao(self, x: float, y: float, texto: str, apertado: bool = False) -> QRectF:
        """Botão com texto, centro em (x, y) (0–1) — ex.: OK do diálogo, Detalhes da verificação."""
        p = self.p
        antes = self._caber(lambda fm: fm.horizontalAdvance(texto), self.W - 18.0)
        w = p.fontMetrics().horizontalAdvance(texto) + 14
        r = QRectF(min(max(x * self.W - w / 2, 2.0), self.W - 2.0 - w), y * self.H - 9, w, 18)
        p.setPen(QPen(QColor("#1565c0" if apertado else "#90a4ae"), 1.2))
        p.setBrush(QColor("#bbdefb" if apertado else "#eceff1"))
        p.drawRoundedRect(r, 3, 3)
        p.setBrush(Qt.NoBrush)
        p.setPen(QColor(TEXTO))
        p.drawText(r, Qt.AlignCenter, texto)
        self.textos.append((r, texto, p.fontMetrics().horizontalAdvance(texto)))
        p.setFont(antes)
        return r

    def recarregar(self, x: float, y: float, larg: float = 0.40, aceso: bool = False, apertado: bool = False):
        """Botão Recarregar (Ctrl+B) logo abaixo da borda direita do painel desenhado por painel(x, y, …, larg):
        apagado até haver alteração; aceso = fundo âmbar (como interface/esboco/paineis.py). Alvo do cursor:
        alvo_recarregar(x, y, larg)."""
        from interface.icones import icone
        p = self.p
        cx, cy = alvo_recarregar(x, y, larg, self.W, self.H)
        r = QRectF(cx * self.W - 10, cy * self.H - 10, 20, 20)
        if aceso or apertado:
            p.setPen(QPen(QColor(255, 143, 0, 220), 1.0))
            p.setBrush(QColor(255, 179, 0, 150 if apertado else 80))
        else:
            p.setPen(QPen(QColor("#b0bec5"), 1.0))
            p.setBrush(QColor("#f5f7fa"))
        p.drawRoundedRect(r, 3, 3)
        p.setBrush(Qt.NoBrush)
        if not (aceso or apertado):
            p.setOpacity(0.35)
        icone("recarregar", 24).paint(p, r.adjusted(2, 2, -2, -2).toRect())
        p.setOpacity(1.0)
        self.n += 1


def alvo_recarregar(x: float, y: float, larg: float = 0.40, largura: int = 260, altura: int = 140) -> tuple:
    """Ponto (0–1) do centro do botão Recarregar de Quadro.recarregar(x, y, larg)."""
    return ((x + larg) * largura - 11) / largura, (y * altura + 43) / altura


def seta_painel(x: float, y: float, larg: float = 0.40, largura: int = 260, altura: int = 140) -> tuple:
    """Ponto (0–1) do ▲ do painel desenhado por Quadro.painel(x, y, …, larg) — alvo do cursor na linha do tempo."""
    return ((x + larg) * largura - 9) / largura, (y * altura + 17) / altura
