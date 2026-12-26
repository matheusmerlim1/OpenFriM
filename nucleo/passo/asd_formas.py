"""Passo a passo da AISC ASD 89 / API RP 2A-WSD do tubo retangular, da cantoneira simples e da dupla cantoneira
(nucleo.normas.asd89_formas, erros-13) — as mesmas contas da verificação."""
from __future__ import annotations

import math

from nucleo.normas import asd89 as S
from nucleo.normas import asd89_formas as F
from nucleo.passo.base import _eq, _n


def flambagem_asd_formas(doc, sec, E, nu, Fy, L, acrescimo=False, api=False) -> dict:
    k = 4 / 3 if acrescimo else 1.0
    Lx, Ly = sec.kx * L, sec.ky * L
    doc.par("1. Compressão — tensão admissível (AISC E2), como o SAP2000.", negrito=True)
    if sec.forma == "Box/Tube":
        Q = F.qa_box(sec, Fy, api)
        klr = max(Lx / sec.rx, Ly / sec.ry)
        _eq(doc, f"K*L/r = max(L.x/r.x, L.y/r.y) = {_n(klr, 1)}")
        if Q < 1:
            _eq(doc, f"Q = Q.a = {_n(Q, 4)}", "  (Apêndice B5.2: largura efetiva das paredes esbeltas, f = 0,60·Fy)")
        Am, I33m, _i22, sxm, _s = F.efetiva_box(sec, Fy, False)
        Aa, _i33, I22a, _s2, sya = F.efetiva_box(sec, Fy, True) if api else (Am, 0, sec.Iy, 0, sec.Sy)
        Fex, Fey = S._fe(E, Lx / math.sqrt(I33m / Am)), S._fe(E, Ly / math.sqrt(I22a / Aa))
        if Am < sec.A or (api and Aa < sec.A):
            _eq(doc, f"S.x,ef = {_n(sxm, 0)}'mm^3; S.y,ef = {_n(sya, 0)}'mm^3",
                "  (seção efetiva, f = 0,60·Fy: mesas no eixo x; almas no eixo y da API — fb e F'e, como o SAP2000)")
    elif sec.forma == "Angle":
        (_Iw, _cw, _nw), (Iz, _cz, _nz) = F.eixos_l(sec)
        rz = math.sqrt(Iz / sec.A)
        Q = F.qs_aba(max(sec.d / sec.tw, sec.bf / sec.tf), Fy)
        klr = max(max(sec.kx, sec.ky) * L / rz, F.klr_l(sec, E, nu, L))       # flexo-torção (erros-20)
        if klr > max(sec.kx, sec.ky) * L / rz:
            _eq(doc, f"K*L/r = {_n(klr, 1)}", "  (maior de L.x/r.x, L.y/r.y e da flexo-torção da E4 da AISC 360, como o "
                                              "SAP2000)")
        else:
            _eq(doc, f"K*L/r.z = {_n(klr, 1)}", "  (eixo principal fraco da cantoneira)")
        Fex, Fey = S._fe(E, Lx / sec.rx), S._fe(E, Ly / rz)
    else:
        from nucleo.normas.aisc_dupla_cantoneira import geometria
        geo = geometria(sec)
        Q = F.qs_aba(max(sec.d, geo["b"]) / geo["t"], Fy)
        klr = F.klr_2l(sec, E, nu, L)
        _eq(doc, f"K*L/r = {_n(klr, 1)}", "  (maior de L.x/r.x, L.y/r.y e da flexo-torção da E4 da AISC 360, como o "
                                          "SAP2000)")
        Fex, Fey = S._fe(E, Lx / sec.rx), S._fe(E, Ly / sec.ry)
    if sec.forma != "Box/Tube" and Q < 1:
        _eq(doc, f"Q = Q.s = {_n(Q, 4)}", "  (Apêndice B5: aba esbelta)")
    Fa, eq_a = S.fa_aisc(E, Fy, klr, Q)
    _eq(doc, f"F.a = {_n(Fa, 1)}'MPa", f"  ({eq_a})")
    _eq(doc, f"F.ex' = {_n(Fex, 1)}'MPa; F.ey' = {_n(Fey, 1)}'MPa", "  (H1, amplificação)")
    doc.par("2. Flexão — tensão admissível (capítulo F).", negrito=True)
    fk = Fy / S.KSI
    if sec.forma == "Box/Tube":
        Fb, eq, _classe = F.fb_box(sec, Fy, sec.kz * L, -1.0, 0.0, api)
        _eq(doc, f"F.bx = F.by = {_n(Fb, 1)}'MPa", f"  ({eq}; sem compressão e M1/M2 = −1)")
    elif sec.forma == "Angle":
        lam = max(sec.d / sec.tw, sec.bf / sec.tf)
        Fb = (0.66 if lam <= 65 / math.sqrt(fk) else 0.60 * Q) * Fy
        _eq(doc, f"b/t = {_n(lam, 2)}; 65/sqrt(F.y) = {_n(65 / math.sqrt(fk), 2)}; F.b = {_n(Fb, 1)}'MPa",
            "  (eixos principais w e z; Fy em ksi)")
    else:
        Fb = 0.60 * Fy * Q
        _eq(doc, f"F.bx = F.by = 0.60*F.y = {_n(Fb, 1)}'MPa", "  (F1-5)")
    if k > 1:
        doc.par("Combinação com carga ambiental de projeto: tensões admissíveis × 4/3 (A5.2 / API 6.1.2).")
    return {"Fa": Fa * k, "Fbx": Fb * k, "Fby": Fb * k}
