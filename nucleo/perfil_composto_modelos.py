"""Modelos prontos de perfil composto (nucleo.perfil_composto): só preenchem as partes — tudo continua editável.

Convenções das partes (nucleo.perfil_3d / perfil_editavel): cantoneira com o talão em (+x, −y) — aba horizontal
embaixo, aba vertical à direita; U com o dorso em −x e as abas para +x; I centrado. A posição (x, y) de cada parte é
a do centro da caixa dela.
"""
from __future__ import annotations

import numpy as np

from . import perfil_composto as PC


def _caixa(base: dict) -> tuple[float, float, dict]:
    """Largura, altura e seção do perfil base (sem posição)."""
    s = PC.secao_parte(PC.normalizar(base))
    rs = PC.aneis_parte(PC.normalizar(base), s)
    tudo = np.vstack(rs)
    b, d = tudo.max(axis=0) - tudo.min(axis=0)
    return float(b), float(d), s


def _parte(base: dict, x=0.0, y=0.0, rot=0.0, espelho=False) -> dict:
    p = {k: v for k, v in base.items() if k in ("perfil", "forma", "dims")}
    return PC.normalizar({**p, "x": round(x, 4), "y": round(y, 4), "rot": rot, "espelho": espelho})


def u_de_cantoneiras(base: dict) -> list[dict]:
    """2 cantoneiras soldadas pelas pontas das abas horizontais: um U de alma 2b, abas d para cima."""
    b, _, _ = _caixa(base)
    return [_parte(base, -b / 2, 0, espelho=True), _parte(base, b / 2, 0)]


def cantoneiras_costas(base: dict, g: float = 0.0) -> list[dict]:
    """2L costas com costas: abas verticais afastadas g (chapa de ligação/presilhas), abas horizontais para fora."""
    b, _, _ = _caixa(base)
    return [_parte(base, -(g / 2 + b / 2), 0), _parte(base, g / 2 + b / 2, 0, espelho=True)]


def caixao_cantoneiras(base: dict) -> list[dict]:
    """2 cantoneiras formando caixão: a 2ª girada 180°, apoiada na aba horizontal da 1ª (caixão b × (d + tf))."""
    _, _, s = _caixa(base)
    tf = float(s.get("tf", 0) or 0)
    return [_parte(base, 0, -tf / 2), _parte(base, 0, tf / 2, rot=180)]


def caixao_u(base: dict, modo: str = "abas", g: float = 0.0) -> list[dict]:
    """2 U: "abas" = pontas das abas soldadas (caixão 2b × d); "costas" = dorso com dorso, afastados g."""
    b, _, _ = _caixa(base)
    if modo == "abas":
        return [_parte(base, -b / 2, 0), _parte(base, b / 2, 0, espelho=True)]
    return [_parte(base, -(g / 2 + b / 2), 0, espelho=True), _parte(base, g / 2 + b / 2, 0)]


def i_mais_chapa(base: dict, largura: float, espessura: float, lado: str = "cima") -> list[dict]:
    """I com chapa soldada na mesa (cima ou baixo), centrada."""
    _, d, _ = _caixa(base)
    if largura <= 0 or espessura <= 0:
        raise ValueError("chapa: largura e espessura > 0")
    y = (d + espessura) / 2 * (1 if lado == "cima" else -1)
    chapa = {"forma": "R", "dims": {"d": float(espessura), "bf": float(largura)}}
    return [_parte(base), _parte(chapa, 0, y)]


def u_cantoneira_por_cima(base: str) -> list[dict]:
    """U com a alma em cima (abas para baixo) e cantoneira girada 45° por cima, vértice para cima, as duas pontas
    apoiadas na face de cima da alma (banzo superior de treliça). base = "U … + L …"."""
    u_txt, _, l_txt = str(base).partition("+")
    if not l_txt.strip():
        raise ValueError('informe "U … + L …" (ex.: U 3"x1/8" + L 1.1/2"x1/8")')
    u = {k: v for k, v in PC.de_rotulo(u_txt.strip()).items()}
    c = {k: v for k, v in PC.de_rotulo(l_txt.strip()).items()}
    _, d, _ = _caixa(u)                                       # largura da U deitada = d; altura da caixa = bf
    bu = _caixa({**u, "rot": 270})[1]
    rs = PC.aneis_parte(PC.normalizar({**c, "rot": 135}))
    y = bu / 2 - float(np.vstack(rs)[:, 1].min())             # ponto mais baixo da cantoneira na face da alma
    return [_parte(u, 0, 0, rot=270), _parte(c, 0, y, rot=135)]


# nome na tela → (função, rótulo do perfil base, usa afastamento?, exemplo de base)
MODELOS = {
    "2 cantoneiras pelas pontas (U)": (u_de_cantoneiras, "Cantoneira", False, 'L 1.1/2"x1/8"'),
    "2 cantoneiras costas com costas (2L)": (cantoneiras_costas, "Cantoneira", True, 'L 1.1/2"x1/8"'),
    "2 cantoneiras formando caixão": (caixao_cantoneiras, "Cantoneira", False, 'L 2"x3/16"'),
    "2 U formando caixão (pelas abas)": (lambda b, g=0.0: caixao_u(b, "abas"), "U", False, 'U 4"x2"x1/4"'),
    "2 U costas com costas": (lambda b, g=0.0: caixao_u(b, "costas", g), "U", True, 'U 4"x2"x1/4"'),
    "I + chapa na mesa": (None, "I", False, "W200X26.6"),
    "U + cantoneira por cima (vértice para cima)": ("u+l", "U + L", False, 'U 3"x1/8" + L 1.1/2"x1/8"'),
}


def aplicar(modelo: str, base: str, g: float = 0.0, chapa: tuple[float, float] | None = None) -> list[dict]:
    """Partes do modelo pronto com o perfil base (nome do catálogo ou paramétrico). chapa = (largura, espessura)
    do "I + chapa" (padrão: largura da mesa × 10 mm)."""
    fn, _, usa_g, _ = MODELOS[modelo]
    if fn == "u+l":
        return u_cantoneira_por_cima(base)
    b = PC.de_rotulo(base)
    if fn is None:
        if chapa is None:
            bf, _, _ = _caixa(b)
            chapa = (bf, 10.0)
        return i_mais_chapa(b, *chapa)
    return fn(b, g) if usa_g else fn(b)
