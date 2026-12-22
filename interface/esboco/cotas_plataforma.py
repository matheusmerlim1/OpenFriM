"""Cota do campo em foco na Plataforma sobre esboço (22/dez: "pode seguir com a cota nas ferramentas que faltam"):
altura da plataforma, altura de cada nível, vãos dos montantes (longarinas e largura), espaçamento das travessas,
pontas das travessas, alturas do corrimão, do travessão e do rodapé e o giro das longarinas — com o quadro e a grade
em planta de nucleo.andaime_plataforma (quadro, planta, _trav_pos: as mesmas contas do gerador), sem gerar a prévia
inteira. Desenho e foco: interface.cota_campo."""
from __future__ import annotations

import math

import numpy as np

from interface.esboco.cotas_trelica import _cantos, _cota, _real, _txt, _u, ligar
from nucleo import andaime as A
from nucleo import andaime_plataforma as AP
from nucleo import trelica3d as T3

CHAVES = {"altura", "nivel", "vao_c", "vaos_c", "vao_l", "vaos_l", "plat_esp_t", "plat_ponta", "plat_gc_h",
          "plat_gc_meio", "plat_rodape", "plat_giro"}


def cota_plataforma(chave: str, v: dict, cantos) -> dict | None:
    """Cota da chave com os valores v do painel da Plataforma sobre o contorno `cantos` (3D)."""
    t = {**T3.PADRAO, **AP.PADRAO, **v}
    giro = float(t.get("plat_giro", 0.0) or 0.0)
    O, u, w, n, P2 = AP.quadro(cantos, giro)
    alt, niv = float(t["altura"]), float(t["nivel"])
    nk = max(1, math.ceil(alt / niv - 1e-9))
    ss, tt = [p[0] for p in P2], [p[1] for p in P2]
    s0, t0 = min(ss), min(tt)
    larg = max(max(ss) - s0, max(tt) - t0, 500.0)
    off = 0.12 * max(alt, larg)

    def X(s: float, tv: float, z: float = 0.0) -> np.ndarray:
        return O + u * s + w * tv + n * z
    c2 = np.mean(np.array(P2, float), axis=0)
    p0 = P2[0]
    fora = _u(X(*p0) - X(*c2))                                 # do centro para o 1º canto
    if chave == "altura":
        return _cota(X(*p0), X(*p0, alt), fora, _txt(alt), off)
    if chave == "nivel":
        return _cota(X(*p0), X(*p0, alt / nk), fora, _real(alt / nk, niv), off)
    if chave in ("vao_c", "vaos_c"):
        xs = A.posicoes(max(ss) - s0, t.get("modo_c", "iguais"), float(t["vao_c"]), t.get("vaos_c", ""))
        return _cota(X(s0 + xs[0], t0), X(s0 + xs[1], t0), -w, _txt(xs[1] - xs[0]), off) if len(xs) > 1 else None
    if chave in ("vao_l", "vaos_l"):
        ts = A.posicoes(max(tt) - t0, t.get("modo_l", "iguais"), float(t["vao_l"]), t.get("vaos_l", ""))
        return _cota(X(s0, t0 + ts[0]), X(s0, t0 + ts[1]), -u, _txt(ts[1] - ts[0]), off) if len(ts) > 1 else None
    if chave == "plat_giro":
        if abs(giro) < 0.05:
            return None
        d0 = AP.quadro(cantos, 0.0)[1]
        from interface.esboco.cotas_mao import _graus
        return {"arco": (X(*p0), d0, u, 0.25 * larg), "texto": _graus(giro), "p1": X(*p0), "p2": X(*p0)}
    g = AP.planta(P2, float(t["vao_c"]), float(t["vao_l"]), t.get("modo_c", "iguais"), t.get("modo_l", "iguais"),
                  t.get("vaos_c", ""), t.get("vaos_l", ""), str(t["plat_modo_t"]), float(t["plat_esp_t"]),
                  int(t["plat_n_t"]), float(t["plat_ponta"]))
    if chave == "plat_esp_t":
        xs = AP._trav_pos(g["xs"], str(t["plat_modo_t"]), float(t["plat_esp_t"]), int(t["plat_n_t"]))
        if len(xs) < 2:
            return None
        return _cota(X(xs[0], t0, alt), X(xs[1], t0, alt), -w, _real(xs[1] - xs[0], float(t["plat_esp_t"])),
                     off * 0.6)
    if chave == "plat_ponta":
        p = float(t["plat_ponta"])
        if not g["trav"] or p <= 0:
            return None
        x, pedacos = g["trav"][0]
        c = pedacos[0][0]
        return _cota(X(x, c, alt), X(x, c + p, alt), -u, _txt(p), off * 0.4)
    if chave in ("plat_gc_h", "plat_gc_meio", "plat_rodape"):
        h = float(t[chave])
        if t.get("plat_gc", "com") != "com" or h <= 0:
            return None
        return _cota(X(*p0, alt), X(*p0, alt + h), fora, _txt(h), off * 0.5)
    return None


def cota_do_campo(ctrl, chave: str, digitado=None) -> dict | None:
    if ctrl.ferr_solda != AP.TIPO or chave not in CHAVES:
        return None
    ids = ctrl._fs.get("linhas") or []
    cantos = _cantos(ctrl.linhas, ids) if ids else None
    if cantos is None:
        return None
    v = ctrl._valores()
    if digitado is not None:
        v[chave] = digitado
    try:
        return cota_plataforma(chave, v, cantos)
    except (ValueError, KeyError, TypeError, ZeroDivisionError, IndexError):
        return None


def registrar(ctrl) -> int:
    return ligar(ctrl, CHAVES, cota_do_campo)
