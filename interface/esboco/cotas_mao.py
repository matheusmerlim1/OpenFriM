"""Cota do campo em foco na Mão francesa (22/dez: "pode seguir com a cota nas ferramentas que faltam"): para cada
medida do painel (altura e ângulo da inclinada, encontro com a viga, início dela, comprimento do braço, posições dos
pendurais e das transversais, distância entre as mãos, largura da torre, passo do feixe, coluna, guarda-corpo, ponta
do pendural, subida da ancoragem) a cota sai de nucleo.mao_francesa.geometria — as mesmas medidas que o gerador usa
— na 1ª mão francesa da 1ª face, sem gerar a prévia inteira. Campos com lista (várias inclinadas, posição de cada
pendural/transversal, alturas dos corrimãos) mostram uma cota por item. Desenho e foco: interface.cota_campo."""
from __future__ import annotations

import math

import numpy as np

from interface.esboco.cotas_trelica import _cota, _txt, ligar
from nucleo import mao_francesa as MF
from nucleo import mao_francesa_extra as MX
from nucleo import trelica3d as T3

_Z = np.array([0.0, 0.0, 1.0])
CHAVES = {"mf_altura", "mf_angulo", "mf_ponto", "mf_inc_ini", "mf_alturas", "mf_pontos", "mf_passo", "mf_pendurais",
          "mf_pend_pos", "mf_transv_recuo", "mf_transv_passo", "mf_transv_pos", "mf_balanco", "mf_dist",
          "mf_largura", "mf_sobra", "mf_anc_dz", "mf_coluna", "mf_gc_h", "mf_gc_alt", "mf_gc_recuo", "mf_comp"}
INTEIROS = ("mf_n_viga", "mf_n_inc", "mf_n_pend", "mf_n_transv", "mf_pendurais", "mf_transv", "mf_qtd", "mf_n_col")


def _lista(cs: list) -> dict | None:
    """Várias cotas do mesmo campo: a 1ª é a principal, as demais em "mais"."""
    cs = [c for c in cs if c is not None]
    if not cs:
        return None
    return {**cs[0], "mais": cs[1:]}


def cota_mao(chave: str, t: dict, linha=None) -> dict | None:
    """Cota da chave do painel da Mão francesa com os parâmetros t (braço da linha do esboço ou digitado)."""
    t = {**T3.PADRAO, **MF.PADRAO, **t}
    g = MF.geometria(t, linha)
    d, L, x0, sg = g["d"], g["L"], g["x0"], g["sinal"]
    s = np.cross(_Z, d)
    R = g["R0"] + s * g["offs"][0]
    off = 0.12 * max(L, abs(g["H"]), 500.0)
    lado = -sg * _Z                                            # do lado da viga sem a inclinada

    def X(x: float, z: float = 0.0) -> np.ndarray:
        return R + d * x + _Z * z

    def da_raiz(xs: list, f=None) -> dict | None:
        return _lista([_cota(X(0), X(x), lado, _txt(x) if f is None else f(x), off * (1 + 0.6 * k))
                       for k, x in enumerate(xs)])
    incs = g["incs"]
    if chave in ("mf_altura", "mf_alturas"):
        return _lista([_cota(X(x0), X(x0, sg * H), -d, f"H = {_txt(H)}", off * (1 + 0.6 * k))
                       for k, (H, _, _) in enumerate(incs if chave == "mf_alturas" else incs[:1])])
    if chave == "mf_angulo":
        if not incs:
            return None
        H, xe, ang = incs[0]
        r = 0.35 * min(xe - x0, math.hypot(H, xe - x0))
        return {"arco": (X(xe), -d, X(x0, sg * H) - X(xe), r), "texto": _graus(ang), "p1": X(xe), "p2": X(xe)}
    if chave in ("mf_ponto", "mf_pontos"):
        xs = [xe for _, xe, _ in incs]
        return da_raiz(xs if chave == "mf_pontos" else xs[:1],
                       lambda x: _txt(x) + (" (ponta)" if abs(x - L) < 0.5 else ""))
    if chave == "mf_inc_ini":
        return _cota(X(0), X(x0), lado, _txt(x0), off)
    if chave == "mf_comp":
        return _cota(X(0), X(L), lado, _txt(L), off)
    if chave in ("mf_pendurais", "mf_pend_pos"):
        return da_raiz(g["pend_x"])
    if chave == "mf_transv_pos":
        return da_raiz(g["trans"])
    tr = g["trans"]
    if chave == "mf_transv_recuo":
        return _cota(X(L), X(tr[0]), lado, _txt(L - tr[0]), off) if tr else None
    if chave == "mf_transv_passo":
        return _cota(X(tr[0]), X(tr[1]), lado, _txt(abs(tr[0] - tr[1])), off) if len(tr) > 1 else None
    if chave == "mf_balanco":
        if not tr:
            return None
        p = g["R0"] + d * tr[0] + s * max(g["offs"])
        return _cota(p, p + s * float(t["mf_balanco"]), d, _txt(float(t["mf_balanco"])), off * 0.6)
    if chave == "mf_dist":
        os_ = g["offs"]
        return _cota(g["R0"] + s * os_[0], g["R0"] + s * os_[1], -d, _txt(abs(os_[1] - os_[0])), off) \
            if len(os_) > 1 else None
    if chave == "mf_largura":
        return _cota(g["faces"][1][0], g["R0"], lado, _txt(float(t["mf_largura"])), off) if g["duas"] else None
    return _extras(chave, t, g, X, off)


def _graus(a: float) -> str:
    from nucleo import idioma as I
    from nucleo.cota_geo import texto_valor
    return I.numeros(texto_valor({"tipo": "angulo", "valor": round(float(a), 1)}))


def _extras(chave: str, t: dict, g: dict, X, off: float) -> dict | None:
    """Feixe, pendural, coluna, guarda-corpo e ancoragem (nucleo.mao_francesa.segmentos e mao_francesa_extra)."""
    d, L, x0, sg = g["d"], g["L"], g["x0"], g["sinal"]
    passo, D, sobra = float(t["mf_passo"]), float(t.get("diametro", 48.3)), float(t["mf_sobra"])
    nv = int(t["mf_n_viga"])
    hv = (nv - 1) * passo / 2 + D / 2 + sobra
    afast = bool(t.get("afastados", False))
    if chave == "mf_passo":
        if nv < 2:
            return None
        xm, z0 = (x0 + g["xe"]) / 2 if g["incs"] else L / 2, -(nv - 1) * passo / 2
        return _cota(X(xm, z0), X(xm, z0 + passo), d, _txt(passo), 0.6 * off)
    if chave == "mf_sobra":
        if not afast or not g["pend"]:
            return None
        x = g["pend"][0]
        lateral = np.cross(_Z, d) * D
        return _cota(X(x, -sg * (hv - sobra)) + lateral, X(x, -sg * hv) + lateral, d, _txt(sobra), 0.5 * off)
    if chave == "mf_coluna":
        col = float(t["mf_coluna"])
        return _cota(X(x0), X(x0, -col), -d, _txt(col), off) if col > 0 else None
    if chave == "mf_anc_dz":
        dz = float(t["mf_anc_dz"])
        if t["mf_suporte"] != "cabos" or abs(dz) < 1e-6:
            return None
        anc = np.array([t["mf_anc_x"], t["mf_anc_y"], t["mf_anc_z"]], float)
        return _cota(anc, anc + _Z * dz, -d, _txt(dz), off * 0.6)
    gh, alts = MX.guarda(t, hv - sobra + D / 2)
    xp = L - float(t["mf_gc_recuo"])
    if gh <= 0:
        return None
    if chave == "mf_gc_h":
        return _cota(X(xp), X(xp, gh), d, _txt(gh), off * 0.6)
    if chave == "mf_gc_recuo":
        return _cota(X(L, gh), X(xp, gh), _Z, _txt(L - xp), off * 0.4) if L - xp > 0.5 else None
    if chave == "mf_gc_alt":
        xc = xp + (D if afast else 0.0)
        return _lista([_cota(X(xc), X(xc, h), d, _txt(h), off * (0.6 + 0.5 * k)) for k, h in enumerate(alts)])
    return None


def cota_do_campo(ctrl, chave: str, digitado=None) -> dict | None:
    """Cota do campo `chave` do painel aberto da Mão francesa (ControleEsboco); digitado = valor ainda sem Enter."""
    if ctrl.ferr_solda != MF.TIPO or chave not in CHAVES:
        return None
    t = ctrl._feature_previa()
    if digitado is not None:
        t[chave] = int(digitado) if chave in INTEIROS else digitado
    ls = {ln["id"]: ln for ln in ctrl.linhas}
    ids = [i for i in ctrl._fs.get("linhas", []) if i in ls]
    try:
        return cota_mao(chave, t, ls[ids[0]] if ids else None)
    except (ValueError, KeyError, TypeError, ZeroDivisionError, IndexError):
        return None


def registrar(ctrl) -> int:
    return ligar(ctrl, CHAVES, cota_do_campo)
