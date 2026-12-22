"""Cota do campo em foco no Guarda-corpo (22/dez): altura do corrimão, comprimento máximo entre postes (o 1º vão de
verdade, com o pedido entre parênteses quando o gerador arredonda), altura de cada travessa, do rodapé e o
afastamento da linha — com nucleo.guarda_corpo.geometria (as mesmas contas do gerador), no 1º poste da linha
escolhida/criada. Desenho e foco: interface.cota_campo."""
from __future__ import annotations

import numpy as np

from interface.esboco.cotas_trelica import _cota, _real, _txt, _u, ligar
from nucleo import guarda_corpo as GC
from nucleo import trelica3d as T3

CHAVES = {"gc_h", "gc_vao", "gc_trav", "gc_rodape", "gc_afast"}
_Z = np.array([0.0, 0.0, 1.0])


def cota_gc(chave: str, t: dict, linhas: list) -> dict | None:
    """Cota da chave com os valores t do painel sobre as polilinhas `linhas` [(pontos, fechada)]."""
    t = {**T3.PADRAO, **GC.PADRAO, **t}
    g = GC.geometria(t, linhas)
    if not g["vaos"]:
        return None
    H = float(t["gc_h"])
    a, b = g["vaos"][0]
    lado = _u(GC._normal(a, b))                                # para fora do 1º vão, em planta
    off = 0.15 * max(H, 500.0)
    if chave == "gc_h":
        return _cota(a, a + H * _Z, -_u(b - a), _txt(H), off)
    if chave == "gc_vao":
        return _cota(a + H * _Z, b + H * _Z, _Z, _real(float(np.linalg.norm(b - a)), float(t["gc_vao"])), off * 0.5)
    if chave == "gc_trav":
        hs = g["alturas"]["travessao"]
        cs = [_cota(b, b + h * _Z, _u(b - a), _txt(h), off * (0.4 + 0.25 * k)) for k, h in enumerate(hs)]
        cs = [c for c in cs if c is not None]
        return {**cs[0], "mais": cs[1:]} if cs else None
    if chave == "gc_rodape":
        r = float(t["gc_rodape"])
        return _cota(b, b + r * _Z, _u(b - a), _txt(r), off * 0.4) if r > 0 else None
    if chave == "gc_afast":
        e = float(t["gc_afast"])
        if abs(e) < 0.5:
            return None
        base = a - e * lado                                     # o ponto da linha do esboço sob o 1º poste
        return _cota(base, a, -_u(b - a), _txt(abs(e)), off * 0.4)
    return None


def cota_do_campo(ctrl, chave: str, digitado=None) -> dict | None:
    if ctrl.ferr_solda != GC.TIPO or chave not in CHAVES:
        return None
    v = ctrl._valores()
    if digitado is not None:
        v[chave] = digitado
    try:
        return cota_gc(chave, v, ctrl.linhas_gc())
    except (ValueError, KeyError, TypeError, ZeroDivisionError, IndexError):
        return None


def registrar(ctrl) -> int:
    return ligar(ctrl, CHAVES, cota_do_campo)
