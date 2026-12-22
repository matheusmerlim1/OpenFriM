"""Lista dos tamanhos PARAMÉTRICOS usuais (polegadas e mm) por família — a do seletor de perfil
(interface/seletor_grupos) e a dos perfis vizinhos da Análise otimizada (nucleo/otimizacao/faixas). Sem Qt."""
from __future__ import annotations

from fractions import Fraction

from nucleo import trelica_perfis as TP


def pol(x: float) -> str:
    """Polegadas no formato dos nomes paramétricos: 1.5 → '1.1/2"', 0.125 → '1/8"', 3 → '3"'."""
    f = Fraction(x).limit_denominator(64)
    inteiro, resto = divmod(f, 1)
    if not resto:
        return f'{int(inteiro)}"'
    fr = f"{resto.numerator}/{resto.denominator}"
    return f'{int(inteiro)}.{fr}"' if inteiro else f'{fr}"'


def parametricos() -> list[str]:
    """Tamanhos paramétricos usuais (polegadas e mm), por família — a lista do seletor; qualquer outro se digita."""
    ts = (1 / 8, 3 / 16, 1 / 4, 5 / 16, 3 / 8, 1 / 2)
    out = []
    for b in (3 / 4, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6):
        for t in ts:
            if t <= b / 4 + 1e-9:
                out += [f"L {pol(b)}x{pol(t)}", f"2L {pol(b)}x{pol(t)}", f"2LU {pol(b)}x{pol(t)}"]
    for d, b in ((2, 1), (3, 1.5), (4, 1.5), (4, 2), (5, 2), (6, 2), (6, 3), (8, 2.5), (8, 3), (10, 3)):
        out += [f"U {pol(d)}x{pol(b)}x{pol(t)}" for t in ts[:4] if t <= b / 4 + 1e-9]
    out += [f"SHS {b}x{t:g}" for b in (20, 25, 30, 40, 50, 60, 70, 80, 100) for t in (2, 3, 4, 5, 6) if t <= b / 8]
    out += [f"RHS {d}x{b}x{t:g}" for d, b in ((40, 20), (50, 30), (60, 40), (80, 40), (100, 50), (120, 60),
                                                 (150, 100)) for t in (2, 3, 4, 5, 6) if t <= b / 8]
    out += [f"TUBO {d}x{t:g}" for d, t in ((21.3, 2.6), (26.7, 2.9), (33.4, 3.4), (42.2, 3.6), (48.3, 3.2),
                                           (48.3, 3.7), (60.3, 3.9), (73, 5.2), (88.9, 5.5), (114.3, 6))]
    out += [f"CHATA {b}x{t}" for b in (25, 32, 38, 50, 63, 75, 100) for t in (3, 5, 6, 8, 10, 12) if t <= b / 3]
    out += [f"BARRA {pol(d)}" for d in (3 / 8, 1 / 2, 5 / 8, 3 / 4, 1)]
    out += [n for n in TP.EXEMPLOS if n not in out]
    return out
