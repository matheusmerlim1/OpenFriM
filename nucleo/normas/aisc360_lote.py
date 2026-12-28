"""Lote da AISC 360-16/22 (nucleo.normas.lote): constantes por barra (preparar_lote) e razões H1-1/H3-6 de todas as
estações de uma vez (razoes_lote, razoes_lote_22) — as mesmas contas de aisc360_16.verificar_barra.

Saiu de nucleo/normas/aisc360_16.py (tempo r50, organização: o arquivo tinha 399 linhas), o mesmo código na mesma
ordem; aisc360_16 continua exportando os quatro nomes. As funções da norma são lidas do módulo na hora da chamada
(aisc360_16 importa este no fim)."""
from __future__ import annotations

import math

import numpy as np

from . import aisc360_16 as A
from . import aisc_h1 as H1
from .sobrescritas import cb_da_secao


def preparar_lote(sec, E, nu, Fy, L, metodo: str = "ASD", gama_m: float | None = None, edicao: int = 16,
                  **_):
    """Constantes da barra para nucleo.normas.lote: (tubo, Pc compressão, Pc tração, Mcx, Mcy) — as mesmas contas
    de verificar_barra; Mcx de I e U depende do Cb de cada combinação. None = sem lote (cantoneira simples ou
    dupla, divisor nulo) → a barra vai pela verificar_barra inteira. Colunas 12–14: Vc2, Vc3, Tc do tubo retangular
    (H3-6 em razoes_lote; ∞ nas outras formas: a torção nunca é significativa)."""
    fator = A._fator(metodo, gama_m, _.get("fatores", ()))
    if sec.forma == "Box/Tube":                      # tubo retangular (aisc_tubo_ret): linha fixa, H3-6 no lote
        from nucleo.normas.aisc_tubo_ret import capacidades
        c = capacidades(sec, E, Fy, L, fator, edicao)
        lin = tuple(float(c[k]) for k in ("Pc_c", "Pc_t", "Mcx", "Mcy", "Vc2", "Vc3", "Tc"))
        if not all(lin):
            return None
        return (0.0,) + lin[:4] + H1.NEUTRA + lin[4:], None
    if sec.forma not in ("I/Wide Flange", "Channel", "Pipe"):
        return None
    G = E / (2 * (1 + nu)) if gama_m else A.G_AISC  # AISC: 11 200 ksi como o SAP2000 (erros-29); DNV: do material
    cc, ct, c3, c2 = sec.cap_fixo                    # capacidades sobrescritas no SAP2000 (erros-30)
    Pc_c = fator("c") * (cc or A.compressao(sec, E, G, Fy, L)[0])
    Pc_t = fator("tr") * ct if ct else A.pc_tracao(sec, Fy, fator)
    Mcy = fator("b") * (c2 or A.flexao_fraca(sec, E, Fy, edicao)[0])
    if not (Pc_c and Pc_t):
        return None
    tubo = 1.0 if sec.forma == "Pipe" and not sec.conjunto else 0.0

    def linha(Mnx, h1=None):
        Mcx = fator("b") * (c3 or Mnx)                 # Mn3 sobrescrito: sem as regras H1.2/H1.3 (erros-30)
        return (tubo, Pc_c, Pc_t, Mcx, Mcy) + ((not c3 and h1) or H1.NEUTRA) + SEM_TORCAO if Mcx else None

    def por_combo(combo, xs, m3s):
        Cb = cb_da_secao(sec, A.pares(xs, m3s), L, A.cb)
        return linha(A.flexao_forte(sec, E, G, Fy, sec.kz * L, Cb)[0], H1.constantes(sec, E, G, Fy, L, Cb, fator,
                                                                                    metodo, gama_m, edicao))
    if sec.forma == "Pipe":                          # F8: Mnx não depende do Cb
        lin = linha(A.flexao_forte(sec, E, G, Fy, sec.kz * L, 1.0)[0])
        return None if lin is None else (lin, None)
    return None, por_combo


SEM_TORCAO = (math.inf, math.inf, math.inf)         # Vc2, Vc3, Tc da linha do lote fora do tubo retangular


def razoes_lote(C, P, Mh, M2, M3, V2=None, V3=None, T=None, vmax=False):
    """H1-1 de cada estação, como no laço de verificar_barra (mesmas operações, mesma ordem); com V2, V3, T, a H3-6
    do tubo retangular onde |T| > 0,2·Tc (aisc_tubo_ret.razao_estacao; vmax = 360-22)."""
    tubo, Pc_c, Pc_t, Mcx, Mcy = C[:5]
    t = tubo != 0
    Mrx, Mry = np.where(t, Mh, np.abs(M3)), np.where(t, 0.0, np.abs(M2))
    neg = P < 0
    a = np.where(neg, -P, P) / np.where(neg, Pc_c, Pc_t)
    mx, my = Mrx / Mcx, np.where(Mcy != 0, Mry / Mcy, 0.0)
    r = np.where(a >= 0.2, a + 8 / 9 * (mx + my), a / 2 + mx + my)
    r = H1.razoes(C[5:12], P, Mrx, Mry, Mcy, my, a, r) if len(C) > 5 else r
    if len(C) > 12 and T is not None:
        Vc2, Vc3, Tc = C[12:15]
        At = np.abs(T)
        h36 = At > 0.2 * Tc
        if h36.any():
            from nucleo.normas.aisc_tubo_ret import parcela_vt
            v = parcela_vt(np.abs(V2) / Vc2, np.abs(V3) / Vc3, At / Tc, vmax)
            r = np.where(h36, a + mx + my + v * v, r)
    return r


razoes_lote.torcao = True                            # nucleo.normas.lote passa V2, V3, T


def razoes_lote_22(C, P, Mh, M2, M3, V2=None, V3=None, T=None):
    """razoes_lote da AISC 360-22: na H3-6 só o maior dos dois cortantes (como o SAP2000 26)."""
    return razoes_lote(C, P, Mh, M2, M3, V2, V3, T, vmax=True)


razoes_lote_22.torcao = True
