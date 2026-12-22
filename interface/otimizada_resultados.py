"""Resultados da Análise otimizada (22/dez): tabela ordenável (variante, valor de cada variável, massa, razão máxima
por norma, barra que governa, atende ao fator, deslocamento e reação máximos) com a ótima em destaque, e o gráfico
animado massa × razão máxima (os pontos aparecem um a um; a ótima ganha o círculo) — a animação segue a opção
geral "geral/animacoes" (ligada por padrão)."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QSizePolicy, QTableWidget, QTableWidgetItem, QWidget

from nucleo.otimizacao import relatorio as RL
from nucleo.otimizacao.rodar import otimo

VERDE, VERMELHO, AZUL, LARANJA = "#2e7d32", "#c62828", "#1565c0", "#ef6c00"


def animacoes_ligadas(cfg) -> bool:
    """Opção geral das animações (padrão: ligada)."""
    try:
        return cfg is None or str(cfg.value("geral/animacoes", "1")) not in ("0", "false", "False")
    except (TypeError, AttributeError):
        return True


class _Item(QTableWidgetItem):
    """Célula que ordena pelo número guardado (None vai para o fim)."""

    def __init__(self, texto: str, num=None):
        super().__init__(texto)
        self.num = num
        self.setFlags(self.flags() & ~Qt.ItemIsEditable)
        if num is not None:
            self.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, o):
        a, b = self.num, getattr(o, "num", None)
        if a is None or b is None:
            return (a is None, self.text()) < (b is None, o.text())
        return a < b


class TabelaResultados(QTableWidget):
    """Uma linha por variante; linha.data(UserRole) = índice da variante nos resultados."""

    def __init__(self, parent=None):
        super().__init__(0, 0, parent)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setAlternatingRowColors(True)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.resultados: list = []
        self.i_otimo = None

    def preencher(self, resultados, variaveis, normas, fator):
        self.setSortingEnabled(False)
        self.resultados = list(resultados)
        self.i_otimo = otimo(self.resultados, fator)
        por = {v["chave"]: v for v in variaveis}
        chaves = list(self.resultados[0]["valores"]) if self.resultados else []
        cab = ["Variante"] + [por[k]["rotulo"] if k in por else k for k in chaves] + ["Massa (kg)"] \
            + [f"Razão {n}" for n in normas] + ["Governa", f"Atende (≤ {RL.br(fator, 2)})", "δmáx (mm)",
                                                  "Reação máx. (kN)"]
        self.clear()
        self.setColumnCount(len(cab))
        self.setHorizontalHeaderLabels(cab)
        self.setRowCount(len(self.resultados))
        for i, r in enumerate(self.resultados):
            g = r.get("governa")
            cel = [_Item(r.get("nome", ""), i)]
            cel[0].setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            for k in chaves:
                x = r["valores"].get(k)
                cel.append(_Item(RL.valor(x), x if isinstance(x, (int, float)) else None))
            cel.append(_Item(RL.br(r.get("massa"), 1), r.get("massa")))
            for n in normas:
                x = (r["normas"].get(n) or {}).get("razao")
                it = _Item(RL.br(x), x)
                if x is not None and x > fator + 1e-9:
                    it.setForeground(QBrush(QColor(VERMELHO)))
                cel.append(it)
            cel.append(_Item(f"{g[1]} ({g[2]}, {g[0]})" if g else (r.get("erro") or "–")))
            ok = bool(r.get("atende"))
            it = _Item("sim" if ok else "não", 1 if ok else 0)
            it.setForeground(QBrush(QColor(VERDE if ok else VERMELHO)))
            cel.append(it)
            cel.append(_Item(RL.br(r.get("desloc"), 2), r.get("desloc")))
            cel.append(_Item(RL.br(r.get("reacao"), 1), r.get("reacao")))
            for c, it in enumerate(cel):
                it.setData(Qt.UserRole, i)
                if i == self.i_otimo:
                    f = QFont(it.font())
                    f.setBold(True)
                    it.setFont(f)
                    it.setBackground(QBrush(QColor(46, 125, 50, 60)))
                    if c == 0:
                        it.setText(f"{r.get('nome', '')} ★ ótima")
                        it.setToolTip("A mais leve que atende todas as normas com razão ≤ fator")
                self.setItem(i, c, it)
        self.setSortingEnabled(True)
        self.resizeColumnsToContents()
        for c in range(self.columnCount()):                    # negrito da ótima: folga para não cortar
            self.setColumnWidth(c, self.columnWidth(c) + 16)
        if self.i_otimo is not None:
            self.selecionar(self.i_otimo)

    def selecionar(self, i: int):
        for row in range(self.rowCount()):
            it = self.item(row, 0)
            if it is not None and it.data(Qt.UserRole) == i:
                self.selectRow(row)
                self.scrollToItem(it)
                return

    def escolhida(self) -> int | None:
        """Índice (nos resultados) da linha selecionada; sem seleção, a ótima."""
        rows = self.selectionModel().selectedRows() if self.selectionModel() else []
        if rows:
            it = self.item(rows[0].row(), 0)
            if it is not None:
                return it.data(Qt.UserRole)
        return self.i_otimo


class GraficoOtim(QWidget):
    """Massa (x) × razão máxima (y) de cada variante; tracejado = fator; círculo azul = ótima."""

    def __init__(self, cfg=None, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.resultados, self.fator, self.i_otimo = [], 1.0, None
        self.t = 1.0
        self.anim = QVariantAnimation(self)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._quadro)
        self.setMinimumSize(320, 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setToolTip("Massa × razão máxima de cada variante: verde atende, vermelho não; o tracejado é o fator "
                        "pedido e o círculo azul marca a ótima (a mais leve abaixo dele)")

    def mostrar(self, resultados, fator):
        self.resultados = [r for r in resultados if r.get("massa") is not None and r.get("razao_max") is not None]
        self.fator = float(fator)
        k = otimo(resultados, fator)
        self.i_otimo = self.resultados.index(resultados[k]) if k is not None and resultados[k] in self.resultados \
            else None
        self.anim.stop()
        if animacoes_ligadas(self.cfg) and len(self.resultados) > 0:
            self.anim.setDuration(min(1500, 250 + 60 * len(self.resultados)))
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

    def _escala(self):
        ms = [r["massa"] for r in self.resultados]
        rs = [r["razao_max"] for r in self.resultados] + [self.fator]
        m0, m1 = min(ms), max(ms)
        r1 = max(rs) * 1.1
        if m1 - m0 < 1e-9:
            m0, m1 = m0 * 0.95, m1 * 1.05 + 1e-6
        dm = (m1 - m0) * 0.08
        return m0 - dm, m1 + dm, 0.0, r1

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        txt = pal.text().color()
        caixa = QRectF(52, 12, self.width() - 66, self.height() - 48)
        p.setPen(QPen(pal.mid().color(), 1))
        p.drawRect(caixa)
        if not self.resultados:
            p.setPen(txt)
            p.drawText(caixa, Qt.AlignCenter, "Rode as variantes para ver o gráfico")
            p.end()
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
        p.end()
