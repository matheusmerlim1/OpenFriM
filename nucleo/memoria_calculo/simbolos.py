"""Dicionário central dos símbolos das equações da memória (20/dez): símbolo do SMath → (nome na tela, significado,
unidade). A legenda "onde:" de cada equação sai daqui (texto próprio, sem copiar norma)."""
from __future__ import annotations

import re

FUNCOES = {"sqrt", "pi", "min", "max", "exp", "ln", "abs"}

_S = {
    "A": ("A", "área da seção", "mm²"), "A.g": ("Ag", "área bruta da seção", "mm²"),
    "A.e": ("Ae", "área efetiva (alma esbelta)", "mm²"), "A.ef": ("Aef", "área efetiva pela largura efetiva", "mm²"),
    "A.f": ("Af", "área da mesa comprimida", "mm²"), "b": ("b", "largura do elemento (parede)", "mm"),
    "b.ef": ("bef", "largura efetiva do elemento", "mm"), "c": ("c", "coeficiente c da AISC (1 para perfil I)", "—"),
    "d": ("d", "altura da seção", "mm"), "h.0": ("h0", "distância entre os centros das mesas", "mm"),
    "C.b": ("Cb", "fator de modificação do diagrama de momento", "—"),
    "C.c": ("Cc", "esbeltez que separa a flambagem elástica da inelástica", "—"),
    "C.m": ("Cm", "coeficiente de momento equivalente", "—"), "E": ("E", "módulo de elasticidade do aço", "MPa"),
    "F.a": ("Fa", "tensão admissível de compressão", "MPa"), "F.b": ("Fb", "tensão admissível de flexão", "MPa"),
    "F.bx": ("Fbx", "tensão admissível de flexão no eixo forte", "MPa"),
    "F.by": ("Fby", "tensão admissível de flexão no eixo fraco", "MPa"),
    "F.cr": ("Fcr", "tensão crítica de flambagem", "MPa"), "F.e": ("Fe", "tensão de flambagem elástica", "MPa"),
    "F.e'": ("F'e", "tensão de Euler dividida pelo coeficiente de segurança", "MPa"),
    "F.ex'": ("F'ex", "tensão de Euler (eixo forte) com coeficiente de segurança", "MPa"),
    "F.ey'": ("F'ey", "tensão de Euler (eixo fraco) com coeficiente de segurança", "MPa"),
    "F.t": ("Ft", "tensão admissível de tração", "MPa"), "F.y": ("Fy", "resistência ao escoamento do aço", "MPa"),
    "f.y": ("fy", "resistência ao escoamento do aço", "MPa"), "f.a": ("fa", "tensão axial atuante", "MPa"),
    "f.bx": ("fbx", "tensão de flexão atuante no eixo forte", "MPa"),
    "f.by": ("fby", "tensão de flexão atuante no eixo fraco", "MPa"),
    "I": ("I", "momento de inércia no eixo considerado", "mm⁴"),
    "I.x": ("Ix", "momento de inércia no eixo x", "mm⁴"), "J": ("J", "constante de torção", "mm⁴"),
    "K": ("K", "coeficiente de flambagem", "—"), "K.x": ("Kx", "coeficiente de flambagem no eixo x", "—"),
    "K.L": ("KL", "comprimento de flambagem", "mm"), "L": ("L", "comprimento da barra", "mm"),
    "L.x": ("Lx", "comprimento destravado no eixo x", "mm"),
    "L.b": ("Lb", "comprimento destravado lateralmente", "mm"), "L.c": ("Lc", "comprimento de flambagem", "mm"),
    "L.p": ("Lp", "comprimento limite da plastificação (FLT)", "mm"),
    "L.r": ("Lr", "comprimento limite da flambagem inelástica (FLT)", "mm"),
    "M.2": ("M2", "momento fletor em torno do eixo 2", "N·mm"), "M.3": ("M3", "momento fletor em torno do eixo 3",
                                                                        "N·mm"),
    "M.A": ("MA", "momento a 1/4 do trecho destravado", "kN·m"), "M.B": ("MB", "momento no meio do trecho", "kN·m"),
    "M.C": ("MC", "momento a 3/4 do trecho destravado", "kN·m"),
    "M.max": ("Mmax", "maior momento no trecho destravado", "kN·m"),
    "M.n": ("Mn", "momento resistente nominal", "kN·m"), "M.p": ("Mp", "momento de plastificação", "kN·m"),
    "M.pl": ("Mpl", "momento de plastificação", "kN·m"), "M.Rd": ("MRd", "momento resistente de cálculo", "kN·m"),
    "M.cx": ("Mcx", "momento resistente disponível no eixo forte", "kN·m"),
    "M.cy": ("Mcy", "momento resistente disponível no eixo fraco", "kN·m"),
    "M.rx": ("Mrx", "momento solicitante no eixo forte", "kN·m"),
    "M.ry": ("Mry", "momento solicitante no eixo fraco", "kN·m"),
    "M.xRd": ("Mx,Rd", "momento resistente de cálculo em x", "kN·m"),
    "M.xSd": ("Mx,Sd", "momento solicitante de cálculo em x", "kN·m"),
    "M.yRd": ("My,Rd", "momento resistente de cálculo em y", "kN·m"),
    "M.ySd": ("My,Sd", "momento solicitante de cálculo em y", "kN·m"),
    "N": ("N", "força de compressão da barra na combinação", "kN"),
    "N.Rd": ("NRd", "força axial resistente de cálculo", "kN"), "N.Sd": ("NSd", "força axial solicitante de cálculo",
                                                                         "kN"),
    "N.cRd": ("Nc,Rd", "força axial de compressão resistente de cálculo", "kN"),
    "N.tRd": ("Nt,Rd", "força axial de tração resistente de cálculo", "kN"),
    "N.e": ("Ne", "força axial de flambagem elástica", "kN"),
    "N.ex": ("Nex", "força axial de flambagem elástica em torno de x", "kN"),
    "P": ("P", "força axial", "N"), "P.c": ("Pc", "resistência axial disponível", "kN"),
    "P.n": ("Pn", "resistência axial nominal", "kN"), "P.r": ("Pr", "força axial solicitante", "kN"),
    "Q": ("Q", "fator de redução por flambagem local", "—"), "R.d": ("Rd", "resistência de cálculo", "—"),
    "R.k": ("Rk", "resistência característica", "—"), "S.x": ("Sx", "módulo resistente elástico no eixo x", "mm³"),
    "S.y": ("Sy", "módulo resistente elástico no eixo y", "mm³"), "W": ("W", "módulo resistente elástico", "mm³"),
    "W.ef": ("Wef", "módulo resistente elástico efetivo", "mm³"), "Z": ("Z", "módulo resistente plástico", "mm³"),
    "Z.x": ("Zx", "módulo resistente plástico no eixo x", "mm³"),
    "chi": ("χ", "fator de redução da compressão", "—"), "chi.FLT": ("χFLT", "fator de redução da FLT", "—"),
    "gamma": ("γ", "coeficiente de ponderação da resistência", "1,20 na compressão; 1,10 na flexão e tração"),
    "gamma.a1": ("γa1", "coeficiente de ponderação da resistência ao escoamento", "1,10"),
    "gamma.M": ("γM", "fator de material", "—"), "lambda": ("λ", "fator de carga do 1º modo de flambagem global",
                                                         "—"),
    "lambda.0": ("λ0", "índice de esbeltez reduzido", "—"),
    "lambda.p": ("λp", "esbeltez reduzida do elemento", "—"), "r": ("r", "raio de giração", "mm"),
    "r.b": ("rb", "raio de giração no plano da flexão", "mm"), "r.ts": ("rts", "raio de giração efetivo da FLT", "mm"),
    "r.y": ("ry", "raio de giração no eixo y", "mm"),
}


def descricao(simbolo: str) -> tuple[str, str] | None:
    """(símbolo na tela, "significado (unidade)") ou None se não está no dicionário."""
    e = _S.get(simbolo)
    return None if e is None else (e[0], f"{e[1]} ({e[2]})")


def tokens(expr: str) -> list[str]:
    """Símbolos da expressão do SMath, na ordem, sem repetir e sem funções."""
    out = []
    for t in re.findall(r"[A-Za-z][\w.]*'?", expr):
        if t not in FUNCOES and t not in out:
            out.append(t)
    return out


def simbolos_da_expressao(expr: str) -> list[tuple[str, str]]:
    return [d for d in (descricao(t) for t in tokens(expr)) if d]
