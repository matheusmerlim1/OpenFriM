"""Base das animações específicas dos campos (23/dez: "as animações têm que ser específicas de cada modelo. se estou
vendo um pilar de concreto a animação deve mostrar as dimensões de um pilar de concreto mudando").

Cada tipo de campo desenha num Quadro (interface.dica_quadro) — textos que encolhem em vez de cortar e ficam
guardados — e marca a cota do campo em foco com destacar(): o valor dela vai em q.destaque, que os testes conferem
mudar com o tempo. ULTIMO = o quadro do último desenho (testes)."""
from __future__ import annotations

import math

from interface.dica_cena import Estado
from interface.dica_cena_util import cota
from interface.dica_quadro import Quadro

CICLO = 3.0
ULTIMO: Quadro | None = None


def fase(t: float) -> float:
    """0 → 1 → 0 suave a cada CICLO segundos."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * (t % CICLO) / CICLO)


def degrau(t: float, n: int, passo: float = 1.1) -> int:
    """0, 1, … n-1 trocando a cada `passo` segundos."""
    return int(t / passo) % n


def quadro(p, W: int, H: int) -> Quadro:
    """Quadro para o desenho do campo (sem fundo nem borda: dica_campo_anim.desenhar já faz)."""
    global ULTIMO
    q = Quadro(p, W, H, Estado((0.0, 0.0)))
    q.destaque = None
    ULTIMO = q
    return q


def destacar(q, a, b, txt: str, lado: float = -10.0, cor: str = "#c51162"):
    """Cota do campo em foco (a mesma das cotas dos outros campos, mas é esta que muda)."""
    q.destaque = txt
    return cota(q, a, b, txt, lado, cor)


def mm(v: float) -> str:
    return f"{v:.0f}"


def dec(v: float, n: int = 2) -> str:
    return f"{v:.{n}f}".replace(".", ",")


def campo(func):
    """Adapta func(q, t) ao formato dos tipos de interface.dica_campo_anim: (p, W, H, t)."""
    def tipo(p, W, H, t):
        func(quadro(p, W, H), t)
    tipo.__doc__ = func.__doc__
    return tipo
