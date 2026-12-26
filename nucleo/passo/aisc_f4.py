"""Passo a passo da F4/F5 da AISC 360 (perfil I com alma não compacta ou esbelta), com as contas de
nucleo.normas.aisc_f4 (erros-14)."""
from __future__ import annotations

import math

from nucleo.normas import aisc360_16 as A
from nucleo.normas.aisc_f4 import flexao_f4_f5
from nucleo.passo.base import _eq, _n


def passo_f4(doc, sec, E, Fy, Lz, Cb) -> float:
    """Escreve a F4 (ou F5) e devolve Mn (N·mm)."""
    h = sec.d - 2 * sec.tf
    lpw, lrw = 3.76 * math.sqrt(E / Fy), 5.70 * math.sqrt(E / Fy)
    lp, lr = 0.38 * math.sqrt(E / Fy), A.lr_mesa(sec, E, Fy)
    Mn, d = flexao_f4_f5(sec, E, Fy, Lz, Cb, lp, lr)
    f5 = h / sec.tw > lrw
    _eq(doc, f"h/t.w = {_n(h / sec.tw, 1)}; lambda.pw = 3.76*sqrt(E/F.y) = {_n(lpw, 1)}; lambda.rw = 5.70*sqrt(E/F.y) "
             f"= {_n(lrw, 1)}", "  (Tab. B4.1b caso 15: alma esbelta, F5)" if f5 else
        "  (Tab. B4.1b caso 15: alma não compacta, F4)")
    a_w = h * sec.tw / (sec.bf * sec.tf)
    rt = sec.bf / math.sqrt(12 * (1 + a_w / 6))
    _eq(doc, f"a.w = h*t.w/(b.f*t.f) = {_n(a_w, 3)}; r.t = b.f/sqrt(12*(1 + a.w/6)) = {_n(rt, 2)}'mm",
        "  (F4-11, F4-12)")
    if f5:
        _eq(doc, f"R.pg = 1 - a.w/(1200 + 300*a.w)*(h/t.w - 5.7*sqrt(E/F.y)) = {_n(d['Rpg'], 4)}", "  (F5-6)")
    else:
        _eq(doc, f"R.pc = M.p/M.yc - (M.p/M.yc - 1)*(lambda - lambda.pw)/(lambda.rw - lambda.pw) = {_n(d['Rpc'], 4)}",
            "  (F4-9b)")
    _eq(doc, f"L.p = 1.1*r.t*sqrt(E/F.y) = {_n(d['Lp'], 0)}'mm; L.r = {_n(d['Lr'], 0)}'mm; L.b = {_n(Lz, 0)}'mm; "
             f"C.b = {_n(Cb, 3)}", "  (F5-5)" if f5 else "  (F4-7, F4-8)")
    _eq(doc, f"lambda.f = b.f/(2*t.f) = {_n(sec.bf / (2 * sec.tf), 2)}; lambda.pf = {_n(lp, 2)}; "
             f"lambda.rf = {_n(lr, 2)}")
    _eq(doc, f"M.n = {_n(Mn / 1e6, 2)}'kN*'m", f"  ({d['eq']})")
    return Mn
