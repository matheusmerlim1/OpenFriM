"""Cores dos padrões de carga, direções e graus de liberdade da árvore do estudo."""
from __future__ import annotations

CORES_PADRAO = ["#d81b60", "#1e88e5", "#43a047", "#fb8c00", "#8e24aa", "#00897b", "#f4511e", "#3949ab", "#7cb342",
                "#6d4c41", "#00acc1", "#5e35b1"]
DIRECOES_TELA = {"Gravidade (−Z)": "Gravity", "X global": "X", "−X global": "-X", "Y global": "Y", "−Y global": "-Y",
                 "Z global": "Z", "−Z global": "-Z"}     # −X/−Y/−Z (16/dez): mesma direção global, valor negativo


def nome_sinal(d: str) -> tuple[str, float]:
    """"-X" → ("X", −1); "X"/"Gravity" → (d, +1)."""
    return (d[1:], -1.0) if d.startswith("-") else (d, 1.0)


def texto_direcao(nome: str, valor: float) -> str:
    """Texto do combo para uma carga gravada (direção global + valor): X com valor negativo → "−X global"."""
    neg = valor < 0 and nome in ("X", "Y", "Z")
    return next(t for t, d in DIRECOES_TELA.items() if d == ("-" + nome if neg else nome))
GDL = ("U1", "U2", "U3", "R1", "R2", "R3")
