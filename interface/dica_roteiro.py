"""Roteiro das mini animações das dicas (pedido de 16/dez): ao parar o mouse num ícone, um balão mostra o cursor
usando a ferramenta — ex.: na Linha, clica em dois pontos e a linha aparece. Sem Qt (testável à parte): cada roteiro
diz onde o cursor clica (coordenadas 0–1 da área do desenho) e o que já existe antes (linhas de fundo); o tempo vira
(posição do cursor, cliques já dados, clicando agora?)."""
from __future__ import annotations

from dataclasses import dataclass

MOVER = 0.7          # s do cursor até o próximo alvo
CLICAR = 0.25        # s do clique (o círculo do clique aparece)
SEGURAR = 1.3        # s com o resultado parado antes de recomeçar
PASSAR = 1.0         # s parado SEM clicar (ex.: Cortar — o trecho que sai fica vermelho antes do clique)
INICIO = (0.06, 0.94)


@dataclass(frozen=True)
class Roteiro:
    alvos: tuple                        # ((x, y), ...) onde o cursor clica, em 0–1
    fundo: tuple = ()                   # linhas que já existem: ((x0, y0, x1, y1), ...)
    passar: int = 0                     # os primeiros alvos só param o cursor (sem clique)


def duracao(r: Roteiro) -> float:
    return len(r.alvos) * MOVER + r.passar * PASSAR + (len(r.alvos) - r.passar) * CLICAR + SEGURAR


def cliques(r: Roteiro) -> tuple:
    """Alvos que são clique de verdade (sem os de só passar o mouse)."""
    return tuple(r.alvos[r.passar:])


def _suave(s: float) -> float:
    s = min(max(s, 0.0), 1.0)
    return s * s * (3 - 2 * s)


def estado(r: Roteiro, t: float):
    """Tempo t (s, repete em laço) → (cursor (x, y), nº de cliques já dados, clicando agora, terminou). Os cliques
    contam só os alvos depois dos de ``passar``."""
    t = t % duracao(r)
    ant = INICIO
    for k, alvo in enumerate(r.alvos):
        if t < MOVER:
            s = _suave(t / MOVER)
            return (ant[0] + (alvo[0] - ant[0]) * s, ant[1] + (alvo[1] - ant[1]) * s), max(k - r.passar, 0), False, False
        t -= MOVER
        n = max(k - r.passar, 0)
        if k < r.passar:                                       # só passa o mouse: espera sem clicar
            if t < PASSAR:
                return tuple(alvo), n, False, False
            t -= PASSAR
        else:
            if t < CLICAR:
                return tuple(alvo), n + 1, True, False
            t -= CLICAR
        ant = alvo
    return tuple(r.alvos[-1]), len(r.alvos) - r.passar, False, True


H = 0.62              # altura da linha de exemplo
ROTEIROS: dict[str, Roteiro] = {
    "linha": Roteiro(((0.15, H), (0.85, H))),
    "linha_centro": Roteiro(((0.15, 0.75), (0.85, 0.3))),
    "linha_meio": Roteiro(((0.5, 0.55), (0.85, 0.3))),
    "retangulo": Roteiro(((0.18, 0.75), (0.82, 0.28))),
    "ret_centro": Roteiro(((0.5, 0.52), (0.82, 0.25))),
    "ret_3p": Roteiro(((0.2, 0.7), (0.6, 0.3), (0.82, 0.5))),
    "circulo": Roteiro(((0.5, 0.52), (0.72, 0.3))),
    "arco_centro": Roteiro(((0.5, 0.65), (0.78, 0.65), (0.22, 0.65))),
    "arco_3p": Roteiro(((0.18, 0.7), (0.82, 0.7), (0.5, 0.25))),
    "arco_tangente": Roteiro(((0.45, 0.7), (0.85, 0.3)), fundo=((0.1, 0.7, 0.45, 0.7),)),
    "ponto": Roteiro(((0.55, H),), fundo=((0.12, H, 0.88, H),)),
    "dividir": Roteiro(((0.55, H),), fundo=((0.12, H, 0.88, H),)),
    "tesoura": Roteiro(((0.72, 0.5), (0.72, 0.5), (0.3, 0.15)), passar=1,
                       fundo=((0.1, 0.5, 0.9, 0.5), (0.45, 0.15, 0.45, 0.85))),
    "aparar": Roteiro(((0.72, 0.5), (0.72, 0.5), (0.3, 0.15)), passar=1,      # clique + arrasto (sem o Cortar)
                      fundo=((0.1, 0.5, 0.9, 0.5), (0.45, 0.15, 0.45, 0.85))),
    "estender": Roteiro(((0.45, 0.5),), fundo=((0.1, 0.5, 0.5, 0.5), (0.85, 0.15, 0.85, 0.85))),
    "cota": Roteiro(((0.5, H), (0.5, 0.3)), fundo=((0.15, H, 0.85, H),)),
    "selecionar": Roteiro(((0.5, H),), fundo=((0.15, H, 0.85, H),)),
    "membro": Roteiro(((0.5, H),), fundo=((0.15, H, 0.85, H),)),
    "trelica": Roteiro(((0.5, 0.55),), fundo=((0.1, 0.55, 0.9, 0.55),)),
    "contrav": Roteiro(((0.25, 0.5), (0.75, 0.5)), fundo=((0.25, 0.15, 0.25, 0.85), (0.75, 0.15, 0.75, 0.85))),
    "torre": Roteiro(((0.5, 0.82),), fundo=((0.3, 0.82, 0.7, 0.82),)),
    "andaime": Roteiro(((0.5, 0.82),), fundo=((0.15, 0.82, 0.85, 0.82),)),
    "fixacao": Roteiro(((0.2, 0.7),), fundo=((0.2, 0.7, 0.8, 0.3),)),
    "forca": Roteiro(((0.8, 0.3),), fundo=((0.2, 0.7, 0.8, 0.3),)),
    "distribuida": Roteiro(((0.5, H),), fundo=((0.15, H, 0.85, H),)),
    "deslocar": Roteiro(((0.5, H), (0.5, 0.35)), fundo=((0.15, H, 0.85, H),)),
    "incluir_tubo": Roteiro(((0.25, 0.8), (0.75, 0.25)), fundo=((0.25, 0.1, 0.25, 0.9), (0.75, 0.1, 0.75, 0.9))),
    "remover_tubo": Roteiro(((0.5, 0.5),), fundo=((0.25, 0.1, 0.25, 0.9), (0.75, 0.1, 0.75, 0.9),
                                                    (0.25, 0.9, 0.75, 0.1))),
    "tubo": Roteiro(((0.5, H),), fundo=((0.15, H, 0.85, H),)),
    "cabo": Roteiro(((0.5, 0.15), (0.5, 0.75)), fundo=((0.2, 0.15, 0.8, 0.15),)),
    "link": Roteiro(((0.35, 0.5), (0.65, 0.5)), fundo=((0.1, 0.5, 0.35, 0.5), (0.65, 0.5, 0.9, 0.5))),
    "espelhar": Roteiro(((0.3, 0.4),), fundo=((0.5, 0.1, 0.5, 0.9), (0.15, 0.7, 0.4, 0.3))),
    "animar": Roteiro(((0.5, 0.5),), fundo=((0.1, 0.45, 0.9, 0.45),)),
}


def tem_demo(chave: str | None) -> bool:
    return bool(chave) and chave in ROTEIROS


from interface.dica_roteiro_extra import ROTEIROS_EXTRA  # noqa: E402 — os demais ícones (16/dez)

ROTEIROS.update(ROTEIROS_EXTRA)
