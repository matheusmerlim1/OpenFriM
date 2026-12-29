"""Título nominal dos perfis em polegadas, como na lista do SOLIDWORKS: a seção cujo nome traz a medida nominal
("TUBO 1-1/2 x 3/16", "TUBO 4 x 2mm", "U 4 x 1/8", "L 1-1/2 x 1/8") sai como

    Tubo Ø 1.1/2" x 3/16"      Tubo Ø 4" x 2 mm      Perfil U 4" x 1/8"      Cantoneira L 1.1/2" x 1/8"

em vez de "Tubo Ø 38,1 × 4,763". Só quando o nome confere com a seção: a medida nominal × 25,4 bate com a altura
(tubo: até 25 % — o diâmetro nominal de tubo NPS não é o externo; perfil: 2 %) e a espessura em fração confere com a
parede/alma (2 %); espessura sem fração no nome sai da seção (fração de 1/32" se bater, senão em mm). Nome que não
confere = o título em mm de sempre."""
from __future__ import annotations

import re

RE = re.compile(r"^\s*(?P<pre>[A-Za-z]+)\s*(?P<a>\d+(?:[-.]\d+/\d+)?|\d+/\d+)\s*\"?\s*"
                r"(?:[xX×]\s*(?P<b>\d+(?:[.,]\d+)?(?:/\d+)?|\d+[-.]\d+/\d+)\s*(?P<u>mm|\")?)?\s*$")
FORMAS = {"Pipe": 0.25, "Channel": 0.02, "Angle": 0.02, "Box/Tube": 0.02, "Double Angle": 0.02, "Tee": 0.02}


def polegadas(txt: str) -> float | None:
    """"1-1/2" ou "1.1/2" → 1,5; "3/16" → 0,1875; "4" → 4."""
    m = re.fullmatch(r"(?:(\d+)[-.])?(\d+)/(\d+)|(\d+)", str(txt).strip())
    if not m:
        return None
    if m.group(4):
        return float(m.group(4))
    if float(m.group(3)) == 0:
        return None
    return float(m.group(1) or 0) + float(m.group(2)) / float(m.group(3))


def texto_pol(txt: str) -> str:
    """"1-1/2" → '1.1/2"' (como o SOLIDWORKS), "4" → '4"'."""
    return str(txt).strip().replace("-", ".") + '"'


def _fracao(mm: float) -> str | None:
    """Espessura em mm → fração de polegada (1/32) se bater a 1 %."""
    for d in (8, 16, 32):
        n = round(mm / 25.4 * d)
        if n > 0 and abs(n * 25.4 / d - mm) <= 0.01 * mm:
            from math import gcd
            g = gcd(n, d)
            return f'{n // g}/{d // g}"' if d // g > 1 else f'{n // g}"'
    return None


def _mm(v: float) -> str:
    from nucleo import idioma as I
    return f"{float(v):.4g}".replace(".", I.decimal()) + " mm"


def nominal(forma: str, perfil: str, t3: float, tw: float) -> str | None:
    """Medida nominal da seção ("Ø 4\" x 2 mm", "U 4\" x 1/8\"") ou None se o nome não confere."""
    tol = FORMAS.get(str(forma))
    m = RE.match(str(perfil or ""))
    if tol is None or not m or not t3 or t3 <= 0:
        return None
    a = polegadas(m.group("a"))
    if not a or abs(a * 25.4 - t3) > tol * t3:
        return None
    b, u = m.group("b"), m.group("u")
    if b and u == "mm":
        esp = _mm(float(b.replace(",", ".")))
    elif b:
        pb = polegadas(b)
        if pb is None or not tw or abs(pb * 25.4 - tw) > 0.02 * tw:
            return None
        esp = texto_pol(b)
    elif tw and tw > 0:
        esp = _fracao(tw) or _mm(tw)
    else:
        esp = None
    dim = f"Ø {texto_pol(m.group('a'))}" if forma == "Pipe" else f"{m.group('pre')} {texto_pol(m.group('a'))}"
    return f"{dim} x {esp}" if esp else dim
