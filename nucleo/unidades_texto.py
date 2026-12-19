"""Comprimento digitado com unidade (pedido de 15/dez: na cota, "2m" = 2000 mm, como no SOLIDWORKS).

Aceita número com vírgula ou ponto, unidade opcional (mm padrão) e soma/subtração de parcelas: "2m", "2,5 m",
"250cm", "1m+250", "6in", "6\"", "2ft", "2'", "1ft 6in". Ponto (ponto_mm): "X, Y, Z" num campo só (19/dez)."""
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


def _partes_ponto(t: str) -> list[str]:
    """Separa as 3 coordenadas: ";" ou tabulação (colado de planilha), vírgula seguida de espaço ("1000, 0, 2500" —
    aí a vírgula sem espaço é decimal: "1000,5, 0, 2,5"), espaços ("1000 0 2500") ou 2 vírgulas sem espaço
    ("1000,0,2500" = inteiros)."""
    for sep in (r"\s*;\s*", r"\t+", r",\s+", r"\s+"):
        if re.search(sep, t):
            return [x for x in re.split(sep, t) if x.strip()]
    return t.split(",") if t.count(",") == 2 else [t]


def ponto_mm(txt: str) -> tuple[float, float, float]:
    """"X, Y, Z" → (x, y, z) em mm; cada coordenada aceita o que comprimento_mm aceita ("1m; 0; 2,5m"). Parênteses
    ou colchetes em volta são ignorados. ValueError se não forem 3 números."""
    t = str(txt).strip().strip("()[]{}").strip()
    ps = _partes_ponto(t) if t else []
    if len(ps) != 3:
        raise ValueError(f"'{txt}': digite X, Y, Z (3 números em mm, separados por ';' ou ', ')")
    x, y, z = (comprimento_mm(q) for q in ps)
    return x, y, z
