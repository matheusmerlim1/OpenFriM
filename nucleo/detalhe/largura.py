"""Largura REAL do texto das folhas (Arial = métricas da Helvetica, em milésimos do corpo), sem Qt: a mesma conta
serve à colocação automática e à conferência "nada fora da moldura" (o texto desenhado tem a largura daqui, não a
média de 0,6 × altura por caractere, que subestima as maiúsculas — "BANZO SUPERIOR" passava da borda)."""
from __future__ import annotations

_ASCII = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,      # espaço ! " # … /
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,      # 0–9 : ; < = > ?
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,     # @ A–O
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,      # P–Z [ \ ] ^ _
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,      # ` a–o
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584)           # p–z { | } ~
_OUTROS = {"—": 1000, "–": 556, "×": 584, "Ø": 778, "ø": 611, "°": 400, "²": 333, "³": 333, "±": 584, "·": 278,
           "Ç": 722, "ç": 500, "º": 365, "ª": 370}
_BASE = str.maketrans("ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÑáàâãäéèêëíìîïóòôõöúùûüñ",
                      "AAAAAEEEEIIIIOOOOOUUUUNaaaaaeeeeiiiiooooouuuun")


def largura(texto, h: float) -> float:
    """Largura (mm) do texto de corpo h mm (o que a pintura usa: fonte com pixelSize = corpo)."""
    s = str(texto).translate(_BASE)
    n = 0
    for ch in s:
        o = ord(ch)
        n += _ASCII[o - 32] if 32 <= o < 127 else _OUTROS.get(ch, 556)
    return n * h / 1000.0
