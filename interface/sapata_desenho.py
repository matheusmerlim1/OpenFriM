"""Desenho interativo da sapata (22/dez): planta + corte (interface/sapata_esquema), pintado como o desenho do
chumbador (mesmas cores da paleta, tema claro e escuro) e ANIMADO (interface/sapata_anim): mudou um valor, as
medidas deslizam do valor antigo ao novo em 200 ms (ease-out) e as barras que mudaram de quantidade aparecem
esmaecendo; o diagrama de tensões cresce até a forma final; a cota do campo em foco pulsa em magenta (a cor da
cota do campo na vista 3D, interface/cota_campo). Só visual: não muda cálculo nem dados."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF

from interface import sapata_anim as AN
from interface import sapata_esquema as ES
from interface.chumbador_desenho import DesenhoChumbador, _mistura, cores
from nucleo import sapatas_dados as D

DICA = ("Esquema ilustrativo (não é desenho de norma): planta e corte da sapata com as dimensões e a armadura "
        "digitadas, refeito a cada mudança; depois da análise, o diagrama de tensões no solo da combinação que "
        "governa (vermelho = parte da base sem contato).")
COR_DESTAQUE = "#c51162"
_NUMEROS = ("A", "B", "h", "h0", "a0_ef", "b0_ef", "hs", "hp", "ap", "bp", "c_inf", "c_lat")


def cores_sapata(pal) -> dict:
    c = cores(pal)
    f, t = c["fundo"], c["texto"]
    escuro = f.lightness() < 128
    c.update(solo=_mistura(f, QColor("#a1887f"), 0.30), pilar=_mistura(f, QColor("#78909c"), 0.55),
             pedestal=_mistura(f, QColor("#9e9e9e"), 0.50), arm=QColor("#ef5350" if escuro else "#c62828"),
             arm_b=QColor("#ff8a65" if escuro else "#d84315"), arm_sup=QColor("#ef9a9a" if escuro else "#ad1457"),
             terreno=_mistura(t, QColor("#6d4c41"), 0.5), pressao=QColor("#ffb74d" if escuro else "#fb8c00"),
             levanta=QColor("#e53935"), destaque=QColor(COR_DESTAQUE))
    return c


class DesenhoSapata(DesenhoChumbador):
    """Planta + corte da sapata; definir(v) (valores da janela/painel) redesenha com transição."""

    def __init__(self, pai=None):
        super().__init__(pai)
        self.setToolTip(DICA)
        self.setMinimumSize(360, 420)
        self.alvo: dict = {}
        self._de: dict = {}
        self._t = 1.0
        self._t_pressao = 1.0
        self._pulso = 1.0
        self.destaque: str | None = None
        self.a_valor = AN.Animacao(self, AN.DURACAO, self._passo)
        self.a_pressao = AN.Animacao(self, AN.DURACAO_PRESSAO, self._passo_pressao)
        self.a_pulso = AN.Animacao(self, AN.DURACAO_PULSO, self._passo_pulso, ida_volta=2)

    # ---- dados -----------------------------------------------------------------------------------------------
    def definir(self, v: dict) -> None:
        """Novos valores: anima das medidas atuais até elas (ou vai direto, sem animação)."""
        novo = dict(v)
        antes = self.atual() if self.alvo else {}
        mudou_barras = bool(antes) and any(D.normalizar(_so(antes)).get(k) != D.normalizar(_so(novo)).get(k)
                                           for k in ("phi_a", "s_a", "n_a", "phi_b", "s_b", "n_b", "sup"))\
            if _valido(antes) and _valido(novo) else False
        pres_nova = novo.get("pressao") and novo.get("pressao") != self.alvo.get("pressao")
        self._de, self.alvo, self._barras = antes, novo, mudou_barras
        if antes:
            self.a_valor.iniciar()
        else:
            self._t = 1.0
        if pres_nova:
            self.a_pressao.iniciar()
        self.update()

    def destacar(self, nome: str | None) -> None:
        """Cota do campo em foco (None tira): pulsa e fica realçada."""
        self.destaque = nome
        if nome:
            self.a_pulso.iniciar()
        self.update()

    def terminar(self) -> None:
        """Todas as animações no estado final (testes)."""
        for a in (self.a_valor, self.a_pressao, self.a_pulso):
            a.terminar()

    def animando(self) -> bool:
        return any(a.ativa() for a in (self.a_valor, self.a_pressao, self.a_pulso))

    def _passo(self, t):
        self._t = t
        self.update()

    def _passo_pressao(self, t):
        self._t_pressao = t
        self.update()

    def _passo_pulso(self, t):
        self._pulso = 1.0 - 0.7 * t
        self.update()

    def atual(self) -> dict:
        """Valores no instante da animação (medidas interpoladas)."""
        v = dict(self.alvo)
        if self._de and self._t < 1.0:
            for k in _NUMEROS:
                a, b = self._de.get(k), self.alvo.get(k)
                if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                    v[k] = a + (b - a) * self._t
        return v

    def geometria(self, w=None, h=None):
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(self.font())
        v = self.atual()
        v.update(t_pressao=self._t_pressao, alfa_barras=self._t if getattr(self, "_barras", False) else 1.0,
                 destaque=self.destaque, pulso=self._pulso)
        return ES.esquema(v, w or self.width(), h or self.height(),
                          lambda t: (fm.horizontalAdvance(t) + 3, fm.height()))

    # ---- pintura ---------------------------------------------------------------------------------------------
    def pintar(self, p: QPainter, w: float, h: float) -> None:
        from PySide6.QtCore import QRectF
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(self.font())
        c = cores_sapata(self.palette())
        p.fillRect(QRectF(0, 0, w, h), c["fundo"])
        p.setPen(QPen(c["traco"], 1))
        p.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))
        self.prims = self.geometria(w, h)
        for pr in self.prims:
            p.setOpacity(max(0.0, min(1.0, float(pr.get("alfa", 1.0)))))
            getattr(self, "_" + pr["t"])(p, pr, c)
        p.setOpacity(1.0)

    def _area(self, p, pr, c):
        cor = QColor(c[pr["e"]])
        p.setPen(QPen(c["traco"], 1))
        p.setBrush(QBrush(cor, Qt.BDiagPattern if pr["e"] == "levanta" else Qt.SolidPattern))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pr["p"]]))

    def _poli(self, p, pr, c):
        e = pr["e"]
        if e in ("arm", "arm_b", "arm_sup", "terreno"):
            p.setPen(QPen(c[e], 2.0 if e != "terreno" else 1.4, Qt.DashLine if e == "arm_sup" else Qt.SolidLine))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in pr["p"]]))
            return
        super()._poli(p, pr, c)

    def _cota(self, p, pr, c):
        if pr.get("destaque") is not None:                      # campo em foco: traço largo pulsando por baixo
            (x1, y1), (x2, y2) = pr["p"]
            cor = QColor(c["destaque"])
            cor.setAlphaF(max(0.25, min(1.0, pr["destaque"])))
            p.setPen(QPen(cor, 6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        super()._cota(p, pr, c)


def _so(v: dict) -> dict:
    return {k: v[k] for k in D.PADRAO if k in v}


def _valido(v: dict) -> bool:
    try:
        D.normalizar(_so(v))
        return True
    except (ValueError, TypeError):
        return False
