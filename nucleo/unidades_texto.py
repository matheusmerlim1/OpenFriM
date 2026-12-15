"""Comprimento digitado com unidade (pedido de 15/dez: na cota, "2m" = 2000 mm, como no SOLIDWORKS).

Aceita número com vírgula ou ponto, unidade opcional (mm padrão) e soma/subtração de parcelas: "2m", "2,5 m",
"250cm", "1m+250", "6in", "6\"", "2ft", "2'", "1ft 6in"."""
from __future__ import annotations

import re

FATOR = {"": 1.0, "mm": 1.0, "cm": 10.0, "dm": 100.0, "m": 1000.0, "km": 1e6, "in": 25.4, "pol": 25.4, '"': 25.4,
         "ft": 304.8, "pe": 304.8, "pes": 304.8, "pés": 304.8, "'": 304.8}
_PARCELA = re.compile(r"\s*([+-]?)\s*(\d+(?:[.,]\d*)?|[.,]\d+)\s*(mm|cm|dm|km|m|in|pol|ft|pés|pes|pe|\"|')?\s*", re.I)


def comprimento_mm(txt: str) -> float:
    """Texto → mm. ValueError se não entende."""
    t = str(txt).strip()
    if not t:
        raise ValueError("vazio")
    total, pos, n = 0.0, 0, 0
    while pos < len(t):
        r = _PARCELA.match(t, pos)
        if not r or r.end() == pos or (n and not r.group(1) and t[pos - 1:pos] not in " \t"):
            raise ValueError(f"não entendi '{txt}'")
        v = float(r.group(2).replace(",", ".")) * FATOR[(r.group(3) or "").lower()]
        total += -v if r.group(1) == "-" else v
        pos, n = r.end(), n + 1
    return total
