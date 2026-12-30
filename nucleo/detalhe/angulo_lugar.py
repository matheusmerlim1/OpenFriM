"""Raio do arco e lugar do texto dos ângulos automáticos (antes em detalhe_lugar.angulos).

Rodada 9b (30/dez — coordenador, CT H: "os tubos 4 e 7 se sobrepõem no mesmo setor, o arco α atravessa as
chamadas"): no detalhe, o texto também pode ir para FORA do setor do ângulo, logo além de uma das pernas
(c["txt_fora"] = (lado, s): lado +1 além da 2ª perna, −1 além da 1ª; s = mm do papel do fim do arco ao centro do
texto, no raio do texto) — o arco se estende até ele. Fica fora quando no meio do setor o texto cai numa peça, numa
linha ou fora do círculo do detalhe."""
from __future__ import annotations

import math

R_TXT = 3.5                        # mm do papel: o texto fica R + R_TXT do vértice
FORA_S = (3.0, 4.5, 6.0, 8.0)      # mm do papel além da perna (texto fora do setor)
PENA_FORA = 1.0                    # o texto fora do setor só quando o do meio tem defeito


def angulo_texto(t1: float, dt: float, R: float, fora=None) -> float:
    """Ângulo (rad) do centro do texto: o meio do arco ou, com fora = (lado, s), além de uma das pernas."""
    if not fora:
        return t1 + dt / 2
    lado, s = fora
    sg = 1.0 if dt >= 0 else -1.0
    d = sg * float(s) / (R + R_TXT)
    return t1 + dt + d if lado > 0 else t1 - d


def angulos(cs: list, S, ocupados: list, rmax: float | None = None, polis=()) -> None:
    """Raio do arco (c["lado"]) de cada ângulo com o texto fora das barras (nem encostado: 0,3 mm) e dos outros
    textos; no detalhe (rmax = raio do círculo no papel) o arco pode ir mais longe — ângulos fechados entre
    diagonais (29/dez, detalhe da mão francesa: "34°" e "19,1°" sobre as barras), se o arco e o texto cabem nele —
    e o texto, fora do setor (acima)."""
    import numpy as np
    from nucleo.detalhe import aparar as AP, arco_livre as AL, detalhe_lugar as DL
    from nucleo.detalhe import formatos as F
    for c in cs:
        melhor = None
        for texto, pts in [(c["texto"], c["pts"])] + list(c.pop("alts", None) or ()):   # ou com a outra referência
            o, a, b = (np.asarray(p, float) for p in pts)
            t1, t2 = math.atan2(*(a - o)[::-1]), math.atan2(*(b - o)[::-1])
            dt = (t2 - t1 + math.pi) % (2 * math.pi) - math.pi
            tm = t1 + dt / 2
            fora_ops = [None] + ([(ld, s) for ld in (1, -1) for s in FORA_S] if rmax else [])
            for R in DL.R_ANG + (DL.R_EXTRA if rmax else ()):
                for fora in fora_ops:
                    tt = angulo_texto(t1, dt, R, fora)
                    x, y = o[0] + (R + R_TXT) * math.cos(tt), o[1] + (R + R_TXT) * math.sin(tt) - 1.2
                    r = DL.caixa_texto(x, y, texto)
                    if R in DL.R_EXTRA and not (R + 8.0 < rmax or AL.no_circulo(o, R, t1, tm, r, rmax)):
                        continue
                    nota = 5 * DL.ret_segs(F.Ret(r.x - 0.3, r.y - 0.3, r.w + 0.6, r.h + 0.6), S) + \
                        10 * sum(r.cruza(q, 0.3) for q in ocupados) + 0.01 * R + \
                        AP.pena_angulo(o, R, t1, tm, r, polis)      # sobre linha (5) pior que dentro da peça (4)
                    if rmax:                                         # detalhe: o texto dentro do círculo
                        nota += 5 * (max(math.hypot(px, py) for px in (r.x, r.x2) for py in (r.y, r.y2)) > rmax)
                        nota += PENA_FORA * bool(fora)
                    if melhor is None or nota < melhor[0]:
                        melhor = (nota, R, r, texto, pts, fora)
        c["lado"], c["texto"], c["pts"] = melhor[1], melhor[3], melhor[4]
        if melhor[5]:
            c["txt_fora"] = melhor[5]
        else:
            c.pop("txt_fora", None)
        ocupados.append(melhor[2])
