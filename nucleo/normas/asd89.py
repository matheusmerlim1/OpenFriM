"""Verificação por tensões admissíveis — AISC Specification for Structural Steel Buildings, ASD (1989), e
API RP 2A-WSD 22ª ed. (2014), seção 6, para tubos circulares (a API manda usar a AISC 335-89 nos demais perfis).
Unidades N e mm; as expressões empíricas da AISC 89 (em ksi e polegadas) são avaliadas com Fy convertido para ksi.

AISC ASD 1989 (texto no acervo do Projeto Uva):
- D1: Ft = 0,60·Fy (seção bruta).  E2: Cc = √(2π²E/Fy); Fa (E2-1) para Kl/r < Cc, Fa = 12π²E/(23(Kl/r)²) (E2-2);
  K = 1, l = comprimento da barra, r = menor raio de giração.
- B5.1 (Tabela B5.1): mesa compacta b/t ≤ 65/√Fy (b = bf/2 no I, bf na U), não compacta ≤ 95/√Fy; alma d/tw ≤ 640/√Fy.
- F1.1: Fb = 0,66·Fy (F1-1) se compacto e Lb ≤ Lc = menor de 76·bf/√Fy e 20 000/((d/Af)·Fy) (F1-2).
  F1.2: mesa não compacta Fb = Fy·(0,79 − 0,002·(bf/2tf)·√Fy) (F1-3); demais 0,60·Fy (F1-5).
  F1.3 (Lb > Lc): maior de F1-6/F1-7 e F1-8, ≤ 0,60·Fy; U: só F1-8.  Cb = 1,75 + 1,05(M1/M2) + 0,3(M1/M2)² ≤ 2,3
  (1,0 quando o momento no vão é maior que nas duas pontas).
- F2: eixo menor do I compacto 0,75·Fy (F2-1), mesa não compacta Fy·(1,075 − 0,005·(bf/2tf)·√Fy) (F2-3), demais
  0,60·Fy (F2-2; U).  F3: tubo circular compacto (D/t ≤ 3 300/Fy) 0,66·Fy, senão 0,60·Fy.
- H1: fa/Fa > 0,15 → (H1-1) fa/Fa + Cmx·fbx/((1 − fa/F'ex)·Fbx) + Cmy·fby/((1 − fa/F'ey)·Fby) ≤ 1 e
  (H1-2) fa/(0,60·Fy) + fbx/Fbx + fby/Fby ≤ 1;  fa/Fa ≤ 0,15 → (H1-3) fa/Fa + fbx/Fbx + fby/Fby ≤ 1.
  F'e = 12π²E/(23·(K·lb/rb)²).  H2: tração + flexão fa/Ft + fbx/Fbx + fby/Fby ≤ 1.
- A5.2 / API 6.1.2: combinações com carga ambiental de projeto → tensões admissíveis × 4/3.

API RP 2A-WSD (tubos): 6.2.1 Ft = 0,6·Fy; 6.2.2 Fa (AISC E2) com Fy trocado por min(Fxe, Fxc) se D/t > 60
(Fxe = 2·C·E·t/D, C = 0,3; Fxc = Fy·(1,64 − 0,23·(D/t)^¼) ≤ Fxe); 6.2.3 Fb = 0,75·Fy (D/t ≤ 10 340/Fy, MPa),
[0,84 − 1,74·Fy·D/(E·t)]·Fy (≤ 20 680/Fy), [0,72 − 0,58·Fy·D/(E·t)]·Fy (≤ 300); 6.3.2.1 (6.20) fa/Fa +
Cm·√(fbx² + fby²)/((1 − fa/F'e)·Fb) ≤ 1, (6.21) fa/(0,6·Fy) + √(fbx² + fby²)/Fb ≤ 1, (6.22) se fa/Fa ≤ 0,15;
6.3.3 tração + flexão pela (6.21).  Cm: 6.3.2.5 a) 0,85 (padrão; ajustável).
"""
from __future__ import annotations

import math

import numpy as np

from . import sobrescritas as _SO
from .aisc360_16 import Resultado, Secao

KSI = 6.894757          # MPa por ksi
POL = 25.4              # mm por polegada


def fa_aisc(E, Fy, klr, Q: float = 1.0):
    """E2-1/E2-2; com Q < 1 (seção esbelta) a A-B5-11 do Apêndice B5: Cc' = √(2π²E/(Q·Fy)), Fa × Q."""
    Cc = math.sqrt(2 * math.pi**2 * E / (Q * Fy))
    if klr < Cc:
        return Q * (1 - klr**2 / (2 * Cc**2)) * Fy / (5 / 3 + 3 / 8 * klr / Cc - klr**3 / (8 * Cc**3)), \
            ("E2-1" if Q == 1 else "A-B5-11")
    return 12 * math.pi**2 * E / (23 * klr**2), "E2-2"


def klr_u(sec: Secao, E, nu, L) -> float:
    """Esbeltez da compressão: a maior de K·L/r nos dois eixos e, no U, a equivalente da flambagem por flexo-torção
    π·√(E/Fe) (Fe da E4 da AISC 360 com Fex, Fey pelos K·L e Fez com K_torção·L) — como o SAP2000 26 (erros-12:
    pilares curtos de U com Fa até 9 % acima do dele; o KL/r do U paramétrico da treliça, 63,8 × 65,0). No I,
    a da torção pura π·√(E/Fez), Fez = (π²·E·Cw/(K·L)² + G·J)/(Ix + Iy): o SAP2000 26 também a usa (erros-18: I com
    bf > d em pilar curto, KL/r 46,98 da flexão × 47,49 da torção, Fa 0,21 % acima do dele)."""
    klr = max(sec.kx * L / sec.rx, sec.ky * L / sec.ry)
    if sec.forma not in ("Channel", "I/Wide Flange") or not sec.A:
        return klr
    kt = max(sec.kx, sec.ky) * sec.kz              # K da torção: o do pórtico (nos casos medidos Kx = Ky)
    G = E / (2 * (1 + nu))                         # do material, como o SAP2000 26 na ASD 89 (erros-30, ν = 0,2)
    if sec.forma == "I/Wide Flange":               # duplamente simétrico: torção pura (E4-4), erros-18
        if not sec.Cw and not sec.J:
            return klr
        Fez = (math.pi**2 * E * sec.Cw / (kt * L) ** 2 + G * sec.J) / (sec.Ix + sec.Iy)
        return max(klr, math.pi * math.sqrt(E / Fez))
    Fex = math.pi**2 * E / (sec.kx * L / sec.rx) ** 2
    ro2 = sec.xo**2 + (sec.Ix + sec.Iy) / sec.A
    H = 1 - sec.xo**2 / ro2
    Fez = (math.pi**2 * E * sec.Cw / (kt * L) ** 2 + G * sec.J) / (sec.A * ro2)
    Fexz = (Fex + Fez) / (2 * H) * (1 - math.sqrt(1 - 4 * Fex * Fez * H / (Fex + Fez) ** 2))
    return max(klr, math.pi * math.sqrt(E / Fexz))


def _fe(E, klr):
    return 12 * math.pi**2 * E / (23 * klr**2)


def _cb_asd(pts):
    """F1.3: Cb pelas pontas; 1,0 se algum momento no vão supera as duas pontas."""
    ms = [p["M3"] for p in sorted(pts, key=lambda p: p["x"])]
    a, b = ms[0], ms[-1]
    if max(abs(m) for m in ms) > max(abs(a), abs(b)) + 1e-6 or max(abs(a), abs(b)) < 1e-9:
        return 1.0
    M1, M2 = (a, b) if abs(a) <= abs(b) else (b, a)
    r = -M1 / M2                                     # pontas com sinais opostos no diagrama = curvatura reversa (+)
    return min(1.75 + 1.05 * r + 0.3 * r**2, 2.3)


def cm_eixos(xs, m3s, m2s, cm: float) -> tuple[float, float]:
    """(Cmx, Cmy) como o SAP2000 (H1): o Cm do pórtico deslocável (opção, 0,85) — ou 1,0 no eixo em que as pontas da
    barra não têm momento (Mb = 0: viga biapoiada, pilar rotulado nesse plano). Erros-11: a viga biapoiada com
    compressão saía com 0,85 e razão 13 % abaixo da do SAP2000. Na API RP 2A o SAP2000 usa o Cm da opção sempre."""
    if not len(xs):
        return cm, cm
    o = np.argsort(np.asarray(xs, float), kind="stable")
    out = []
    for ms in (m3s, m2s):
        m = np.abs(np.asarray(ms, float)[o])
        topo = float(m.max()) if m.size else 0.0
        out.append(1.0 if max(float(m[0]), float(m[-1])) <= 1e-6 * max(topo, 1.0) else cm)
    return out[0], out[1]


def cm_cb_listas(xs, m3s, m2s, cm: float, com_cb: bool) -> tuple:
    """(Cmx, Cmy, Cb da F1.3 ou None) do lote com floats do Python (r42 de tempo) — as contas de cm_eixos e _cb_asd
    na mesma ordem das estações (ordenação estável por x), sem arrays de 10 números e os dicts por estação. Com
    NaN nos momentos ou em x (o max do numpy e o do Python diferem), cm_eixos/_cb_asd de sempre."""
    xs, m3, m2 = (v.tolist() if hasattr(v, "tolist") else list(v) for v in (xs, m3s, m2s))
    if not xs:
        return cm, cm, (_cb_asd([]) if com_cb else None)
    o = sorted(range(len(xs)), key=xs.__getitem__)
    a3, a2 = [abs(m3[i]) for i in o], [abs(m2[i]) for i in o]
    s = sum(a3) + sum(a2) + sum(xs)
    if s != s:
        return (*cm_eixos(xs, m3, m2, cm), (_cb_asd([{"x": x, "M3": m} for x, m in zip(xs, m3)]) if com_cb else None))
    out = [1.0 if max(m[0], m[-1]) <= 1e-6 * max(max(m), 1.0) else cm for m in (a3, a2)]
    if not com_cb:
        return out[0], out[1], None
    ms = [m3[i] for i in o]
    a, b = ms[0], ms[-1]
    if max(a3) > max(abs(a), abs(b)) + 1e-6 or max(abs(a), abs(b)) < 1e-9:
        return out[0], out[1], 1.0
    M1, M2 = (a, b) if abs(a) <= abs(b) else (b, a)
    r = -M1 / M2
    return out[0], out[1], min(1.75 + 1.05 * r + 0.3 * r**2, 2.3)


def cm_cb_segmento(seg, cm: float, com_cb: bool) -> tuple | None:
    """cm_cb_listas pelos extremos do segmento já tirados da combinação inteira (lote.Combo.extremos, r42); None =
    sem extremos (x fora de ordem) ou com NaN → cm_cb_listas."""
    cd, s = seg
    ext = cd.extremos() if hasattr(cd, "extremos") else None
    if ext is None or ext[8][s]:
        return None
    f3, l3, a3f, a3l, a2f, a2l, mx3, mx2 = (v[s] for v in ext[:8])
    cmx = 1.0 if max(a3f, a3l) <= 1e-6 * max(mx3, 1.0) else cm
    cmy = 1.0 if max(a2f, a2l) <= 1e-6 * max(mx2, 1.0) else cm
    if not com_cb:
        return cmx, cmy, None
    if mx3 > max(abs(f3), abs(l3)) + 1e-6 or max(abs(f3), abs(l3)) < 1e-9:
        return cmx, cmy, 1.0
    M1, M2 = (f3, l3) if abs(f3) <= abs(l3) else (l3, f3)
    r = -M1 / M2
    return cmx, cmy, min(1.75 + 1.05 * r + 0.3 * r**2, 2.3)


def qs_u(sec: Secao, Fy) -> float:
    """Apêndice B5 (A-B5-1 a A-B5-4): Qs da mesa esbelta do U e do I (b = bf/2; erros-14, 10 I paramétricos), como
    o SAP2000 26 (erros-12, medido em 12 U paramétricos). U/I SOLDADO (fora da biblioteca, Secao.soldado): b/t
    entre 95/√(Fy/kc) e 176/√(Fy/kc) →
    1,293 − 0,00309·(b/t)·√(Fy/kc), acima → 26 200·kc/(Fy·(b/t)²); kc = 4,05/(h/t)^0,46 se h/t > 70, senão 1,0
    (h = d − 2·tf). Laminado: 95/√Fy a 176/√Fy → 1,415 − 0,00437·(b/t)·√Fy, acima → 20 000/(Fy·(b/t)²). Fy em ksi.
    O SAP2000 aplica o Qs nas tensões de flexão (0,60·Fy·Qs) e no Fa (o I sem o Qa da alma); 1,0 fora do U/I ou com a
    mesa não esbelta."""
    if sec.forma not in ("Channel", "I/Wide Flange") or not sec.tf:
        return 1.0
    fk, bt = Fy / KSI, sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
    if sec.soldado:
        ht = (sec.d - 2 * sec.tf) / sec.tw
        kc = 4.05 / ht**0.46 if ht > 70 else 1.0
        x = bt * math.sqrt(fk / kc)
        if x <= 95:
            return 1.0
        return 1.293 - 0.00309 * x if x < 176 else 26200 * kc / (fk * bt**2)
    x = bt * math.sqrt(fk)
    if x <= 95:
        return 1.0
    return 1.415 - 0.00437 * x if x < 176 else 20000 / (fk * bt**2)


def fb_x_asd(sec: Secao, E, Fy, Lb, Cb):
    fk = Fy / KSI
    if sec.forma == "Pipe":
        return (0.66 if sec.d / sec.tw <= 3300 / fk else 0.60) * Fy, "F3"
    lam = sec.bf / sec.tf if sec.forma == "Channel" else sec.bf / (2 * sec.tf)
    compacta = lam <= 65 / math.sqrt(fk) and sec.d / sec.tw <= 640 / math.sqrt(fk)
    Af = sec.bf * sec.tf
    Lc = min(76 * sec.bf / POL / math.sqrt(fk), 20000 / ((sec.d / Af * POL) * fk)) * POL
    if Lb <= Lc:
        if sec.forma == "Channel":                   # mesa não compacta (b = bf): F1-3, como o SAP2000 (erros-12)
            if 65 / math.sqrt(fk) < lam <= 95 / math.sqrt(fk) and sec.d / sec.tw <= 640 / math.sqrt(fk):
                return Fy * (0.79 - 0.002 * lam * math.sqrt(fk)), "F1-3"
            return 0.60 * Fy * qs_u(sec, Fy), "F1-5"
        if compacta:
            return 0.66 * Fy, "F1-1"
        return fb_i_nao_compacta(sec, Fy)
    f18 = 12e3 * Cb / (Lb * sec.d / Af) * KSI
    if sec.forma == "Channel":
        return min(f18, 0.60 * Fy * qs_u(sec, Fy)), "F1-8"
    h = sec.d - 2 * sec.tf
    rT = math.sqrt((sec.tf * sec.bf**3 / 12) / (sec.bf * sec.tf + h * sec.tw / 6))
    lr = Lb / rT
    if lr < math.sqrt(102e3 * Cb / fk):
        f67 = 0.60 * Fy
    elif lr <= math.sqrt(510e3 * Cb / fk):
        f67 = (2 / 3 - fk * lr**2 / (1530e3 * Cb)) * Fy
    else:
        f67 = 170e3 * Cb / lr**2 * KSI
    teto = 0.60 * Fy * qs_u(sec, Fy)                 # mesa esbelta: 0,60·Fy·Qs (A-B5), como o SAP2000 (erros-14)
    if f67 >= f18:
        return min(f67, teto), "F1-6/F1-7"
    return min(f18, teto), "F1-8"


def fb_y_asd(sec: Secao, Fy):
    fk = Fy / KSI
    if sec.forma == "Pipe":
        return (0.66 if sec.d / sec.tw <= 3300 / fk else 0.60) * Fy, "F3"
    if sec.forma == "Channel":
        return 0.60 * Fy * qs_u(sec, Fy), "F2-2"
    lam = sec.bf / (2 * sec.tf)
    if lam <= 65 / math.sqrt(fk):
        return 0.75 * Fy, "F2-1"
    f23 = Fy * (1.075 - 0.005 * lam * math.sqrt(fk))   # F2-3 também além de 95/√Fy, ≤ 0,60·Fy·Qs (SAP2000, erros-14)
    q = qs_u(sec, Fy)
    return (0.60 * Fy * q, "A-B5 (Qs)") if q < 1.0 and 0.60 * Fy * q < f23 else (f23, "F2-3")


def fb_i_nao_compacta(sec: Secao, Fy):
    """Fb do eixo forte do I com mesa não compacta ou esbelta (Lb ≤ Lc), como o SAP2000 26 (erros-14, 10 I
    paramétricos): F1-3 (laminado) ou F1-4 (soldado, Fy·(0,79 − 0,002·(bf/2tf)·√(Fy/kc)), kc do Apêndice B5),
    limitada a 0,60·Fy·Qs quando a mesa é esbelta. A alma não compacta não muda o Fb no SAP2000."""
    fk, lam = Fy / KSI, sec.bf / (2 * sec.tf)
    kc = 1.0
    if sec.soldado:
        ht = (sec.d - 2 * sec.tf) / sec.tw
        kc = 4.05 / ht**0.46 if ht > 70 else 1.0
    f = Fy * (0.79 - 0.002 * lam * math.sqrt(fk / kc))
    q = qs_u(sec, Fy)
    if q < 1.0 and 0.60 * Fy * q < f:
        return 0.60 * Fy * q, "A-B5 (Qs)"
    return f, ("F1-4" if sec.soldado else "F1-3")


def tubo_api(sec: Secao, E, Fy):
    """API RP 2A 6.2.2 e 6.2.3: (Fy efetivo para Fa, Fb, equação)."""
    dt = sec.d / sec.tw
    fy_ef = Fy
    if dt > 60:
        Fxe = 2 * 0.3 * E / dt
        Fxc = min(Fy * (1.64 - 0.23 * dt**0.25), Fxe, Fy)
        fy_ef = min(Fxe, Fxc)
    if dt <= 10340 / Fy:
        Fb, eq = 0.75 * Fy, "6.6"
    elif dt <= 20680 / Fy:
        Fb, eq = (0.84 - 1.74 * Fy * dt / E) * Fy, "6.7"
    else:
        Fb, eq = (0.72 - 0.58 * Fy * dt / E) * Fy, "6.8"
    return fy_ef, Fb, eq


def razao_ponto(P, fa, fbx, fby, Fa_, Fbx_, Fby_, F06, Fex_, Fey_, cmx, cmy, tubo_api_=False, Ft_=None):
    """(razão, equação) de uma estação: H1-1/H1-2/H1-3 (API 6.20–6.22 no tubo) na compressão, H2-1 na tração (Fb ≥
    0,60·Fy na 1ª — FLT não governa — ou só a flexão, como o SAP2000). Tensões já com o acréscimo de 1/3. Ft_ = Ft
    sobrescrito no SAP2000 (erros-30: substitui 0,60·Fy só no termo fa da tração)."""
    if P < 0:                                            # compressão
        if fa / Fa_ <= 0.15:
            return fa / Fa_ + fbx / Fbx_ + fby / Fby_, ("6.22" if tubo_api_ else "H1-3")
        if tubo_api_:
            r1 = fa / Fa_ + cmx * fbx / ((1 - fa / Fex_) * Fbx_) if fa < Fex_ else 9.99
            r2 = fa / F06 + fbx / Fbx_
            return (r1, "6.20") if r1 >= r2 else (r2, "6.21")
        r1 = (fa / Fa_ + cmx * fbx / ((1 - fa / Fex_) * Fbx_) + cmy * fby / ((1 - fa / Fey_) * Fby_)
              if fa < min(Fex_, Fey_) else 9.99)
        r2 = fa / F06 + fbx / Fbx_ + fby / Fby_
        return (r1, "H1-1") if r1 >= r2 else (r2, "H1-2")
    r = max(fa / (Ft_ or F06) + fbx / max(Fbx_, F06) + fby / max(Fby_, F06), fbx / Fbx_ + fby / Fby_)
    return r, ("6.21 (tração)" if tubo_api_ else "H2-1")


def verificar_barra(sec: Secao, E: float, nu: float, Fy: float, L: float, estacoes: dict[str, list[dict]],
                    metodo: str = "", combos_13=(), cm: float = 0.85, api: bool = False, **_) -> Resultado:
    if sec.forma in ("Box/Tube", "Angle", "Double Angle"):     # erros-13: como o SAP2000 (asd89_formas)
        from .asd89_formas import verificar_barra as outras
        return outras(sec, E, nu, Fy, L, estacoes, combos_13, cm, api)
    rx, ry = sec.rx, sec.ry
    tubo_api_ = api and sec.forma == "Pipe"
    fy_fa = Fy
    if tubo_api_:
        fy_fa, Fb_tubo, eq_tubo = tubo_api(sec, E, Fy)
    klr = klr_u(sec, E, nu, L)
    Fa, eq_a = fa_aisc(E, fy_fa, klr, qs_u(sec, Fy))
    Fex, Fey = _fe(E, sec.kx * L / rx), _fe(E, sec.ky * L / ry)
    if tubo_api_:
        Fby, eq_y = Fb_tubo, eq_tubo
    else:
        Fby, eq_y = fb_y_asd(sec, Fy)
    Fa, Fby = sec.cap_fixo[0] or Fa, sec.cap_fixo[3] or Fby       # Fa/Fb2 sobrescritas no SAP2000 (erros-30)
    melhor = Resultado()
    for combo, pts in estacoes.items():
        k = 4 / 3 if combo in combos_13 else 1.0
        cmx, cmy = (cm, cm) if api else cm_eixos([p["x"] for p in pts], [p["M3"] for p in pts],
                                                 [p["M2"] for p in pts], cm)
        cmx, cmy = (c or d for c, d in zip(sec.cm_fixo, (cmx, cmy)))     # sobrescritas do SAP2000 (erros-28)
        if sec.forma == "Pipe" and not sec.conjunto:
            cmx = cmy = max(cmx, cmy)                    # momento resultante: um Cm só
        if tubo_api_:
            Fbx, eq_x, Cb = Fb_tubo, eq_tubo, 1.0
        else:
            Cb = sec.cb_fixo or (_SO.cb_asd_trecho([p["x"] for p in pts], [p["M3"] for p in pts], L, sec.xl_cb, api)
                                 if 0 < sec.xl_cb < 1 and pts else _cb_asd(pts))
            Fbx, eq_x = fb_x_asd(sec, E, Fy, sec.kz * L, Cb)
        for p in pts:
            P = p["P"]
            fa = abs(P) / sec.A
            if sec.forma == "Pipe" and not sec.conjunto:
                fbx, fby = math.hypot(p["M2"], p["M3"]) / sec.Sx, 0.0
            else:
                fbx, fby = abs(p["M3"]) / sec.Sx, abs(p["M2"]) / (sec.Sy or 1e-9)
            Fa_, Fbx_, Fby_, F06 = Fa * k, (sec.cap_fixo[2] or Fbx) * k, Fby * k, 0.60 * Fy * k   # Fb3 sobrescrita
            r, eq = razao_ponto(P, fa, fbx, fby, Fa_, Fbx_, Fby_, F06, Fex * k, Fey * k, cmx, cmy, tubo_api_,
                                sec.cap_fixo[1] * k)
            if r > melhor.razao:
                melhor = Resultado(r, eq, p["x"], combo, {
                    "fa": fa * (-1 if P < 0 else 1), "Fa": Fa_, "fbx": fbx, "Fbx": Fbx_, "fby": fby, "Fby": Fby_,
                    "Cb": Cb, "Cm": cmx, "Cmy": cmy, "acrescimo_1_3": k > 1, "eq_Fa": eq_a, "eq_Fbx": eq_x,
                    "eq_Fby": eq_y, "Fy_local": fy_fa, "Fex": Fex * k, "Fey": Fey * k,
                    "KLr": klr, "Kx": sec.kx, "Ky": sec.ky, **({"Ft": sec.cap_fixo[1] * k} if sec.cap_fixo[1] else {})})
    return melhor


def preparar_lote(sec: Secao, E, nu, Fy, L, metodo: str = "", combos_13=(), cm: float = 0.85, api: bool = False,
                  **_):
    """Constantes de cada combinação para nucleo.normas.lote: (tubo, tubo API, A, Sx, Sy, Fa, Fbx, Fby, 0,60·Fy, F'ex,
    F'ey, menor F'e, Cmx, Cmy), já com o acréscimo de 1/3 — as contas de verificar_barra. None = sem lote."""
    if sec.forma not in ("I/Wide Flange", "Channel", "Pipe"):
        return None
    rx, ry = sec.rx, sec.ry
    tubo_api_ = api and sec.forma == "Pipe"
    fy_fa = Fy
    if tubo_api_:
        fy_fa, Fb_tubo, _eq = tubo_api(sec, E, Fy)
    klr = klr_u(sec, E, nu, L)
    Fa = fa_aisc(E, fy_fa, klr, qs_u(sec, Fy))[0]
    Fex, Fey = _fe(E, sec.kx * L / rx), _fe(E, sec.ky * L / ry)
    Fa, Fby = sec.cap_fixo[0] or Fa, sec.cap_fixo[3] or (Fb_tubo if tubo_api_ else fb_y_asd(sec, Fy)[0])   # erros-30
    tubo = 1.0 if sec.forma == "Pipe" and not sec.conjunto else 0.0
    fixas = (tubo, 1.0 if tubo_api_ else 0.0, sec.A, sec.Sx, sec.Sy or 1e-9)

    def linha(k, Fbx, cmx, cmy):
        Fbx = sec.cap_fixo[2] or Fbx                                 # Fb3 sobrescrita (erros-30)
        Fa_, Fbx_, Fby_, F06 = Fa * k, Fbx * k, Fby * k, 0.60 * Fy * k
        Fex_, Fey_ = Fex * k, Fey * k
        if not (Fa_ and Fbx_ and Fby_ and F06 and sec.Sx):
            return None
        return fixas + (Fa_, Fbx_, Fby_, F06, Fex_, Fey_, min(Fex_, Fey_), cmx, cmy, sec.cap_fixo[1] * k or F06)
    Fbx_tubo = (Fb_tubo if tubo_api_ else fb_x_asd(sec, E, Fy, sec.kz * L, 1.0)[0]) if sec.forma == "Pipe" else None

    def por_combo(combo, xs, m3s, m2s, seg=None):
        pipe = sec.forma == "Pipe"
        t = None if seg is None else cm_cb_segmento(seg, cm, not pipe)
        cmx, cmy, Cb = cm_cb_listas(xs, m3s, m2s, cm, not pipe) if t is None else t
        if api:                                          # API RP 2A: o Cm da opção sempre
            cmx = cmy = cm
        cmx, cmy, Cb = sec.cm_fixo[0] or cmx, sec.cm_fixo[1] or cmy, sec.cb_fixo or Cb    # sobrescritas (erros-28)
        if not (sec.cb_fixo or pipe) and 0 < sec.xl_cb < 1 and len(xs):        # XLMinor < 1 (erros-29)
            Cb = _SO.cb_asd_trecho(xs, m3s, L, sec.xl_cb, api)
        k = 4 / 3 if combo in combos_13 else 1.0
        if pipe:                                         # Fbx sem Cb; momento resultante: um Cm só
            if not sec.conjunto:
                cmx = cmy = max(cmx, cmy)
            return linha(k, Fbx_tubo, cmx, cmy)
        return linha(k, fb_x_asd(sec, E, Fy, sec.kz * L, Cb)[0], cmx, cmy)
    por_combo.m2 = True                                  # nucleo.normas.lote passa também o M2 das estações
    return None, por_combo


def razoes_lote(C, P, Mh, M2, M3):
    """H1/H2 (API 6.20–6.22) de cada estação, como no laço de verificar_barra (mesmas operações, mesma ordem)."""
    tubo, api, A, Sx, Sy, Fa_, Fbx_, Fby_, F06, Fex_, Fey_, Fmin, cmx, cmy, Ft_ = C     # Ft_: 0,60·Fy ou o sobrescrito
    t = tubo != 0
    fa = np.abs(P) / A
    fbx, fby = np.where(t, Mh, np.abs(M3)) / Sx, np.where(t, 0.0, np.abs(M2) / Sy)
    t1, t2, t3 = fa / Fa_, fbx / Fbx_, fby / Fby_
    r1a = np.where(fa < Fex_, t1 + cmx * fbx / ((1 - fa / Fex_) * Fbx_), 9.99)
    r2a = fa / F06 + t2
    r1n = np.where(fa < Fmin, t1 + cmx * fbx / ((1 - fa / Fex_) * Fbx_) + cmy * fby / ((1 - fa / Fey_) * Fby_),
                   9.99)
    r2n = fa / F06 + t2 + t3
    flex = np.where(api != 0, np.where(r1a >= r2a, r1a, r2a), np.where(r1n >= r2n, r1n, r2n))
    tracao = np.maximum(fa / Ft_ + fbx / np.maximum(Fbx_, F06) + fby / np.maximum(Fby_, F06), t2 + t3)
    return np.where(P < 0, np.where(t1 <= 0.15, t1 + t2 + t3, flex), tracao)
