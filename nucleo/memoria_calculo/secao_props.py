"""Propriedades geométricas desenvolvidas das seções, para a memória de cálculo (19/dez).

A seção é decomposta em retângulos (U, L, I, caixão, retangular) ou tratada como coroa circular (tubo). As contas
saem passo a passo, com os valores substituídos: área, centroide, momentos de inércia (Steiner), módulos elásticos,
linha neutra plástica e módulo plástico, raios de giração, constante de torção J e empenamento Cw.
Os cantos arredondados (raios de laminação e dobra) são desprezados. Por isso a memória mostra, ao lado, o valor
do modelo para comparação.

Eixos (como no SAP2000): o eixo 3 é horizontal no desenho e o eixo 2 é vertical. I33 = ∫y²dA (maior inércia
de U e I) e I22 = ∫x²dA. Unidades: mm.
J de seção aberta: Σ (b·t³/3)·(1 − 0,63·t/b), por chapa — a mesma regra do SAP2000 para perfis de chapa.
Cw: U → AISC Design Guide 9; I → Iy·h0²/4; L → 0 (os ramos se cruzam no centro de cisalhamento).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from nucleo.memoria_calculo.documento import _n

BEER = "Beer & Johnston, Mecânica Vetorial para Engenheiros: Estática"
BEER_MM = "Beer & Johnston, Mecânica dos Materiais"
ROARK = "Roark's Formulas for Stress and Strain (Young & Budynas), torção"
DG9 = "AISC Design Guide 9 – Torsional Analysis of Structural Steel Members (Seaburg & Carter, 1997)"
REFERENCIAS = [BEER, BEER_MM, ROARK, DG9]
FORMAS = ("Pipe", "Channel", "Angle", "I/Wide Flange", "Box/Tube", "Rectangular", "General")


@dataclass
class Ret:
    """Retângulo da decomposição: canto inferior esquerdo (x0, y0), largura b (em x) e altura h (em y).
    sinal = −1 para o furo (miolo do caixão)."""
    nome: str
    x0: float
    y0: float
    b: float
    h: float
    sinal: int = 1

    @property
    def A(self):
        return self.sinal * self.b * self.h

    @property
    def xc(self):
        return self.x0 + self.b / 2

    @property
    def yc(self):
        return self.y0 + self.h / 2


@dataclass
class Desenvolvimento:
    forma: str
    descricao: str
    partes: list = field(default_factory=list)          # [Ret]
    linhas: list = field(default_factory=list)          # tabela das partes (texto)
    passos: list = field(default_factory=list)          # ("txt", str) | ("eq", str)
    valores: dict = field(default_factory=dict)         # chave do SAP2000 → valor calculado
    tubo: tuple | None = None                           # (D, t)
    cotas: dict = field(default_factory=dict)           # para o desenho
    poligonos: list = field(default_factory=list)       # perfil composto: anéis de cada parte (contorno real)
    nomes: list = field(default_factory=list)           # perfil composto: nome de cada parte
    linhas_media: list = field(default_factory=list)    # perfil composto: linha média de cada célula fechada

    def txt(self, s):
        self.passos.append(("txt", s))

    def eq(self, s):
        self.passos.append(("eq", s))


def _soma(termos, casas=1):
    return " + ".join(f"({_n(t, casas)})" if t < 0 else _n(t, casas) for t in termos)


def _momento_plano(partes, eixo: str) -> tuple[float, float]:
    """Linha neutra plástica (divide a área ao meio), módulo plástico Z = ∫|y − yp|dA e distância da LNP ao
    centroide da metade de baixo — exatos para retângulos."""
    lo = [(r.y0, r.y0 + r.h, r.b, r.sinal) if eixo == "y" else (r.x0, r.x0 + r.b, r.h, r.sinal) for r in partes]
    A = sum(s * w * (b - a) for a, b, w, s in lo)

    def abaixo(c):
        return sum(s * w * (min(max(c, a), b) - a) for a, b, w, s in lo)
    a_, b_ = min(x[0] for x in lo), max(x[1] for x in lo)
    for _ in range(200):
        c = (a_ + b_) / 2
        a_, b_ = (c, b_) if abaixo(c) < A / 2 else (a_, c)
    yp = (a_ + b_) / 2

    def G(y):
        return (y - yp) * abs(y - yp) / 2
    Z = sum(s * w * (G(b) - G(a)) for a, b, w, s in lo)
    baixo = sum(s * w * ((yp - a) ** 2 - (yp - min(b, yp)) ** 2) / 2 for a, b, w, s in lo if a < yp)
    return yp, Z, baixo / (A / 2)          # c = distância da LNP ao centroide da metade de baixo


def _j_chapa(b, t):
    b, t = max(b, t), min(b, t)
    return b * t**3 / 3 * (1 - 0.63 * t / b)


def _partes(s: dict) -> tuple[str, list]:
    f = s["Shape"]
    d, bf = s["t3"], s.get("t2", 0.0)
    tf, tw = s.get("tf", 0.0), s.get("tw", 0.0)
    bfb, tfb = s.get("t2b") or bf, s.get("tfb") or tf
    if f == "Channel":
        return ("mesas e alma (alma nas costas, mesas para a direita)",
                [Ret("Mesa inferior", 0, 0, bfb, tfb), Ret("Alma", 0, tfb, tw, d - tf - tfb), Ret("Mesa superior", 0, d - tf, bf, tf)])
    if f == "Angle":
        return ("aba horizontal (inteira) e aba vertical (acima dela)",
                [Ret("Aba horizontal", 0, 0, bf, tf), Ret("Aba vertical", 0, tf, tw, d - tf)])
    if f == "I/Wide Flange":
        x = (max(bf, bfb) - tw) / 2
        return ("mesas e alma", [Ret("Mesa inferior", (max(bf, bfb) - bfb) / 2, 0, bfb, tfb),
                                 Ret("Alma", x, tfb, tw, d - tf - tfb), Ret("Mesa superior", (max(bf, bfb) - bf) / 2, d - tf, bf, tf)])
    if f == "Box/Tube":
        return ("retângulo externo menos o miolo", [Ret("Externo", 0, 0, bf, d), Ret("Miolo", tw, tf, bf - 2 * tw, d - 2 * tf, -1)])
    if f == "Rectangular":
        return ("retângulo cheio", [Ret("Seção", 0, 0, bf, d)])
    raise ValueError(f)


def desenvolver(s: dict) -> Desenvolvimento | None:
    """Contas da seção (dicionário do SAP2000: Shape, t3, t2, tf, tw…; General = perfil composto, pelas partes).
    None = forma sem desenvolvimento."""
    f = s.get("Shape")
    if f not in FORMAS:
        return None
    if f == "Pipe":
        return _tubo(s)
    if f == "General":                                   # só o perfil composto (com as partes) tem desenvolvimento
        from nucleo.memoria_calculo.secao_composto import desenvolver as composto
        return composto(s) if s.get("Composto") else None
    desc, P = _partes(s)
    dv = Desenvolvimento(f, desc, P)
    dv.cotas = {k: s.get(k) for k in ("t3", "t2", "tf", "tw")}
    A = sum(r.A for r in P)
    xg = sum(r.A * r.xc for r in P) / A
    yg = sum(r.A * r.yc for r in P) / A
    for k, r in enumerate(P, 1):
        dy, dx = r.yc - yg, r.xc - xg
        dv.linhas.append([f"{k} – {r.nome}" + (" (furo)" if r.sinal < 0 else ""), r.b, r.h, r.A, r.xc, r.yc,
                          r.sinal * r.b * r.h**3 / 12, r.A * dy**2, r.sinal * r.h * r.b**3 / 12, r.A * dx**2])
    ids = range(1, len(P) + 1)
    dv.txt("Área — soma das partes (o miolo entra com sinal negativo) [" + BEER + ", cap. 5]:")
    dv.eq("A = " + " + ".join(f"A.{k}" for k in ids) + f" = {_soma([r.A for r in P])} = {_n(A, 1)}'mm^2")
    dv.txt("Centroide G, medido a partir do canto inferior esquerdo do retângulo que envolve a seção [" + BEER + ", cap. 5]:")
    dv.eq("x.G = (" + " + ".join(f"A.{k}*x.{k}" for k in ids) + ")/A = ("
          + " + ".join(f"{_n(r.A, 1)}*{_n(r.xc, 3)}" for r in P) + f")/{_n(A, 1)} = {_n(xg, 3)}'mm")
    dv.eq("y.G = (" + " + ".join(f"A.{k}*y.{k}" for k in ids) + ")/A = ("
          + " + ".join(f"{_n(r.A, 1)}*{_n(r.yc, 3)}" for r in P) + f")/{_n(A, 1)} = {_n(yg, 3)}'mm")
    I33 = sum(l[6] + l[7] for l in dv.linhas)
    I22 = sum(l[8] + l[9] for l in dv.linhas)
    I23 = sum(r.A * (r.xc - xg) * (r.yc - yg) for r in P)
    dv.txt("Momentos de inércia pelo teorema dos eixos paralelos (Steiner), I = Σ (I próprio + A·d²), com "
           "I próprio = b·h³/12 (eixo 3) ou h·b³/12 (eixo 2) e d = distância do centro da parte ao centroide G [" + BEER + ", cap. 9]:")
    dv.eq(f"I.33 = {' + '.join(f'({_n(l[6], 0)} + {_n(l[7], 0)})' for l in dv.linhas)} = {_n(I33, 0)}'mm^4")
    dv.eq(f"I.22 = {' + '.join(f'({_n(l[8], 0)} + {_n(l[9], 0)})' for l in dv.linhas)} = {_n(I22, 0)}'mm^4")
    ymax, xmax = max(r.y0 + r.h for r in P), max(r.x0 + r.b for r in P)
    dv.txt("Módulos elásticos — S = I / distância do centroide à fibra mais afastada [" + BEER_MM + "; S na AISC 360-16, F2 a F6]:")
    St, Sb = I33 / (ymax - yg), I33 / yg
    Sl, Sr = I22 / xg, I22 / (xmax - xg)
    dv.eq(f"S.33sup = I.33/(d - y.G) = {_n(I33, 0)}/({_n(ymax, 2)} - {_n(yg, 3)}) = {_n(St, 1)}'mm^3")
    dv.eq(f"S.33inf = I.33/y.G = {_n(I33, 0)}/{_n(yg, 3)} = {_n(Sb, 1)}'mm^3")
    dv.eq(f"S.22esq = I.22/x.G = {_n(I22, 0)}/{_n(xg, 3)} = {_n(Sl, 1)}'mm^3")
    dv.eq(f"S.22dir = I.22/(b - x.G) = {_n(I22, 0)}/({_n(xmax, 2)} - {_n(xg, 3)}) = {_n(Sr, 1)}'mm^3")
    yp, Z33, c33 = _momento_plano(P, "y")
    xp, Z22, c22 = _momento_plano(P, "x")
    dv.txt("Módulos plásticos — a linha neutra plástica divide a área ao meio (A/2 de cada lado); "
           "Z = ∫|y − yp|·dA, somado parte a parte [AISC 360-16, F2-1: Mp = Fy·Z; NBR 8800:2008, Anexo G: Mpl = Z·fy]:")
    dv.eq(f"A/2 = {_n(A / 2, 1)}'mm^2")
    dv.txt("Eixo 3: linha neutra plástica a y_p do fundo; y_i e y_s = distância da LNP ao centroide da metade "
           "inferior e da superior:")
    dv.eq(f"y.p = {_n(yp, 3)}'mm")
    dv.eq(f"Z.33 = A/2*(y.i + y.s) = {_n(A / 2, 1)}*({_n(c33, 3)} + {_n(Z33 / (A / 2) - c33, 3)}) = {_n(Z33, 1)}'mm^3")
    dv.txt("Eixo 2: linha neutra plástica a x_p da esquerda; x_e e x_d = distância da LNP ao centroide da metade "
           "esquerda e da direita:")
    dv.eq(f"x.p = {_n(xp, 3)}'mm")
    dv.eq(f"Z.22 = A/2*(x.e + x.d) = {_n(A / 2, 1)}*({_n(c22, 3)} + {_n(Z22 / (A / 2) - c22, 3)}) = {_n(Z22, 1)}'mm^3")
    dv.txt("Raios de giração, r = √(I/A) [AISC 360-16, E3; NBR 8800:2008, Anexo E]:")
    dv.eq(f"r.33 = sqrt(I.33/A) = sqrt({_n(I33, 0)}/{_n(A, 1)}) = {_n(math.sqrt(I33 / A), 2)}'mm")
    dv.eq(f"r.22 = sqrt(I.22/A) = sqrt({_n(I22, 0)}/{_n(A, 1)}) = {_n(math.sqrt(I22 / A), 2)}'mm")
    v = {"Area": A, "I33": I33, "I22": I22, "S33": min(St, Sb), "S22": min(Sl, Sr), "Z33": Z33, "Z22": Z22,
         "r33": math.sqrt(I33 / A), "r22": math.sqrt(I22 / A)}
    if f == "Angle":
        _cantoneira(dv, I33, I22, I23, A, v)
    v["TorsConst"] = _torcao(dv, s, P)
    v["Cw"] = _empenamento(dv, s, I22)
    dv.valores = v
    return dv


def _cantoneira(dv, I33, I22, I23, A, v):
    Im, R = (I33 + I22) / 2, math.hypot((I33 - I22) / 2, I23)
    alfa = 0.5 * math.degrees(math.atan2(-2 * I23, I33 - I22))
    dv.txt("Produto de inércia e eixos principais — círculo de Mohr [" + BEER + ", cap. 9]; a cantoneira flamba em torno do "
            "eixo de menor inércia z [AISC 360-16, E5]:")
    dv.eq("I.23 = " + " + ".join(f"({_n(l[3], 1)}*({_n(l[4] - dv_x, 3)})*({_n(l[5] - dv_y, 3)}))"
                                  for l, dv_x, dv_y in _centro(dv)) + f" = {_n(I23, 0)}'mm^4")
    dv.eq(f"I.w = (I.33 + I.22)/2 + sqrt(((I.33 - I.22)/2)^2 + I.23^2) = {_n(Im + R, 0)}'mm^4")
    dv.eq(f"I.z = (I.33 + I.22)/2 - sqrt(((I.33 - I.22)/2)^2 + I.23^2) = {_n(Im - R, 0)}'mm^4")
    dv.eq(f"r.z = sqrt(I.z/A) = sqrt({_n(Im - R, 0)}/{_n(A, 1)}) = {_n(math.sqrt((Im - R) / A), 2)}'mm")
    dv.txt("Ângulo do eixo principal w com o eixo 3, em graus [" + BEER + ", cap. 9]:")
    dv.eq(f"alpha = 1/2*atan(-2*I.23/(I.33 - I.22)) = {_n(alfa, 1)}")
    v.update(I23=I23, Iw=Im + R, Iz=Im - R, rz=math.sqrt((Im - R) / A))


def _centro(dv):
    P = dv.partes
    A = sum(r.A for r in P)
    xg, yg = sum(r.A * r.xc for r in P) / A, sum(r.A * r.yc for r in P) / A
    return [(lin, xg, yg) for lin in dv.linhas]


def _torcao(dv, s, P) -> float:
    if s["Shape"] == "Box/Tube":
        b, h, tf, tw = s["t2"], s["t3"], s["tf"], s["tw"]
        bm, hm = b - tw, h - tf
        J = 2 * tf * tw * bm**2 * hm**2 / (bm * tw + hm * tf)
        dv.txt("Constante de torção de seção fechada (fórmula de Bredt), dimensões na linha média das paredes [" + ROARK + "; " + DG9 + "]:")
        dv.eq(f"J = 2*t.f*t.w*b.m^2*h.m^2/(b.m*t.w + h.m*t.f) = 2*{_n(tf, 3)}*{_n(tw, 3)}*{_n(bm, 2)}^2*{_n(hm, 2)}^2/"
              f"({_n(bm, 2)}*{_n(tw, 3)} + {_n(hm, 2)}*{_n(tf, 3)}) = {_n(J, 0)}'mm^4")
        return J
    if s["Shape"] == "Rectangular":
        b, t = max(s["t2"], s["t3"]), min(s["t2"], s["t3"])
        J = b * t**3 * (1 / 3 - 0.21 * t / b * (1 - t**4 / (12 * b**4)))
        dv.txt("Constante de torção do retângulo cheio [" + ROARK + "]:")
        dv.eq(f"J = b*t^3*(1/3 - 0.21*t/b*(1 - t^4/(12*b^4))) = {_n(J, 0)}'mm^4")
        return J
    js = [_j_chapa(r.b, r.h) for r in P]
    dv.txt("Constante de torção de seção aberta de chapas, J = Σ (b·t³/3)·(1 − 0,63·t/b), por chapa [" + DG9 + ", J = Σ b·t³/3; "
            "correção 0,63·t/b das pontas: " + ROARK + "; mesma regra do SAP2000]:")
    dv.eq("J = " + " + ".join(f"{_n(max(r.b, r.h), 2)}*{_n(min(r.b, r.h), 3)}^3/3*(1 - 0.63*{_n(min(r.b, r.h), 3)}/"
                              f"{_n(max(r.b, r.h), 2)})" for r in P) + f" = {_n(sum(js), 1)}'mm^4")
    return sum(js)


def _empenamento(dv, s, I22) -> float:
    f = s["Shape"]
    if f == "Channel":
        d, b, tf, tw = s["t3"], s["t2"], s["tf"], s["tw"]
        bp, hp = b - tw / 2, d - tf
        Cw = tf * bp**3 * hp**2 / 12 * (3 * bp * tf + 2 * hp * tw) / (6 * bp * tf + hp * tw)
        eo = 3 * bp**2 * tf / (6 * bp * tf + hp * tw)
        dv.txt("Empenamento e centro de cisalhamento da U [" + DG9 + ", Apêndice C], com b′ = bf − tw/2 e h′ = d − tf:")
        dv.eq(f"b' = {_n(b, 2)} - {_n(tw, 3)}/2 = {_n(bp, 3)}'mm")
        dv.eq(f"h' = {_n(d, 2)} - {_n(tf, 3)} = {_n(hp, 3)}'mm")
        dv.eq(f"C.w = t.f*b'^3*h'^2/12*(3*b'*t.f + 2*h'*t.w)/(6*b'*t.f + h'*t.w) = {_n(Cw, 0)}'mm^6")
        dv.eq(f"e.o = 3*b'^2*t.f/(6*b'*t.f + h'*t.w) = {_n(eo, 2)}'mm", )
        dv.txt("(e₀ medido a partir da linha média da alma, para fora da U.)")
        return Cw
    if f == "I/Wide Flange":
        h0 = s["t3"] - s["tf"]
        Cw = I22 * h0**2 / 4
        dv.txt("Empenamento do perfil I duplamente simétrico, h₀ = distância entre os centros das mesas [AISC 360-16, F2, "
                "nota ao usuário: Cw = Iy·h0²/4]:")
        dv.eq(f"C.w = I.22*h.0^2/4 = {_n(I22, 0)}*{_n(h0, 2)}^2/4 = {_n(Cw, 0)}'mm^6")
        return Cw
    dv.txt("Empenamento desprezável (C_w ≈ 0): cantoneira, caixão e retângulo cheio [" + DG9 + "].")
    return 0.0


def _tubo(s) -> Desenvolvimento:
    D, t = s["t3"], s["tw"]
    di = D - 2 * t
    dv = Desenvolvimento("Pipe", "coroa circular", tubo=(D, t))
    A = math.pi / 4 * (D**2 - di**2)
    I = math.pi / 64 * (D**4 - di**4)
    S, Z, r, J = I / (D / 2), (D**3 - di**3) / 6, math.sqrt(I / A), 2 * I
    dv.txt("Diâmetro interno:")
    dv.eq(f"d.i = D - 2*t = {_n(D, 2)} - 2*{_n(t, 4)} = {_n(di, 3)}'mm")
    dv.txt("Área e momento de inércia da coroa circular, iguais em todos os eixos [" + BEER + ", cap. 9]:")
    dv.eq(f"A = pi/4*(D^2 - d.i^2) = pi/4*({_n(D, 2)}^2 - {_n(di, 3)}^2) = {_n(A, 1)}'mm^2")
    dv.eq(f"I = pi/64*(D^4 - d.i^4) = pi/64*({_n(D, 2)}^4 - {_n(di, 3)}^4) = {_n(I, 0)}'mm^4")
    dv.txt("Módulo elástico, módulo plástico e raio de giração [" + BEER_MM + "; AISC 360-16, F8 (tubo circular)]:")
    dv.eq(f"S = I/(D/2) = {_n(I, 0)}/({_n(D, 2)}/2) = {_n(S, 1)}'mm^3")
    dv.eq(f"Z = (D^3 - d.i^3)/6 = ({_n(D, 2)}^3 - {_n(di, 3)}^3)/6 = {_n(Z, 1)}'mm^3")
    dv.eq(f"r = sqrt(I/A) = sqrt({_n(I, 0)}/{_n(A, 1)}) = {_n(r, 2)}'mm")
    dv.txt("Constante de torção da seção circular fechada, J = momento polar = 2I, e empenamento nulo [" + BEER_MM + ", cap. 3]:")
    dv.eq(f"J = 2*I = 2*{_n(I, 0)} = {_n(J, 0)}'mm^4")
    dv.eq("C.w = 0")
    dv.txt("Esbeltez da parede, para a classificação local [AISC 360-16, Tabela B4.1a/b; NBR 8800:2008, F.4]:")
    dv.eq(f"D/t = {_n(D, 2)}/{_n(t, 4)} = {_n(D / t, 2)}")
    dv.valores = {"Area": A, "I33": I, "I22": I, "S33": S, "S22": S, "Z33": Z, "Z22": Z, "r33": r, "r22": r,
                  "TorsConst": J, "Cw": 0.0}
    dv.cotas = {"t3": D, "tw": t}
    return dv


def valores_modelo(s: dict) -> dict:
    """Mesmas chaves de Desenvolvimento.valores, lidas do modelo (para a tabela de comparação)."""
    A = s.get("Area") or 0.0
    S33 = min(s["S33Top"], s["S33Bot"]) if "S33Top" in s else s.get("S33", 0.0)
    S22 = min(s.get("S22Left") or 0, s.get("S22Right") or 0) or s.get("S22Left") or s.get("S22") or 0.0
    v = {"Area": A, "I33": s.get("I33", 0.0), "I22": s.get("I22", 0.0), "S33": S33, "S22": S22,
         "Z33": s.get("Z33", 0.0), "Z22": s.get("Z22", 0.0), "TorsConst": s.get("TorsConst", 0.0), "Cw": s.get("Cw") or 0.0}
    if A:
        v["r33"], v["r22"] = math.sqrt(v["I33"] / A), math.sqrt(v["I22"] / A)
    return v
