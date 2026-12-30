"""Animação do campo "Máx. ligações em casca" de Configurar cascas… → Análise inteligente (casca-6, 29/dez): numa
treliça com muitos nós, só as ligações de maior razão de tensão (1ª passada em barras) viram casca."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_campo_pincel import campo, degrau
from interface.dica_cena_util import etiqueta
from interface.dica_quadro import COR

LARANJA, CINZA = "#ef6c00", "#78909c"
NOS_BAIXO = [(30 + 40 * k, 100) for k in range(6)]
NOS_CIMA = [(30 + 40 * k, 40) for k in range(6)]
RAZAO = [0.3, 0.5, 0.9, 0.8, 0.4, 0.2, 0.2, 0.6, 0.95, 0.7, 0.3, 0.1]       # razão de cada nó (de exemplo)


def _max_lig(q, t):
    """Máx. ligações em casca: todas (0) ou só as N de maior razão de tensão na 1ª passada em barras."""
    n = (12, 4, 2)[degrau(t, 3, 1.4)]
    nos = NOS_BAIXO + NOS_CIMA
    for a, b in zip(NOS_BAIXO, NOS_BAIXO[1:]):
        q.linha(QPointF(*a), QPointF(*b), COR["viga"], 2.5)
    for a, b in zip(NOS_CIMA, NOS_CIMA[1:]):
        q.linha(QPointF(*a), QPointF(*b), COR["viga"], 2.5)
    for k, (a, b) in enumerate(zip(NOS_BAIXO, NOS_CIMA)):
        q.linha(QPointF(*a), QPointF(*b), COR["viga"], 1.8)
        if k < 5:
            q.linha(QPointF(*a), QPointF(*NOS_CIMA[k + 1]), COR["viga"], 1.5)
    escolhidos = sorted(range(len(nos)), key=lambda i: -RAZAO[i])[:n]
    for i, (x, y) in enumerate(nos):
        if i in escolhidos:
            q.poligono([QPointF(x - 9, y - 9), QPointF(x + 9, y - 9), QPointF(x + 9, y + 9), QPointF(x - 9, y + 9)],
                       LARANJA, 140, borda=LARANJA)
        else:
            q.ponto(QPointF(x, y), CINZA, 3)
    q.destaque = "todas" if n == len(nos) else f"{n} / {len(nos)}"
    etiqueta(q, QPointF(130, 128), q.destaque, LARANJA)


TIPOS = {"casca_max_lig": campo(_max_lig)}
