"""Dicionário central dos símbolos das equações da memória (20/dez): símbolo do SMath → (nome na tela, significado,
unidade). A legenda "onde:" de cada equação sai daqui (texto próprio, sem copiar norma)."""
from __future__ import annotations

import re

FUNCOES = {"sqrt", "pi", "min", "max", "exp", "ln", "abs", "atan", "sin", "cos"}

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

# seções desenvolvidas e perfil composto (20/dez) — passo a passo da NBR 8800 / NBR 14762 com os números
_S.update({
    "x.G": ("xG", "abscissa do centroide G", "mm"),
    "y.G": ("yG", "ordenada do centroide G", "mm"),
    "I.33": ("I33", "momento de inércia em torno do eixo 3", "mm⁴"),
    "I.22": ("I22", "momento de inércia em torno do eixo 2", "mm⁴"),
    "I.23": ("I23", "produto de inércia", "mm⁴"),
    "S.33sup": ("S33,sup", "módulo elástico, fibra superior", "mm³"),
    "S.33inf": ("S33,inf", "módulo elástico, fibra inferior", "mm³"),
    "S.22esq": ("S22,esq", "módulo elástico, fibra esquerda", "mm³"),
    "S.22dir": ("S22,dir", "módulo elástico, fibra direita", "mm³"),
    "y.p": ("yp", "posição da linha neutra plástica", "mm"),
    "x.p": ("xp", "posição da linha neutra plástica", "mm"),
    "Z.33": ("Z33", "módulo plástico em torno do eixo 3", "mm³"),
    "Z.22": ("Z22", "módulo plástico em torno do eixo 2", "mm³"),
    "y.i": ("yi", "LNP ao centroide da metade inferior", "mm"),
    "y.s": ("ys", "LNP ao centroide da metade superior", "mm"),
    "x.e": ("xe", "LNP ao centroide da metade esquerda", "mm"),
    "x.d": ("xd", "LNP ao centroide da metade direita", "mm"),
    "r.33": ("r33", "raio de giração em torno do eixo 3", "mm"),
    "r.22": ("r22", "raio de giração em torno do eixo 2", "mm"),
    "I.w": ("Iw", "momento de inércia principal máximo", "mm⁴"),
    "I.z": ("Iz", "momento de inércia principal mínimo", "mm⁴"),
    "r.z": ("rz", "raio de giração mínimo", "mm"),
    "alpha": ("α", "ângulo do eixo principal com o eixo 3", "graus"),
    "t.f": ("tf", "espessura da mesa", "mm"),
    "t.w": ("tw", "espessura da alma", "mm"),
    "b.m": ("bm", "largura na linha média das paredes", "mm"),
    "h.m": ("hm", "altura na linha média das paredes", "mm"),
    "b'": ("b′", "largura da mesa até a linha média da alma", "mm"),
    "h'": ("h′", "distância entre as linhas médias das mesas", "mm"),
    "C.w": ("Cw", "constante de empenamento", "mm⁶"),
    "e.o": ("e0", "centro de cisalhamento à linha média da alma", "mm"),
    "d.i": ("di", "diâmetro interno", "mm"),
    "D": ("D", "diâmetro externo", "mm"),
    "S": ("S", "módulo elástico", "mm³"),
    "t": ("t", "espessura da parede", "mm"),
    "A.m": ("Am", "área limitada pela linha média da célula", "mm²"),
    "s.t": ("Σℓ/t", "soma de comprimento/espessura das paredes da célula", "—"),
    "J.B": ("JB", "constante de torção da célula (Bredt)", "mm⁴"),
    "J.p": ("Jp", "soma das constantes de torção das partes abertas", "mm⁴"),
    "J.c": ("Jc", "parcela aberta das paredes da célula", "mm⁴"),
    "G": ("G", "módulo de elasticidade transversal", "MPa"),
    "nu": ("ν", "coeficiente de Poisson", "—"),
    "L.1": ("L1", "comprimento de flambagem na direção principal 1", "mm"),
    "L.2": ("L2", "comprimento de flambagem em torno do eixo 2", "mm"),
    "L.3": ("L3", "comprimento de flambagem em torno do eixo 3", "mm"),
    "L.z": ("Lz", "comprimento de flambagem por torção", "mm"),
    "N.e1": ("Ne1", "força de flambagem elástica na direção principal 1", "kN"),
    "N.e2": ("Ne2", "força de flambagem elástica em torno do eixo 2", "kN"),
    "N.e3": ("Ne3", "força de flambagem elástica em torno do eixo 3", "kN"),
    "N.ez": ("Nez", "força de flambagem elástica por torção", "kN"),
    "I.1": ("I1", "momento de inércia principal 1", "mm⁴"),
    "I.2": ("I2", "momento de inércia principal 2", "mm⁴"),
    "s.1": ("s1", "centro de cisalhamento ao centroide, direção 1", "mm"),
    "s.2": ("s2", "centro de cisalhamento ao centroide, direção 2", "mm"),
    "x.0": ("x0", "centro de cisalhamento ao centroide, em x", "mm"),
    "y.0": ("y0", "centro de cisalhamento ao centroide, em y", "mm"),
    "r.0": ("r0", "raio de giração polar em relação ao centro de cisalhamento", "mm"),
    "sigma": ("σ", "tensão no cálculo da largura efetiva", "MPa"),
    "k": ("k", "coeficiente de flambagem local", "—"),
    "Q.s": ("Qs", "fator de redução dos elementos AL", "—"),
    "Q.a": ("Qa", "fator de redução dos elementos AA", "—"),
    "M.e": ("Me", "momento fletor de flambagem lateral elástica", "kN·m"),
    "beta": ("β", "coeficiente de Wagner", "mm"),
    "M.r": ("Mr", "momento fletor no início do escoamento", "kN·m"),
    "M.FLT": ("MFLT", "momento resistente característico à FLT", "kN·m"),
    "lambda.FLT": ("λFLT", "esbeltez à FLT", "—"),
    "lambda.0FLT": ("λ0,FLT", "índice de esbeltez reduzido da FLT", "—"),
    "lambda.pFLT": ("λp,FLT", "esbeltez limite da plastificação (FLT)", "—"),
    "lambda.rFLT": ("λr,FLT", "esbeltez limite da flambagem inelástica (FLT)", "—"),
})
_PARTE = {"A": ("área da parte", "mm²"), "x": ("abscissa do centro da parte", "mm"),
          "y": ("ordenada do centro da parte", "mm"), "J": ("constante de torção da parte", "mm⁴")}


def descricao(simbolo: str) -> tuple[str, str] | None:
    """(símbolo na tela, "significado (unidade)") ou None se não está no dicionário."""
    e = _S.get(simbolo)
    m = re.fullmatch(r"([AxyJ])\.(\d+)", simbolo)
    if e is None and m:                                   # grandeza da parte k da decomposição (A.1, y.2, J.3…)
        nome, un = _PARTE[m.group(1)]
        from nucleo.idioma import t                       # traduzido aqui: no Word o modelo "área da parte {}"
        return f"{m.group(1)}{m.group(2)}", t(f"{nome} {m.group(2)}") + f" ({un})"   # levava a unidade junto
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


def onde(doc, expr: str, vistos: set | None = None):
    """Legenda das variáveis da equação: "onde:" e uma linha por símbolo (símbolo — significado (unidade)).
    vistos: símbolos já explicados no mesmo bloco (seção, barra) — só os novos entram; o conjunto é atualizado.
    Sem dependências (o passo a passo também roda na Referência e na web)."""
    sims = simbolos_da_expressao(expr)
    lista = getattr(doc, "lista_simbolos", None)
    if lista is not None:                     # Lista de símbolos no início (21/dez): junta lá, sem "onde:" aqui
        for s, desc in sims:
            lista.setdefault(s, desc)
        return
    if vistos is not None:
        sims = [(s, d) for s, d in sims if s not in vistos]
        vistos.update(s for s, _ in sims)
    if not sims:
        return
    doc.par("onde:", italico=True)
    for s, desc in sims:
        doc.par(f"{s} — {desc};")
