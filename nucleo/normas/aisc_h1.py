"""Interação força normal × flexão da AISC 360-16 nos perfis I como o SAP2000 26 a aplica (24/dez, medido numa viga
W200X26.6 biapoiada com força axial e momentos de extremidade; o SAP2000 é a referência do OpenFriM):

- H1.2 (tração): Cb × √(1 + α·Pr/Pey), Pey = π²·E·Iy/Ly², α = 1,5 no ASD da 360-16 (o valor da edição 2005, que o
  SAP2000 mantém; 1,6 na 2016), 1,6 no ASD da 360-22 (erros-30: viga 5 do pórtico r24 0,437643 → 0,437564 = SAP2000
  26) e 1,0 no LRFD; Mn continua limitado a Mp e à flambagem local da mesa;
- H1.3 (compressão ou força nula, M22 desprezível: Mry/Mcy ≤ MY_H13 = 0,001 — erros-23, medido no SAP2000 26:
  0,0010 → H1.3, 0,0011 → H1-1, igual com 3 níveis de Mrx; antes 0,05 e a razão saía menor):
  razão = min(H1.1, max(H1.3a, H1.3b)), com
  H1.3a = H1-1a/b com o Mc no plano da flexão (sem FLT: Mn com Lb = 0) e
  H1.3b = max(Pr/Pc·(1,5 − 0,5·Pr/Pc) + (Mrx/(Cb·Mc1))², Mrx/(Cb·Mc1)), Mc1 = FLT com Cb = 1 limitada a Mp
  (Cb·Mc1 pode passar de Mp) — o SAP2000 compara também só o termo do momento (transição suave com força quase nula).

Só AISC 360 (ASD/LRFD sem γm): na DNV (γm) e nos demais perfis a interação continua a H1.1 de aisc360_16.
Coluna da linha do lote (nucleo.normas.lote): (kI, Cb·Mltb1, Mcap, kt, Mcx no plano, Cb·Mc1, 1/Ω ou φ)."""
from __future__ import annotations

import math

import numpy as np

ALFA = {"ASD": 1.5, "LRFD": 1.0}
ALFA_22 = {"ASD": 1.6, "LRFD": 1.0}                   # 360-22 no SAP2000 26 (erros-30)
MY_H13 = 0.001                                         # Mry/Mcy acima disso: H1.1 (SAP2000 26)
NEUTRA = (0.0, 1.0, 1.0, 0.0, 1.0, 1.0, 1.0)          # linha sem as regras (U, tubo, DNV)
FORMAS = ("I/Wide Flange", "Rectangular", "Double Channel")   # barra retangular e dupla U: como o I (erros-33)


def constantes(sec, E, G, Fy, L, Cb, fator, metodo, gama_m, edicao: int = 16) -> tuple | None:
    """As 7 constantes da barra na combinação (Cb dela), ou None se as regras não valem."""
    if sec.forma not in FORMAS or gama_m or metodo not in ALFA or sec.conjunto or sec.composto:
        return None
    from .aisc360_16 import flexao_forte
    d1 = flexao_forte(sec, E, G, Fy, sec.kz * L, 1.0)[1]
    Mp, Mcap = d1["Mp"], min(d1["Mp"], d1["Mflb"])
    Ly = sec.ky * L
    kt = (ALFA_22 if edicao >= 22 else ALFA)[metodo] * Ly ** 2 / (math.pi ** 2 * E * sec.Iy) if Ly > 0 and sec.Iy > 0 else 0.0
    fb = fator("b")
    return (1.0, Cb * d1["Mltb1"], Mcap, kt, fb * Mcap, Cb * fb * min(d1["Mltb1"], Mp), fb)


def _h1(a, mx, my):
    return (a + 8 / 9 * (mx + my), "H1-1a") if a >= 0.2 else (a / 2 + mx + my, "H1-1b")


def razao(P, Mrx, Mry, Pc_c, Pc_t, Mcx, Mcy, c, Cb) -> tuple[float, str, float, float]:
    """(razão, equação, Mcx usado, Cb usado) de uma estação, com as constantes c de constantes()."""
    my = Mry / Mcy if Mcy else 0.0
    _, MltbCb, Mcap, kt, Mcxp, CbMc1, fb = c
    if P > 0:                                        # H1.2
        f = math.sqrt(1 + kt * P)
        Mct = fb * min(MltbCb * f, Mcap)
        r, eq = _h1(P / Pc_t, Mrx / Mct, my)
        return r, eq, Mct, Cb * f
    a = -P / Pc_c
    r, eq = _h1(a, Mrx / Mcx, my)
    if my > MY_H13 or (not Mcy and Mry):
        return r, eq, Mcx, Cb
    ra, eqa = _h1(a, Mrx / Mcxp, my)
    m1 = Mrx / CbMc1
    rb = max(a * (1.5 - 0.5 * a) + m1 * m1, m1)
    if max(ra, rb) < r:
        return (ra, "H1.3a," + eqa, Mcxp, Cb) if ra >= rb else (rb, "H1.3b,H1-2", CbMc1, Cb)
    return r, eq, Mcx, Cb


def razoes(C, P, Mrx, Mry, Mcy, my, a0, r0):
    """A razao() nas estações do lote (vetores): C = colunas 5–11 da linha; r0 = H1.1 de aisc360_16.razoes_lote."""
    kI, MltbCb, Mcap, kt, Mcxp, CbMc1, fb = C
    if not (kI != 0).any():
        return r0
    t = P > 0
    with np.errstate(all="ignore"):
        Mct = fb * np.minimum(MltbCb * np.sqrt(1 + kt * np.where(t, P, 0.0)), Mcap)
        mxt = Mrx / Mct
        rt = np.where(a0 >= 0.2, a0 + 8 / 9 * (mxt + my), a0 / 2 + mxt + my)
        mxa = Mrx / Mcxp
        ra = np.where(a0 >= 0.2, a0 + 8 / 9 * (mxa + my), a0 / 2 + mxa + my)
        m1 = Mrx / CbMc1
        rb = np.maximum(a0 * (1.5 - 0.5 * a0) + m1 * m1, m1)
        r3 = np.where((my > MY_H13) | ((Mcy == 0) & (Mry != 0)), r0, np.minimum(r0, np.maximum(ra, rb)))
    return np.where(kI != 0, np.where(t, rt, r3), r0)
