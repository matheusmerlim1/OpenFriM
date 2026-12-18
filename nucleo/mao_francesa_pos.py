"""Posição de cada pendural (e de cada cabo) da mão francesa por distância OU por coordenada (pedido de 18/dez:
"ajustar a posição de cada pendural, não dá pra colocar coordenadas").

O texto continua sendo "mm a partir da torre" ("600; 1200"), como sempre foi gravado (modelos antigos abrem igual),
e agora aceita também um ponto global entre parênteses em qualquer entrada: "600; (1500, -200, 3000); 2400". O
ponto é projetado no eixo do braço (raiz R0 na torre, direção horizontal d — nucleo.mao_francesa.braco): a
distância é a componente ao longo de d; o que sobra é o desvio do eixo (avisado no painel quando passa de ~1 Ø de
tubo, mas a projeção vale do mesmo jeito). O ponto de um pendural é onde ele encontra o eixo da viga, na 1ª mão
francesa: R0 + d·x."""
from __future__ import annotations

import re

import numpy as np

_PAR = re.compile(r"\(([^()]*)\)")


def ponto(R0, d, x: float) -> np.ndarray:
    """Ponto global (mm) a `x` mm da torre no eixo do braço."""
    return np.asarray(R0, float) + np.asarray(d, float) * float(x)


def projetar(R0, d, p) -> tuple[float, float]:
    """Ponto global p → (distância da torre ao longo do braço, desvio do eixo), ambos em mm."""
    r = np.asarray(p, float) - np.asarray(R0, float)
    dd = np.asarray(d, float)
    x = float(r @ dd)
    return x, float(np.linalg.norm(r - dd * x))


def _num(txt: str, oque: str) -> float:
    try:
        return float(txt.strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{oque} '{txt.strip()}' não é número") from None


def _triplo(txt: str) -> np.ndarray:
    """"1500, -200, 3000" | "1500; -200; 3000" | "1500 -200 3000" | "1500,5, -200, 3000" → [x, y, z]."""
    s = txt.strip()
    for partes in (s.split(";"), re.split(r",\s+|\s+", s), s.split(",")):
        partes = [q for q in partes if q.strip()]
        if len(partes) == 3:
            return np.array([_num(q, "coordenada") for q in partes])
    raise ValueError(f"ponto '({s})' precisa de 3 coordenadas X, Y, Z (mm)")


def entradas(txt) -> list:
    """Texto → lista de entradas: float (mm da torre) ou np.ndarray (ponto X, Y, Z). Separa por ; ou espaço fora
    dos parênteses; vírgula fora dos parênteses = decimal."""
    s = str(txt or "")
    pontos: list = []

    def guardar(mt):
        pontos.append(_triplo(mt.group(1)))
        return f" \x00{len(pontos) - 1} "

    s = _PAR.sub(guardar, s)
    if "(" in s or ")" in s:
        raise ValueError("parêntese sem par na lista de posições")
    out: list = []
    for tok in s.replace(";", " ").split():
        if tok.startswith("\x00"):
            out.append(pontos[int(tok[1:])])
            continue
        v = _num(tok, "posição")
        if v <= 0:
            raise ValueError(f"posição {v:g} mm inválida (mm a partir da torre, maior que zero)")
        out.append(v)
    return out


def resolver(txt, R0, d) -> list[tuple[float, float]]:
    """Texto → [(mm da torre, desvio do eixo em mm)] na ordem digitada (desvio 0 para distância digitada)."""
    out = []
    for e in entradas(txt):
        if isinstance(e, np.ndarray):
            x, dv = projetar(R0, d, e)
            if x <= 0:
                raise ValueError(f"o ponto ({', '.join(f'{c:g}' for c in e)}) fica atrás da torre")
            out.append((x, dv))
        else:
            out.append((float(e), 0.0))
    return out


def posicoes(txt, R0, d) -> list[float]:
    """Só as distâncias (mm da torre) — o que a geometria usa."""
    return [x for x, _ in resolver(txt, R0, d)]


def aviso_desvio(x: float, desvio: float, D: float, oque: str = "pendural") -> str:
    """Linha de aviso quando o ponto digitado/clicado está a mais de ~1 Ø de tubo do eixo ("" se não está)."""
    if desvio <= max(float(D), 1.0):
        return ""
    return (f"Atenção: o ponto do {oque} a {x:.0f} mm está a {desvio:.0f} mm do eixo do braço — "
            "usada a projeção no eixo.")


def avisos(txt, R0, d, D: float, oque: str = "pendural") -> list[str]:
    """Avisos de desvio de todas as entradas do texto (lista vazia se o texto é inválido — o erro aparece pela
    geometria)."""
    try:
        res = resolver(txt, R0, d)
    except ValueError:
        return []
    return [a for a in (aviso_desvio(x, dv, D, oque) for x, dv in res) if a]


def texto(xs) -> str:
    """[600.0, 1250.5] → "600; 1250.5" (o formato que o campo e os modelos antigos usam)."""
    return "; ".join(f"{round(float(x), 1):g}" for x in xs)


def mais_proximo_no_eixo(a, b, R0, d) -> tuple[float, float]:
    """Raio do clique (a → b, pontos do mundo) × eixo do braço → (mm da torre do ponto do eixo mais perto do raio,
    distância entre o raio e o eixo nesse ponto)."""
    a, b, R0, d = (np.asarray(v, float) for v in (a, b, R0, d))
    u = b - a
    w0 = R0 - a
    A, B, C = float(u @ u), float(u @ d), float(d @ d)
    Dd, E = float(u @ w0), float(d @ w0)
    den = A * C - B * B
    if abs(den) < 1e-12 * max(A * C, 1.0):                      # raio paralelo ao eixo
        return 0.0, float(np.linalg.norm(np.cross(w0, u)) / np.sqrt(A))
    s = (B * Dd - A * E) / den                                   # parâmetro no eixo (x, já que |d| = 1)
    tr = (C * Dd - B * E) / den                                  # parâmetro no raio
    return float(s), float(np.linalg.norm((R0 + d * s) - (a + u * tr)))
