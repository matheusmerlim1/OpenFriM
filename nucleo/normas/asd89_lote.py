"""Lote da AISC ASD 1989 / API RP 2A-WSD (nucleo.normas.lote): constantes de cada combinação (preparar_lote) e
razões H1/H2 de todas as estações de uma vez (razoes_lote) — as mesmas contas de asd89.verificar_barra.

Saiu de nucleo/normas/asd89.py (tempo r50, organização: o arquivo tinha 380 linhas), o mesmo código na mesma
ordem; asd89 continua exportando os dois nomes. As funções da norma são lidas do módulo na hora da chamada
(asd89 importa este no fim; os testes que trocam asd89.cm_cb_segmento/cm_cb_listas continuam valendo)."""
from __future__ import annotations

import numpy as np

from . import asd89 as S
from .aisc360_16 import Secao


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
        fy_fa, Fb_tubo, _eq = S.tubo_api(sec, E, Fy)
    klr = S.klr_u(sec, E, nu, L)
    Fa = S.fa_aisc(E, fy_fa, klr, S.qs_u(sec, Fy))[0]
    Fex, Fey = S._fe(E, sec.kx * L / rx), S._fe(E, sec.ky * L / ry)
    Fa, Fby = sec.cap_fixo[0] or Fa, sec.cap_fixo[3] or (Fb_tubo if tubo_api_ else S.fb_y_asd(sec, Fy)[0])   # erros-30
    tubo = 1.0 if sec.forma == "Pipe" and not sec.conjunto else 0.0
    fixas = (tubo, 1.0 if tubo_api_ else 0.0, sec.A, sec.Sx, sec.Sy or 1e-9)

    def linha(k, Fbx, cmx, cmy):
        Fbx = sec.cap_fixo[2] or Fbx                                 # Fb3 sobrescrita (erros-30)
        Fa_, Fbx_, Fby_, F06 = Fa * k, Fbx * k, Fby * k, 0.60 * Fy * k
        Fex_, Fey_ = Fex * k, Fey * k
        if not (Fa_ and Fbx_ and Fby_ and F06 and sec.Sx):
            return None
        return fixas + (Fa_, Fbx_, Fby_, F06, Fex_, Fey_, min(Fex_, Fey_), cmx, cmy, sec.cap_fixo[1] * k or F06)
    Fbx_tubo = (Fb_tubo if tubo_api_ else S.fb_x_asd(sec, E, Fy, sec.kz * L, 1.0)[0]) if sec.forma == "Pipe" else None

    def por_combo(combo, xs, m3s, m2s, seg=None):
        pipe = sec.forma == "Pipe"
        t = None if seg is None else S.cm_cb_segmento(seg, cm, not pipe)
        cmx, cmy, Cb = S.cm_cb_listas(xs, m3s, m2s, cm, not pipe) if t is None else t
        if api:                                          # API RP 2A: o Cm da opção sempre
            cmx = cmy = cm
        cmx, cmy, Cb = sec.cm_fixo[0] or cmx, sec.cm_fixo[1] or cmy, sec.cb_fixo or Cb    # sobrescritas (erros-28)
        if not (sec.cb_fixo or pipe) and 0 < sec.xl_cb < 1 and len(xs):        # XLMinor < 1 (erros-29)
            Cb = S._SO.cb_asd_trecho(xs, m3s, L, sec.xl_cb, api)
        k = 4 / 3 if combo in combos_13 else 1.0
        if pipe:                                         # Fbx sem Cb; momento resultante: um Cm só
            if not sec.conjunto:
                cmx = cmy = max(cmx, cmy)
            return linha(k, Fbx_tubo, cmx, cmy)
        return linha(k, S.fb_x_asd(sec, E, Fy, sec.kz * L, Cb)[0], cmx, cmy)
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
