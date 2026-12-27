"""AISC ASD 1989 e API RP 2A-WSD para tubo retangular (Box/Tube), cantoneira simples (Angle) e dupla cantoneira
(Double Angle), como o SAP2000 26 (AISC-ASD89, API RP2A-WSD2014) — erros-13: antes essas barras ficavam sem razão
nas duas normas. Medido no detalhe PMM do SAP2000 (instância própria oculta, malha 500 mm) nos modelos da bateria
erros-11 (pórtico e balanço de tubo retangular, tubos retangulares mistos, treliças de L e de 2L). Unidades N, mm.

Tubo retangular (B5.1, F3, Apêndice B5.2):
- classe: mesa (largura livre bf − 2·tw) compacta ≤ 190/√Fy, esbelta > 238/√Fy; alma d/tw ≤ 640/√Fy·(1 − 3,74·fa/Fy)
  (fa/Fy ≤ 0,16; senão 257/√Fy). Na API o SAP2000 aplica os limites da mesa também à alma (largura livre d − 2·tf).
- Fb nos dois eixos = 0,66·Fy (F3-1) se compacto, d ≤ 6·bf, tf ≤ 2·tw e Lb ≤ Lc = (1 950 + 1 200·M1/M2)·b/Fy ≥
  1 200·b/Fy (M1/M2 = −1 com o momento do vão maior que o das pontas); senão 0,60·Fy (F3-3).
- Fa: E2 com Q = Qa (A-B5-11): largura efetiva be = 253·t/√f·[1 − 50,3/((b/t)·√f)] com f = 0,60·Fy nas paredes
  esbeltas (ASD 89: só as mesas; API: só as almas, largura livre d − 2·tf); fb e F'e com a seção efetiva (f = 0,60·Fy,
  efetiva_box: mesas no eixo 33, almas no 22 da API; erros-14).
Cantoneira simples: Fa pela E2 com a maior de K·L/rz e a esbeltez da flexo-torção (E4, Cw pela linha média; erros-20);
flexão nos eixos principais, fb = M/I × distância até a ponta da aba (meia espessura) no eixo maior e até o talão no
menor; Fb = 0,66·Fy (aba b/t ≤ 65/√Fy) ou 0,60·Fy;
F'e do eixo maior com o r33 geométrico (como o SAP2000) e do menor com rz; Cm = 1,0 na ASD 89 (0,85 na API).
Dupla cantoneira: Fa pela E2 com a maior de K·L/r33 e a esbeltez equivalente da flexo-torção (E4 da AISC 360, Fey e
Fez com o K do eixo 2); Fb = 0,60·Fy nos dois eixos; fb = M3/S33 mínimo, M2/S22.
Abas esbeltas (b/t > 76/√Fy) da L e da 2L: Qs do Apêndice B5 (A-B5-3/4)."""
from __future__ import annotations

import math

import numpy as np

from .g_torcao import G_ASD

KSI = 6.894757
POL = 25.4
FORMAS = ("Box/Tube", "Angle", "Double Angle")


def _be(b, t, f):
    """A-B5-7: largura efetiva da parede de tubo retangular (mm) com a tensão f (MPa)."""
    fk = math.sqrt(f / KSI)
    return min(b, 253 * t / fk * (1 - 50.3 / ((b / t) * fk)))


def classe_box(sec, Fy, fa: float = 0.0, api: bool = False) -> str:
    rf = math.sqrt(Fy / KSI)
    bt = (sec.bf - 2 * sec.tw) / sec.tf
    dt = sec.d / sec.tw
    if api:                       # larguras livres; no limite exato o SAP2000 já dá esbelta (V 200×100×4,8 a 36 ksi)
        lam = max(bt, (sec.d - 2 * sec.tf) / sec.tw)
        return "compacta" if lam <= 190 / rf else ("não compacta" if lam < 238 / rf * (1 - 1e-6) else "esbelta")
    ra = fa / Fy
    lim_w = 640 / rf * (1 - 3.74 * ra) if ra <= 0.16 else 257 / rf
    if bt > 238 / rf:
        return "esbelta"
    return "compacta" if bt <= 190 / rf and dt <= lim_w else "não compacta"


def qa_box(sec, Fy, api: bool = False) -> float:
    """Qa (Apêndice B5.2c) com f = 0,60·Fy nas paredes esbeltas (b/t > 238/√Fy): ASD 89 só as mesas (bf − 2·tw),
    API só as almas (d − 2·tf) — medido: Fa = SAP2000 em ≤ 0,02 % nos tubos 150×150×3,5, 300×150 (tf 6, tw 3) e
    300×150 (tf 3, tw 6)."""
    rf = math.sqrt(Fy / KSI)
    b, t = (sec.d - 2 * sec.tf, sec.tw) if api else (sec.bf - 2 * sec.tw, sec.tf)
    if b / t <= 238 / rf * (1 + 1e-6):               # no limite exato: sem redução (V 200×100×4,8, Fa do SAP2000)
        return 1.0
    return max(1.0 - 2 * (b - _be(b, t, 0.60 * Fy)) * t / sec.A, 0.0)


def efetiva_box(sec, Fy, almas: bool) -> tuple[float, float, float, float, float]:
    """(A, I33, I22, S33, S22) do tubo retangular com as duas mesas (almas=False) ou as duas almas esbeltas na
    largura efetiva (A-B5-7, f = 0,60·Fy, trecho tirado do meio da largura livre) — como o SAP2000 26 (erros-14,
    tubo K4 300×150, tf 3, tw 6): mesas → fb (com compressão) e F'e do eixo 33 (ASD 89: também F'e do 22, com o I22
    cheio); almas (API) → fb e F'e do eixo 22. Parede não esbelta (b/t ≤ 238/√Fy): seção cheia."""
    rf = math.sqrt(Fy / KSI)
    A, I33, I22 = sec.A, sec.Ix, sec.Iy
    if almas:
        b, t, pos = sec.d - 2 * sec.tf, sec.tw, sec.bf / 2 - sec.tw / 2
    else:
        b, t, pos = sec.bf - 2 * sec.tw, sec.tf, sec.d / 2 - sec.tf / 2
    if b / t > 238 / rf * (1 + 1e-6):
        w = b - _be(b, t, 0.60 * Fy)                    # largura tirada de cada uma das duas paredes
        A -= 2 * w * t
        if almas:
            I22 -= 2 * (w * t * pos ** 2 + w * t ** 3 / 12)
            I33 -= 2 * t * w ** 3 / 12
        else:
            I33 -= 2 * (w * t * pos ** 2 + w * t ** 3 / 12)
            I22 -= 2 * t * w ** 3 / 12
    return A, I33, I22, I33 / (sec.d / 2), I22 / (sec.bf / 2)


def _razao_m(pts) -> float:
    """M1/M2 das pontas (positivo = curvatura reversa); −1 se algum momento do vão supera as duas pontas."""
    ms = [p["M3"] for p in sorted(pts, key=lambda p: p["x"])]
    a, b = ms[0], ms[-1]
    if max(abs(m) for m in ms) > max(abs(a), abs(b)) + 1e-6 or max(abs(a), abs(b)) < 1e-9:
        return -1.0
    M1, M2 = (a, b) if abs(a) <= abs(b) else (b, a)
    return -M1 / M2


def fb_box(sec, Fy, Lb, rm, fa, api: bool = False) -> tuple[float, str, str]:
    """(Fb dos dois eixos, equação, classe) do tubo retangular."""
    cl = classe_box(sec, Fy, fa, api)
    fk = Fy / KSI
    b = sec.bf / POL
    Lc = max((1950 + 1200 * rm) * b / fk, 1200 * b / fk) * POL
    if cl == "compacta" and sec.d <= 6 * sec.bf and sec.tf <= 2 * sec.tw and Lb <= Lc:
        return 0.66 * Fy, "F3-1", cl
    return 0.60 * Fy, "F3-3", cl


def qs_aba(b_t, Fy) -> float:
    """A-B5-3/A-B5-4: Qs de aba de cantoneira (elemento não enrijecido)."""
    rf = math.sqrt(Fy / KSI)
    if b_t <= 76 / rf:
        return 1.0
    return 1.340 - 0.00447 * b_t * rf if b_t < 155 / rf else 15500 / (Fy / KSI * b_t ** 2)


def eixos_l(sec):
    """[(I, c, vetor (n2, n3))] do eixo principal maior e do menor da cantoneira, com c até a ponta da aba (meia
    espessura) ou o talão — as fibras do SAP2000 na ASD 89."""
    from .aisc_cantoneira import principais
    from .aisc_cantoneira import _contorno
    eix = principais(sec, getattr(sec, "I23", 0.0))
    p = _contorno(sec)
    pts = np.array([p[0], (p[1] + p[2]) / 2, (p[4] + p[5]) / 2]) * [1.0, -1.0]   # talão, pontas das abas
    out = []
    for I, _S, n in eix:
        dist = np.abs(pts[:, 1] * n[1] - pts[:, 0] * n[0])
        out.append((I, float(dist.max()), n))
    return out


def klr_l(sec, E, nu, L) -> float:
    """Esbeltez equivalente π·√(E/Fe) da flexo-torção da cantoneira simples (E4 da AISC 360 nos eixos principais,
    Cw = t³·(b'³ + d'³)/36, KL = L × o maior fator) — o SAP2000 26 a usa na ASD 89 e na API como na 360-16 (erros-20:
    com só K·L/rz o Fa das abas esbeltas ficava até 59 % ACIMA do dele; Fa igual em 6 balanços, b/t 15 a 33)."""
    from .aisc_cantoneira import _fe_flexo_torcao, principais
    fe = _fe_flexo_torcao(sec, E, G_ASD(E), L * max(sec.kx, sec.ky, sec.kz),
                          principais(sec, getattr(sec, "I23", 0.0)))
    return math.pi * math.sqrt(E / fe) if math.isfinite(fe) else 0.0


def klr_2l(sec, E, nu, L) -> float:
    from .aisc_dupla_cantoneira import geometria
    geo = geometria(sec)
    G = G_ASD(E)                                   # E/2,6 como o SAP2000 26, sem o ν (erros-30)
    ro2 = geo["yo"] ** 2 + (sec.Ix + sec.Iy) / sec.A
    H = 1 - geo["yo"] ** 2 / ro2
    Fey = math.pi ** 2 * E / (sec.ky * L / sec.ry) ** 2
    Fez = (math.pi ** 2 * E * (sec.Cw or 0.0) / (sec.ky * sec.kz * L) ** 2 + G * sec.J) / (sec.A * ro2)
    Fe = (Fey + Fez) / (2 * H) * (1 - math.sqrt(max(1 - 4 * Fey * Fez * H / (Fey + Fez) ** 2, 0.0)))
    return max(sec.kx * L / sec.rx, sec.ky * L / sec.ry, math.pi * math.sqrt(E / Fe))


def verificar_barra(sec, E, nu, Fy, L, estacoes, combos_13=(), cm: float = 0.85, api: bool = False):
    """Razão máxima (H1/H2) do tubo retangular, da cantoneira ou da dupla cantoneira."""
    from .aisc360_16 import Resultado
    from .asd89 import _fe, cm_eixos, fa_aisc, razao_ponto
    fk = Fy / KSI
    if sec.forma == "Box/Tube":
        Q = qa_box(sec, Fy, api)
        Am, I33m, I22m, sx_box, _s22 = efetiva_box(sec, Fy, False)        # mesas efetivas: eixo 33 (erros-14)
        if api:                                                            # almas efetivas: eixo 22
            Aa, _i, I22a, _s, sy_box = efetiva_box(sec, Fy, True)
            r22 = math.sqrt(I22a / Aa)
        else:
            sy_box, r22 = sec.Sy, math.sqrt(sec.Iy / Am)
        klr = max(sec.kx * L / sec.rx, sec.ky * L / sec.ry)
        Fex, Fey = _fe(E, sec.kx * L / math.sqrt(I33m / Am)), _fe(E, sec.ky * L / r22)
    elif sec.forma == "Angle":
        (Iw, cw, nw), (Iz, cz, nz) = eixos_l(sec)
        rz = math.sqrt(Iz / sec.A)
        Q = qs_aba(max(sec.d / sec.tw, sec.bf / sec.tf), Fy)
        klr = max(max(sec.kx, sec.ky) * L / rz, klr_l(sec, E, nu, L))
        Fex, Fey = _fe(E, sec.kx * L / sec.rx), _fe(E, sec.ky * L / rz)
        lam = max(sec.d / sec.tw, sec.bf / sec.tf)
        Fb_l = (0.66 if lam <= 65 / math.sqrt(fk) else 0.60 * Q) * Fy
    else:
        from .aisc_dupla_cantoneira import geometria
        geo = geometria(sec)
        Q = qs_aba(max(sec.d, geo["b"]) / geo["t"], Fy)
        klr = klr_2l(sec, E, nu, L)
        Fex, Fey = _fe(E, sec.kx * L / sec.rx), _fe(E, sec.ky * L / sec.ry)
    Fa, eq_a = fa_aisc(E, Fy, klr, Q)
    melhor = Resultado()
    for combo, pts in estacoes.items():
        k = 4 / 3 if combo in combos_13 else 1.0
        if sec.forma == "Angle":
            cmx = cmy = cm if api else 1.0
        else:
            cmx, cmy = (cm, cm) if api else cm_eixos([p["x"] for p in pts], [p["M3"] for p in pts],
                                                     [p["M2"] for p in pts], cm)
        rm = _razao_m(pts) if sec.forma == "Box/Tube" else 0.0
        for p in pts:
            P = p["P"]
            fa = abs(P) / sec.A
            classe = ""
            if sec.forma == "Box/Tube":
                Fb, eq_b, classe = fb_box(sec, Fy, sec.kz * L, rm, fa if P < 0 else 0.0, api)
                Fbx = Fby = Fb
                # S33 com as mesas efetivas só com compressão (viga sem força normal: S cheio, como o SAP2000)
                fbx, fby = abs(p["M3"]) / (sx_box if P < 0 else sec.Sx), abs(p["M2"]) / (sy_box or 1e-9)
            elif sec.forma == "Angle":
                Fbx = Fby = Fb_l
                eq_b = "F1-1" if Fb_l >= 0.66 * Fy else "F1-5"
                mw = p["M2"] * nw[0] + p["M3"] * nw[1]
                mz = p["M2"] * nz[0] + p["M3"] * nz[1]
                fbx, fby = abs(mw) * cw / Iw, abs(mz) * cz / Iz
            else:
                Fbx = Fby = 0.60 * Fy * Q
                eq_b = "F1-5"
                fbx, fby = abs(p["M3"]) / sec.Sx, abs(p["M2"]) / (sec.Sy or 1e-9)
            Fa_, Fbx_, Fby_, F06 = Fa * k, Fbx * k, Fby * k, 0.60 * Fy * k
            r, eq = razao_ponto(P, fa, fbx, fby, Fa_, Fbx_, Fby_, F06, Fex * k, Fey * k, cmx, cmy)
            if r > melhor.razao:
                melhor = Resultado(r, eq, p["x"], combo, {
                    "fa": fa * (-1 if P < 0 else 1), "Fa": Fa_, "fbx": fbx, "Fbx": Fbx_, "fby": fby, "Fby": Fby_,
                    "Cb": 1.0, "Cm": cmx, "Cmy": cmy, "acrescimo_1_3": k > 1, "eq_Fa": eq_a, "eq_Fbx": eq_b,
                    "eq_Fby": eq_b, "Fy_local": Fy, "Fex": Fex * k, "Fey": Fey * k, "KLr": klr, "Q": Q,
                    "Kx": sec.kx, "Ky": sec.ky, **({"classe": classe} if classe else {}),
                    **({"eixos": "principais (w, z)"} if sec.forma == "Angle" else {})})
    return melhor
