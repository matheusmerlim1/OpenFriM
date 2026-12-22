"""Cota do campo em foco no Contraventamento, no Pega viga e no Andaime em volta de um objeto (22/dez: "pode seguir
com a cota nas ferramentas que faltam"). Cada medida sai das funções do gerador — nucleo.andaime.contraventamento
(painéis iguais nas duas linhas), nucleo.pega_viga.geometria (estações, pontas, fileiras, longarinas, montantes e
grampos em coordenadas locais da viga) e nucleo.andaime_envolve (eixo, raio, níveis, anel) — sem gerar a prévia
inteira. Desenho e foco: interface.cota_campo."""
from __future__ import annotations

import math

import numpy as np

from interface.esboco.cotas_trelica import _cota, _real, _txt, _u, ligar
from nucleo import andaime_envolve as AV
from nucleo import pega_viga as PV
from nucleo import trelica3d as T3


# ---- contraventamento ------------------------------------------------------------------------------------------------
def cota_contrav(v: dict, ls: list, ids: list) -> dict | None:
    """"Distância máx. entre horizontais": o 1º painel da 1ª linha (as duas são divididas no mesmo nº de painéis)."""
    por_id = {ln["id"]: ln for ln in ls}
    lns = [por_id[i] for i in ids if i in por_id]
    if len(lns) != 2:
        return None
    a0, a1, b0, b1 = (np.asarray(p, float) for p in (lns[0]["a"], lns[0]["b"], lns[1]["a"], lns[1]["b"]))
    if np.linalg.norm(b0 - a0) + np.linalg.norm(b1 - a1) > np.linalg.norm(b1 - a0) + np.linalg.norm(b0 - a1):
        b0, b1 = b1, b0
    painel = float(v["painel"])
    n = max(1, math.ceil(max(np.linalg.norm(a1 - a0), np.linalg.norm(b1 - b0)) / painel - 1e-9))
    e = _u(a1 - a0)
    fora = a0 - b0 - float((a0 - b0) @ e) * e                  # para longe da outra linha
    passo = float(np.linalg.norm(a1 - a0)) / n
    return _cota(a0, a0 + (a1 - a0) / n, fora, _real(passo, painel), 0.3 * max(passo, 300.0))


# ---- pega viga -------------------------------------------------------------------------------------------------------
CHAVES_PV = {"pv_ini", "pv_fim", "pv_esp", "pv_proj", "pv_proj_dentro", "pv_folga", "pv_folga_alma", "pv_long_y",
             "pv_long_esp", "pv_long_sobra", "pv_mont_L", "pv_mont_ext", "pv_mont_y", "pv_mont_dx", "pv_grampo"}


def cota_pegaviga(chave: str, t: dict) -> dict | None:
    """Cota da chave do painel do Pega viga (feature de prévia t: a viga + os valores do painel)."""
    g = PV.geometria(t)
    a, x1, e3, e2, L = g["quadro"]
    sc, xs, (z_o, z_i, z_l) = g["sc"], g["xs"], g["zs"]
    sg = -1.0 if t.get("pv_lado", "baixo") == "baixo" else 1.0
    off = max(sc["d"], sc["bf"], 200.0) * 0.6
    f = float(t.get(chave, 0) or 0)

    def X(x: float, y: float, z: float) -> np.ndarray:
        return PV.mundo((x, y, z), x1, e3, e2, a)
    yc = sc["yw"] if sc["yw"] is not None else sc["cy"]
    fora = sg * e2                                             # para longe da viga (seção legível de frente)
    if chave in ("pv_ini", "pv_fim"):
        x = f if chave == "pv_ini" or f > 0 else L
        txt = _txt(x) + (" (até o fim)" if chave == "pv_fim" and f <= 0 else "")
        return _cota(X(0, 0, 0), X(x, 0, 0), -sg * e2, txt, off + sc["d"] / 2)
    y0, y1 = g["pontas"]
    if chave == "pv_esp":
        return _cota(X(xs[0], y1, z_o), X(xs[1], y1, z_o), e3, _txt(xs[1] - xs[0]), off * 0.5) if len(xs) > 1 \
            else None
    if chave == "pv_proj":
        return _cota(X(xs[0], sc["ymax"], z_o), X(xs[0], y1, z_o), fora, _txt(y1 - sc["ymax"]), off * 0.5)
    if chave == "pv_proj_dentro":
        dentro = [s for s in g["segs"] if s[3] == "dentro"]
        if not dentro:
            return None
        y1d = g["pontas_dentro"][1]
        return _cota(X(xs[0], sc["ymax"], z_i), X(xs[0], y1d, z_i), fora, _txt(y1d - sc["ymax"]), off * 0.5)
    if chave == "pv_folga":
        if f <= 0:
            return None
        z_ext = sc["zmin"] if sg < 0 else sc["zmax"]
        return _cota(X(xs[0], sc["ymax"], z_ext), X(xs[0], sc["ymax"], z_ext + sg * f), e3, _txt(f), off * 0.4)
    if chave == "pv_folga_alma":
        if t.get("pv_modo") != "alma" or sc["yw"] is None or f <= 0:
            return None
        yw = sc["yw"] + sc["tw"] / 2
        return _cota(X(xs[0], yw, z_i), X(xs[0], yw + f, z_i), fora, _txt(f), off * 0.4)
    longs = [(p, q) for p, q, papel, _ in g["segs"] if papel == "longarina"]
    if chave in ("pv_long_y", "pv_long_esp", "pv_long_sobra"):
        if not longs:
            return None
        (p, q) = longs[0]
        if chave == "pv_long_y":
            return _cota(X(xs[0], yc, z_l), X(xs[0], p[1], z_l), fora, _txt(abs(p[1] - yc)), off * 0.5)
        if chave == "pv_long_sobra":
            return _cota(X(xs[-1], p[1], z_l), X(*q), e3 * math.copysign(1.0, p[1] - yc),
                         _txt(q[0] - xs[-1]), off * 0.4)
        mesmo = [s for s in longs[1:] if (s[0][1] - yc) * (p[1] - yc) > 0]
        return _cota(X(xs[0], p[1], z_l), X(xs[0], mesmo[0][0][1], z_l), fora, _txt(abs(mesmo[0][0][1] - p[1])),
                     off * 0.5) if mesmo else None
    if chave == "pv_grampo":
        return _cota(X(xs[0], sc["ymax"], z_o), X(xs[0], sc["ymax"] + f, z_o), fora, _txt(f), off * 0.8) \
            if f > 0 else None
    monts = [(p, q) for p, q, papel, _ in g["segs"] if papel == "montante"]
    if not monts:
        return None
    p, q = monts[0]
    lateral = e3 * math.copysign(1.0, p[1] - yc)               # do lado do montante, para fora da mesa
    if chave == "pv_mont_L":
        return _cota(X(*p), X(*q), lateral, _txt(abs(q[2] - p[2])), off * 0.5)
    if chave == "pv_mont_ext":
        return _cota(X(p[0], p[1], z_o), X(*p), lateral, _txt(abs(p[2] - z_o)), off * 0.5) if abs(p[2] - z_o) > 0.5 \
            else None
    if chave == "pv_mont_y":
        return _cota(X(p[0], yc, p[2]), X(*p), fora, _txt(abs(p[1] - yc)), off * 0.5)
    if chave == "pv_mont_dx":
        return _cota(X(xs[0], p[1], p[2]), X(*p), sg * e2, _txt(p[0] - xs[0]), off * 0.4)
    return None


def cota_campo_pv(ctrl, chave: str, digitado=None) -> dict | None:
    if ctrl.ferr_solda != PV.TIPO or chave not in CHAVES_PV:
        return None
    t = ctrl._feature_previa_pv()
    if t is None:
        return None
    if digitado is not None:
        t[chave] = digitado
    try:
        return cota_pegaviga(chave, t)
    except (ValueError, KeyError, TypeError, ZeroDivisionError, IndexError):
        return None


# ---- andaime em volta de um objeto -----------------------------------------------------------------------------------
CHAVES_ENV = {"env_raio", "env_obj_d", "env_folga", "altura", "env_base", "nivel", "env_prolong", "env_giro"}


def cota_envolve(chave: str, t: dict, linha=None) -> dict | None:
    """Cota da chave do painel "Em volta de um objeto" (nucleo.andaime_envolve.torre: montante 0 na direção e1)."""
    t = {**T3.PADRAO, **AV.PADRAO, **t}
    c, u = AV.eixo_da_feature(t, linha)
    n, R = int(t["montantes"]), AV.raio_da_feature(t)
    alt, passo, ini = float(t["altura"]), float(t["nivel"]), float(t.get("env_base", 0.0) or 0.0)
    giro = float(t.get("env_giro", 45.0))
    e1, e2 = AV.base_plano(u, giro)
    nk = max(1, math.ceil(alt / passo - 1e-9))
    off = 0.12 * max(alt, 2 * R, 500.0)
    pe = c + u * ini

    def V(i: int, k: float) -> np.ndarray:
        g = 2 * math.pi * (i % n) / n
        return c + u * (ini + alt * k / nk) + R * (math.cos(g) * e1 + math.sin(g) * e2)
    meio_face = _u(V(0, 0) + V(1, 0) - 2 * pe)                 # do eixo para o meio da 1ª face (apótema)
    if chave == "env_raio":
        txt = _txt(R) if t.get("env_modo") != "folga" else f"R = {_txt(R)}"
        return _cota(pe, V(0, 0), -u, txt, off * 0.5)
    if chave == "env_obj_d":
        dob = float(t["env_obj_d"])
        m = c + u * (ini + alt / 2)
        return _cota(m - meio_face * dob / 2, m + meio_face * dob / 2, u, f"Ø {_txt(dob)}", off * 0.3) \
            if dob > 0 else None
    if chave == "env_folga":
        dob, D = float(t["env_obj_d"]), float(t.get("diametro", 48.3))
        fr = AV.folga_real(R, dob, n, D, bool(t.get("afastados", True)))
        p = pe + meio_face * dob / 2
        return _cota(p, p + meio_face * fr, -u, _real(fr, float(t["env_folga"])), off * 0.4) if fr > 0.5 else None
    fora = _u(V(0, 0) - pe)
    if chave == "altura":
        return _cota(V(0, 0), V(0, nk), fora, _txt(alt), off)
    if chave == "nivel":
        return _cota(V(0, 0), V(0, 1), fora, _real(alt / nk, passo), off)
    if chave == "env_base":
        return _cota(c, pe, fora, _txt(ini), off * 0.5) if abs(ini) > 0.5 else None
    if chave == "env_prolong":
        p = float(t["env_prolong"])
        a, b = V(0, 0), V(1, 0)
        dd = _u(b - a)
        return _cota(a, a - dd * p, -u, _txt(p), off * 0.4) if p > 0 else None
    if chave == "env_giro":
        from interface.esboco.cotas_mao import _graus
        r0 = AV.base_plano(u, 0.0)[0]
        return {"arco": (pe, r0, e1, 0.6 * R), "texto": _graus(giro), "p1": pe, "p2": pe} if abs(giro) > 0.05 \
            else None
    return None


def cota_campo_env(ctrl, chave: str, digitado=None) -> dict | None:
    if ctrl.ferr_solda != AV.TIPO or chave not in CHAVES_ENV:
        return None
    t = ctrl._valores_envolve()
    if digitado is not None:
        t[chave] = digitado
    ls = {ln["id"]: ln for ln in ctrl.linhas}
    ids = [i for i in ctrl._fs.get("linhas", []) if i in ls]
    try:
        return cota_envolve(chave, t, ls[ids[0]] if ids else None)
    except (ValueError, KeyError, TypeError, ZeroDivisionError, IndexError):
        return None


def registrar_pv(ctrl) -> int:
    return ligar(ctrl, CHAVES_PV, cota_campo_pv)


def registrar_env(ctrl) -> int:
    return ligar(ctrl, CHAVES_ENV, cota_campo_env)
