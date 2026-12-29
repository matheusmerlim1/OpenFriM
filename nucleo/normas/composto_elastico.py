"""Seção composta / General (20/dez): o que a verificação pela norma precisa além das propriedades do SAP2000 —
paredes (b/t) para a flambagem local, força axial de flambagem elástica (flexão nos dois eixos + flexo-torção com o
centro de cisalhamento) e momento crítico da flambagem lateral com torção. Unidades N e mm.

Convenção do programa: x = direção do eixo local 3 (largura), y = eixo local 2 (altura); I33 = ∫y², I22 = ∫x²,
I23 = ∫xy. Flambagem "em torno do eixo 3" (deslocamento em y) usa L3 = kx·L; "em torno do eixo 2" (deslocamento
em x) usa L2 = ky·L; torção e FLT usam Lz = kz·L (fatores do comprimento destravado, 1,0 se o programa não os der).

Ne: equação cúbica da flexo-torção (NBR 8800 E.1.3 / NBR 14762 9.7.2.1, a mesma da AISC E4-6) nos eixos principais:
    (Ne − Ne1)(Ne − Ne2)(Ne − Nez) − Ne²·(Ne − Ne1)·(s1/r0)² − Ne²·(Ne − Ne2)·(s2/r0)² = 0
(Ne_k = flambagem com deslocamento na direção principal k; s_k = distância centroide–centro de cisalhamento nessa
direção; r0² = (I1 + I2)/A + s1² + s2²; Nez = (π²E·Cw/Lz² + G·J)/r0²). Com s = 0 dá min(Ne1, Ne2, Nez); com uma
simetria dá a E.1.2. Eixos principais girados (I23 ≠ 0): usa o maior entre L2 e L3 nas duas direções (a favor da
segurança).
"""
from __future__ import annotations

import math

import numpy as np

# limites (b/t)/√(E/fy) da NBR 8800 Tabela F.1 por grupo de elemento
LIMITE_8800 = {"L": 0.45, "AL": 0.56, "T": 0.75, "AA": 1.49, "caixao": 1.40}


def _parede(i, nome, b, t, tipo, grupo, n: int = 1):
    """Parede; n = quantas iguais a ela a parte tem (só quando > 1: mesas da U, do I e do T, paredes do caixão)."""
    p = {"parte": i, "nome": nome, "b": round(float(b), 3), "t": round(float(t), 3), "tipo": tipo, "grupo": grupo}
    if n > 1:
        p["n"] = n
    return p


def paredes(secs: list[dict]) -> list[dict]:
    """Paredes de cada parte (seções do SAP2000 das partes): {"parte", "nome", "b", "t", "tipo" AL/AA/tubo,
    "grupo" (Tabela F.1)}. Larguras nominais (a favor da segurança). Forma desconhecida → grupo "?"."""
    out = []
    for i, s in enumerate(secs):
        sh = str(s.get("Shape", ""))
        d, bf = float(s.get("t3", 0) or 0), float(s.get("t2", 0) or 0)
        tf, tw = float(s.get("tf", 0) or 0), float(s.get("tw", 0) or 0)
        if sh == "Angle":
            out += [_parede(i, "aba vertical", d, tw, "AL", "L"), _parede(i, "aba horizontal", bf, tf, "AL", "L")]
        elif sh == "Channel":
            out += [_parede(i, "mesa", bf, tf, "AL", "AL", 2), _parede(i, "alma", d - 2 * tf, tw, "AA", "AA")]
        elif sh == "I/Wide Flange":
            out += [_parede(i, "mesa", bf / 2, tf, "AL", "AL", 4), _parede(i, "alma", d - 2 * tf, tw, "AA", "AA")]
        elif sh == "Tee":
            out += [_parede(i, "mesa", bf / 2, tf, "AL", "AL", 2), _parede(i, "alma", d - tf, tw, "AL", "T")]
        elif sh == "Rectangular":
            b, t = max(d, bf), min(d, bf)
            out.append(_parede(i, "chapa", b / 2 if b / t > 2 else b, t, "AL", "AL"))
        elif sh == "Box":
            out += [_parede(i, "parede", d - 3 * tf, tf, "AA", "caixao", 2), _parede(i, "parede", bf - 3 * tw, tw,
                                                                                        "AA", "caixao", 2)]
        elif sh == "Pipe":
            out.append(_parede(i, "tubo", d, tw, "tubo", "tubo"))
        elif sh not in ("Circle",):
            out.append(_parede(i, sh or "parte", 0.0, 1.0, "?", "?"))
    return out


def esbeltas_8800(par: list[dict], E: float, fy: float) -> list[dict]:
    """Paredes acima do limite da Tabela F.1 (ou de forma desconhecida)."""
    out = []
    for p in par:
        if p["grupo"] == "?":
            out.append(p)
        elif p["grupo"] == "tubo":
            if p["b"] / p["t"] > 0.11 * E / fy:
                out.append(p)
        elif p["b"] / p["t"] > LIMITE_8800[p["grupo"]] * math.sqrt(E / fy):
            out.append(p)
    return out


def fator_q_8800(par: list[dict], A: float, E: float, fy: float) -> tuple[float, str]:
    """Q = Qs·Qa (Anexo F) com as paredes; σ = fy nas AA (F.3.2, a favor da segurança)."""
    Qs, Qtubo, perda = 1.0, 1.0, 0.0
    r = math.sqrt(E / fy)
    for p in par:
        bt = p["b"] / p["t"] if p["t"] else 0.0
        g = p["grupo"]
        if g == "L" and bt > 0.45 * r:
            Qs = min(Qs, 1.340 - 0.76 * bt / r if bt <= 0.91 * r else 0.53 * E / (fy * bt ** 2))
        elif g == "AL" and bt > 0.56 * r:
            Qs = min(Qs, 1.415 - 0.74 * bt / r if bt <= 1.03 * r else 0.69 * E / (fy * bt ** 2))
        elif g == "T" and bt > 0.75 * r:
            Qs = min(Qs, 1.908 - 1.22 * bt / r if bt <= 1.03 * r else 0.69 * E / (fy * bt ** 2))
        elif g in ("AA", "caixao") and bt > LIMITE_8800[g] * r:
            ca = 0.38 if g == "caixao" else 0.34
            bef = min(1.92 * p["t"] * r * (1 - ca / bt * r), p["b"])
            perda += (p["b"] - bef) * p["t"] * p.get("n", 1)    # as 2 paredes iguais do caixão (erros-17)
        elif g == "tubo" and bt > 0.11 * E / fy:
            Qtubo = min(Qtubo, 0.038 * E / (fy * bt) + 2 / 3)
        elif g == "?":
            Qs = min(Qs, 0.0)
    Qa = max(A - perda, 0.0) / A if A else 1.0
    return Qs * Qa * Qtubo, f"Qs = {Qs:.3f}, Qa = {Qa:.3f}" + (f", Qtubo = {Qtubo:.3f}" if Qtubo < 1 else "")


def area_efetiva_14762(par: list[dict], A: float, E: float, sigma: float, todas: bool = False) -> float:
    """Aef pelo método da largura efetiva (9.2.2.1): k = 4 (AA) ou 0,43 (AL); λp ≤ 0,673 → b inteira. todas: cada
    parede conta n vezes (compressão: as duas mesas da U, as quatro meias-mesas do I… — erros-17: contava uma só, a
    favor da insegurança com mesa esbelta); sem: as do lado comprimido na flexão (Wef = W·Aef/A) — uma de cada, menos
    as meias-mesas do I (n = 4), que são 2 (no eixo forte as duas da mesa comprimida, no fraco uma de cada mesa;
    erros-18: contava uma, o MRd do I de mesa esbelta ficava até 11 % acima)."""
    perda = 0.0
    for p in par:
        if p["tipo"] not in ("AA", "AL") or not p["t"]:
            continue
        k = 4.0 if p["tipo"] == "AA" else 0.43
        lp = p["b"] / p["t"] / (0.95 * math.sqrt(k * E / sigma))
        if lp > 0.673:
            perda += (p["b"] - p["b"] * (1 - 0.22 / lp) / lp) * p["t"] * n_parede(p, todas)
    return max(A - perda, 0.0)


def n_parede(p: dict, todas: bool) -> int:
    """Quantas vezes a parede entra na área efetiva: todas (compressão) → n; flexão → 2 nas meias-mesas do I, 1 nas
    demais."""
    n = int(p.get("n", 1))
    return n if todas else (2 if n == 4 else 1)


def eixos_principais(I33: float, I22: float, I23: float):
    """[(I, direção do deslocamento (ex, ey))] — I = ∫(e·r)² (inércia para o deslocamento na direção e)."""
    if abs(I23) <= 1e-6 * math.sqrt(max(I33 * I22, 1e-30)):
        return [(I33, (0.0, 1.0)), (I22, (1.0, 0.0))], False
    w, v = np.linalg.eigh(np.array([[I22, I23], [I23, I33]]))
    return [(float(w[k]), (float(v[0, k]), float(v[1, k]))) for k in range(2)], True


_NE: dict = {}             # entradas → (Ne, modo, detalhes): barras da mesma seção e comprimentos (rodada 20)


def ne(sec, E: float, G: float, L3: float, L2: float, Lz: float, x0: float, y0: float) -> tuple[float, str, dict]:
    """(Ne, modo, detalhes) — menor raiz positiva da cúbica (ver o cabeçalho). As barras de uma treliça repetem a
    seção e o comprimento: a conta (cúbica pelo numpy, ~0,4 ms) é guardada pelas entradas — os mesmos floats dão o
    mesmo resultado; cada chamada recebe a sua cópia dos detalhes."""
    ch = (float(sec.Ix), float(sec.Iy), float(sec.I23), float(sec.A), float(sec.Cw), float(sec.J), float(E),
          float(G), float(L3), float(L2), float(Lz), float(x0), float(y0))
    r = _NE.get(ch)
    if r is None:
        if len(_NE) > 4096:
            _NE.clear()
        r = _NE[ch] = _ne(sec, E, G, L3, L2, Lz, x0, y0)
    return r[0], r[1], {**r[2], "nomes": list(r[2]["nomes"])}


def _ne(sec, E: float, G: float, L3: float, L2: float, Lz: float, x0: float, y0: float) -> tuple[float, str, dict]:
    ps, girado = eixos_principais(sec.Ix, sec.Iy, sec.I23)
    if girado:
        L3 = L2 = max(L2, L3)
    comps, nomes = [], []
    for I, e in ps:
        em3 = abs(e[1]) >= abs(e[0])                         # deslocamento em y → em torno do eixo 3
        comps.append((math.pi ** 2 * E * I / (L3 if em3 else L2) ** 2, e[0] * x0 + e[1] * y0))
        nomes.append("flexão em torno do eixo 3" if em3 else "flexão em torno do eixo 2")
    r02 = (ps[0][0] + ps[1][0]) / sec.A + x0 ** 2 + y0 ** 2
    Nez = (math.pi ** 2 * E * sec.Cw / Lz ** 2 + G * sec.J) / r02
    (N1, s1), (N2, s2) = comps
    # np.convolve = np.polymul sem o poly1d (coeficientes iniciais ≠ 0: os mesmos números; tempo r62)
    P = np.convolve(np.convolve([1, -N1], [1, -N2]), [1, -Nez])
    P = np.polysub(P, np.convolve([1, 0, 0], np.polyadd(np.multiply([1, -N1], (s1 ** 2) / r02),
                                                         np.multiply([1, -N2], (s2 ** 2) / r02))))
    raizes = [r.real for r in np.roots(P) if abs(r.imag) <= 1e-7 * abs(r) and r.real > 0]
    Ne = min(raizes) if raizes else min(N1, N2, Nez)
    cand = [(N1, nomes[0]), (N2, nomes[1]), (Nez, "torção")]
    perto = min(cand, key=lambda c: abs(c[0] - Ne))
    modo = perto[1] if abs(perto[0] - Ne) <= 1e-6 * Ne else "flexo-torção"
    return Ne, modo, {"Ne1": N1, "Ne2": N2, "Nez": Nez, "r0": math.sqrt(r02), "x0": x0, "y0": y0,
                      "eixos_girados": girado, "I1": ps[0][0], "I2": ps[1][0], "e1": ps[0][1], "e2": ps[1][1],
                      "s1": s1, "s2": s2, "Lk1": L3 if abs(ps[0][1][1]) >= abs(ps[0][1][0]) else L2,
                      "Lk2": L3 if abs(ps[1][1][1]) >= abs(ps[1][1][0]) else L2, "nomes": nomes}


def wagner(contorno: list, cx: float, cy: float, eixo: str) -> float:
    """∫ v·(u² + v²) dA (v = coordenada perpendicular ao eixo de flexão, a partir do centroide) pelo contorno."""
    tot = 0.0
    for a in contorno:
        a = np.asarray(a, float) - [cx, cy]
        if eixo == "2":                                      # flexão em torno do eixo 2: v = x (trocar os eixos
            a = a[::-1, ::-1]                                # inverte o sentido do anel: invertido de volta)
        u0, v0 = a[:, 0], a[:, 1]
        u1, v1 = np.roll(u0, -1), np.roll(v0, -1)
        c = u0 * v1 - u1 * v0
        v3 = (c * (v0 ** 3 + v0 ** 2 * v1 + v0 * v1 ** 2 + v1 ** 3)).sum() / 20
        u2v = (c * (u0 ** 2 * (3 * v0 + v1) + 2 * u0 * u1 * (v0 + v1) + u1 ** 2 * (v0 + 3 * v1))).sum() / 60
        tot += v3 + u2v
    return float(tot)


def mcr(E: float, G: float, I_lat: float, J: float, Lb: float, Cb: float, fechada: bool, beta: float = 0.0) -> float:
    """Momento crítico elástico da FLT (Cw = 0): seção fechada Cb·π/Lb·√(E·Ilat·G·J) (NBR 14762 9.8.2.2, = Tabela
    G.1 caixão da NBR 8800); aberta com o coeficiente de Wagner β (menor dos dois sentidos do momento)."""
    if fechada or not beta:
        return Cb * math.pi / Lb * math.sqrt(E * I_lat * G * J)
    a = math.pi ** 2 * E * I_lat / Lb ** 2
    raiz = math.sqrt((beta / 2) ** 2 + G * J * Lb ** 2 / (math.pi ** 2 * E * I_lat))
    return Cb * a * (raiz - abs(beta) / 2)
