"""Linha do tempo das "cenas" do balão animado (17/dez: "muitas animações como mão francesa são bem genéricas, só
mostra o mouse se movendo clicando na linha, mas não mostra o que realmente faz"). Uma cena é uma lista de passos —
o cursor vai a um ponto, clica, e o resultado da ferramenta vai aparecendo por partes (viga, inclinada, pendural…),
cada parte com um nome e um progresso de 0 a 1. Sem Qt (testável à parte): o tempo vira o estado do quadro
(cursor, clicando?, progresso de cada parte, cliques dados, terminou?). O desenho de cada cena está nos módulos
interface.dica_cena_*; o registro, em interface.dica_cenas.

Passos:
    ("ir", x, y)            cursor anda até (x, y), em 0–1 da área do desenho (MOVER s)
    ("clique",)             clique no lugar (CLICAR s) — conta em ``cliques``
    ("mostra", nome, s)     a parte ``nome`` aparece em s segundos (progresso 0 → 1; antes 0, depois 1)
    ("espera", s)           nada muda (o cursor fica parado)
No fim, tudo fica parado SEGURAR s e a cena recomeça (laço)."""
from __future__ import annotations

from dataclasses import dataclass, field

MOVER = 0.55
CLICAR = 0.25
SEGURAR = 1.6
INICIO = (0.08, 0.95)


@dataclass(frozen=True)
class Cena:
    """Passos da cena (ver o docstring do módulo)."""
    passos: tuple
    inicio: tuple = INICIO
    cursor: bool = True                 # False: resultado que só muda na vista (o clique foi no ícone)


@dataclass
class Estado:
    """Quadro da cena num instante."""
    cur: tuple
    clicando: bool = False
    cliques: int = 0
    fim: bool = False
    prog: dict = field(default_factory=dict)

    def s(self, nome: str) -> float:
        """Progresso (0–1) da parte ``nome`` (0 se ainda não começou)."""
        return self.prog.get(nome, 0.0)

    def tem(self, nome: str) -> bool:
        """A parte ``nome`` já começou a aparecer?"""
        return self.prog.get(nome, 0.0) > 0.0


def _dur(passo) -> float:
    k = passo[0]
    if k == "ir":
        return passo[3] if len(passo) > 3 else MOVER
    if k == "clique":
        return CLICAR
    if k == "mostra":
        return float(passo[2])
    if k == "espera":
        return float(passo[1])
    raise ValueError(f"passo desconhecido: {passo!r}")


def duracao(c: Cena) -> float:
    """Duração de um laço (s)."""
    return sum(_dur(p) for p in c.passos) + SEGURAR


def nomes(c: Cena) -> list:
    """Partes da cena, na ordem em que aparecem."""
    return [p[1] for p in c.passos if p[0] == "mostra"]


def _suave(s: float) -> float:
    s = min(max(s, 0.0), 1.0)
    return s * s * (3 - 2 * s)


def estado(c: Cena, t: float) -> Estado:
    """Tempo t (s, repete em laço) → Estado do quadro."""
    t = t % duracao(c)
    cur, e = tuple(c.inicio), Estado(tuple(c.inicio))
    for passo in c.passos:
        d = _dur(passo)
        k = passo[0]
        if t < d:
            s = t / d if d > 0 else 1.0
            if k == "ir":
                alvo, u = (passo[1], passo[2]), _suave(s)
                e.cur = (cur[0] + (alvo[0] - cur[0]) * u, cur[1] + (alvo[1] - cur[1]) * u)
            elif k == "clique":
                e.cliques += 1
                e.clicando = True
            elif k == "mostra":
                e.prog[passo[1]] = max(s, 1e-3)
            return e
        t -= d
        if k == "ir":
            cur = (passo[1], passo[2])
            e.cur = cur
        elif k == "clique":
            e.cliques += 1
        elif k == "mostra":
            e.prog[passo[1]] = 1.0
    e.fim = True
    return e
