"""Gráfico da aba "2 Resultados" da Análise otimizada.

Padrão (22/dez, o usuário gostou — fica igual): massa (x) × razão máxima (y) de cada variante, animado (os pontos
aparecem um a um), tracejado = fator, círculo azul = ótima. Opções da lista "Gráfico:" (29/dez: "gráfico mostrando
a maior tensão ou o fator variando ao longo do perfil, para ter ideia de qual é o mais eficaz"): as variantes no
eixo x NA ORDEM DA FAIXA, com o nome do perfil (ou o valor da cota), e uma linha por grandeza — razão máxima,
razão por norma, maior tensão, deslocamento, reação e eficiência (nucleo/otimizacao/grafico). Mesma animação (a
linha cresce da esquerda para a direita), tracejado do fator nas razões, ótima marcada.

Clique num ponto → sinal clicado(índice da variante): a janela seleciona a linha da tabela (e o botão Adotar
passa a ser dela). A variante selecionada ganha um anel escuro. Unidades: as do programa (opc = OpcoesGrafico da
janela principal) — tensão, deslocamento e força."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from nucleo.otimizacao import grafico as G
from nucleo.otimizacao import relatorio as RL
from nucleo.otimizacao.rodar import otimo

VERDE, VERMELHO, AZUL, LARANJA = "#2e7d32", "#c62828", "#1565c0", "#ef6c00"


def animacoes_ligadas(cfg) -> bool:
    """Opção geral das animações (padrão: ligada)."""
    try:
        return cfg is None or str(cfg.value("geral/animacoes", "1")) not in ("0", "false", "False")
    except (TypeError, AttributeError):
        return True


class GraficoOtim(QWidget):
    """Massa (x) × razão máxima (y) de cada variante; tracejado = fator; círculo azul = ótima. modo ≠ "massa_razao":
    o gráfico em linha da opção (variantes na ordem da faixa)."""
    clicado = Signal(int)

    def __init__(self, cfg=None, parent=None, opc=None):
        super().__init__(parent)
        self.cfg, self.opc = cfg, opc
        self.resultados, self.fator, self.i_otimo, self.k_otimo = [], 1.0, None, None
        self.todos: list = []
        self.normas: list = []
        self.faixas: dict = {}
        self.modo = "massa_razao"
        self.selecionado = None
        self._pontos: list = []                         # [(QPointF, índice da variante)] do último desenho
        self.t = 1.0
        self.anim = QVariantAnimation(self)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._quadro)
        self.setMinimumSize(320, 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(G.DICA["massa_razao"])

    # ---- dados ----------------------------------------------------------------------------------------------------
    def mostrar(self, resultados, fator, normas=(), valores_por_variavel=None):
        self.todos = list(resultados)
        self.normas, self.faixas = list(normas), dict(valores_por_variavel or {})
        self.resultados = [r for r in resultados if r.get("massa") is not None and r.get("razao_max") is not None]
        self.fator = float(fator)
        k = otimo(resultados, fator)
        self.k_otimo = k
        self.i_otimo = self.resultados.index(resultados[k]) if k is not None and resultados[k] in self.resultados \
            else None
        self._animar()

    def definir_modo(self, modo: str):
        if modo not in G.MODOS:
            raise ValueError(modo)
        self.modo = modo
        self.setToolTip(G.DICA[modo])
        self._animar()

    def selecionar(self, i):
        """Anel na variante `i` (índice nos resultados; None tira)."""
        self.selecionado = i
        self.update()

    def _animar(self):
        self.anim.stop()
        n = len(self.todos if self.modo != "massa_razao" else self.resultados)
        if animacoes_ligadas(self.cfg) and n > 0:
            self.anim.setDuration(min(1500, 250 + 60 * n))
            self.anim.setStartValue(0.0)
            self.anim.setEndValue(1.0)
            self.t = 0.0
            self.anim.start()
        else:
            self.t = 1.0
        self.update()

    def _quadro(self, v):
        self.t = float(v)
        self.update()

    def unidade(self) -> tuple[str, float]:
        """(unidade, fator) do modo atual na unidade escolhida no programa ("" e 1 se não há)."""
        gr = G.GRANDEZA.get(self.modo)
        if gr is None:
            return "", 1.0
        if self.opc is None:
            return G.UNIDADE_BASE[gr], 1.0
        from nucleo.grafico import UNIDADES
        un = self.opc.unidade(gr)
        return un, float(UNIDADES[gr][un])

    # ---- mouse ----------------------------------------------------------------------------------------------------
    def indice_em(self, pos: QPointF, raio: float = 12.0):
        best, dmin = None, raio
        for q, i in self._pontos:
            d = ((q.x() - pos.x()) ** 2 + (q.y() - pos.y()) ** 2) ** 0.5
            if d <= dmin:
                best, dmin = i, d
        return best

    def mousePressEvent(self, ev):
        i = self.indice_em(ev.position())
        if i is not None:
            self.clicado.emit(int(i))
        super().mousePressEvent(ev)

    # ---- desenho --------------------------------------------------------------------------------------------------
    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self._pontos = []
        if self.modo == "massa_razao":
            self._dispersao(p)
        else:
            from interface.otimizada_grafico_linha import desenhar_linhas
            desenhar_linhas(self, p)
        p.end()

    def _escala(self):
        ms = [r["massa"] for r in self.resultados]
        rs = [r["razao_max"] for r in self.resultados] + [self.fator]
        m0, m1 = min(ms), max(ms)
        r1 = max(rs) * 1.1
        if m1 - m0 < 1e-9:
            m0, m1 = m0 * 0.95, m1 * 1.05 + 1e-6
        dm = (m1 - m0) * 0.08
        return m0 - dm, m1 + dm, 0.0, r1

    def _dispersao(self, p):
        pal = self.palette()
        txt = pal.text().color()
        caixa = QRectF(52, 12, self.width() - 66, self.height() - 48)
        p.setPen(QPen(pal.mid().color(), 1))
        p.drawRect(caixa)
        if not self.resultados:
            p.setPen(txt)
            p.drawText(caixa, Qt.AlignCenter, "Rode as variantes para ver o gráfico")
            return
        x0, x1, y0, y1 = self._escala()

        def P(m, r):
            return QPointF(caixa.left() + (m - x0) / (x1 - x0) * caixa.width(),
                           caixa.bottom() - (r - y0) / (y1 - y0) * caixa.height())
        p.setPen(txt)
        p.drawText(QRectF(caixa.left(), caixa.bottom() + 16, caixa.width(), 16), Qt.AlignCenter, "Massa (kg)")
        p.save()
        p.translate(14, caixa.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-80, -8, 160, 16), Qt.AlignCenter, "Razão máxima")
        p.restore()
        for v in (x0, x1):
            q = P(v, y0)
            p.drawText(QRectF(q.x() - 40, caixa.bottom() + 2, 80, 14), Qt.AlignCenter, RL.br(v, 0))
        for v in (0.0, self.fator, y1):
            q = P(x0, v)
            p.drawText(QRectF(2, q.y() - 7, 46, 14), Qt.AlignRight | Qt.AlignVCenter, RL.br(v, 2))
        yf = P(x0, self.fator).y()
        p.setPen(QPen(QColor(LARANJA), 1.4, Qt.DashLine))
        p.drawLine(QPointF(caixa.left(), yf), QPointF(caixa.right(), yf))
        n = len(self.resultados)
        for i, r in enumerate(self.resultados):
            s = max(0.0, min(1.0, self.t * n - i))                     # um a um
            if s <= 0:
                continue
            c = P(r["massa"], r["razao_max"])
            self._pontos.append((c, next((k for k, x in enumerate(self.todos) if x is r), i)))
            p.setPen(QPen(QColor("#263238"), 0.8))
            p.setBrush(QColor(VERDE if r.get("atende") else VERMELHO))
            raio = (6 if i == 0 else 4.5) * s
            if i == 0:
                p.drawRect(QRectF(c.x() - raio, c.y() - raio, 2 * raio, 2 * raio))
            else:
                p.drawEllipse(c, raio, raio)
            if s >= 1 and n <= 30:
                p.setPen(txt)
                p.drawText(c + QPointF(6, -4), r.get("nome", ""))
        if self.i_otimo is not None and self.t >= 0.999:
            c = P(self.resultados[self.i_otimo]["massa"], self.resultados[self.i_otimo]["razao_max"])
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(AZUL), 2.2))
            p.drawEllipse(c, 11, 11)
        self._anel(p)

    def _anel(self, p):
        """Anel escuro na variante selecionada na tabela."""
        if self.selecionado is None or self.t < 0.999:
            return
        for q, i in self._pontos:
            if i == self.selecionado:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(self.palette().text().color(), 1.6, Qt.DotLine))
                p.drawEllipse(q, 15, 15)
                return
