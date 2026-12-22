"""Cota do campo em foco na Treliça, Torre e Andaime (22/dez: "cliquei no comprimento que é 800, ele mostrar onde
fica esse 800"). Para cada chave do PropertyManager, a geometria da cota (dois pontos 3D, direção do afastamento e
texto) calculada com as mesmas fórmulas do gerador (nucleo.trelica_geo / nucleo.andaime) e os valores atuais do
painel — sem gerar a prévia inteira (rápido enquanto digita). O desenho e o foco ficam em interface.cota_campo.
Contraventamento: cotas_outros.cota_contrav; as demais ferramentas (cotas_mao, cotas_plataforma, cotas_outros) ligam
os campos delas por ligar()."""
from __future__ import annotations

import math

import numpy as np

from nucleo import andaime as A
from nucleo import trelica_geo as TG
from nucleo import trelica3d as T3
from nucleo import trelica_orientar as TO


def _txt(v: float) -> str:
    from nucleo import idioma as I
    from nucleo.cota_geo import texto_valor
    return I.numeros(texto_valor({"tipo": "comprimento", "valor": round(float(v), 1)}))   # 1333,3 e não 1333,333


def _real(real: float, pedido: float) -> str:
    """Valor de verdade (o gerador arredonda o nº de painéis); o pedido entre parênteses quando difere."""
    return _txt(real) if abs(real - pedido) < 0.05 else f"{_txt(real)} ≈ {_txt(pedido)}"


def _u(d) -> np.ndarray:
    d = np.asarray(d, float)
    n = float(np.linalg.norm(d))
    return d / n if n > 1e-9 else np.array([0.0, 0.0, 1.0])


def _cota(p1, p2, direcao, texto: str, off: float) -> dict | None:
    p1, p2 = np.asarray(p1, float), np.asarray(p2, float)
    if float(np.linalg.norm(p2 - p1)) < 1e-6:
        return None
    return {"p1": p1, "p2": p2, "dir": _u(direcao), "off": float(off), "texto": texto}


# ---- treliça ---------------------------------------------------------------------------------------------------------
def geo_trelica(a, b, t: dict) -> dict:
    """Seção do início/fim da treliça na linha a→b como em nucleo.trelica_geo.trelica_linha."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = max(1, int(t.get("tubos", 3) or 3))
    b0, h0 = float(t["b0"]), float(t["h0"])
    b1, h1 = float(t.get("b1") or 0) or b0, float(t.get("h1") or 0) or h0
    e1, e2, e3 = TG.base_local(b - a)
    up = e3
    a0, bf = a + e1 * float(t.get("recuo0", 0) or 0), b - e1 * float(t.get("recuo1", 0) or 0)
    ref, rot = str(t.get("ref_h", "centro")), float(t.get("rot", 0) or 0)
    s0, s1 = TG.sobe_ref(n, b0, h0, rot, ref), TG.sobe_ref(n, b1, h1, rot, ref)
    r = math.radians(rot)
    e2, e3 = math.cos(r) * e2 + math.sin(r) * e3, -math.sin(r) * e2 + math.cos(r) * e3
    L = max(float((bf - a0) @ e1), 1.0)
    m = max(1, round(L / max(float(t["painel"]), 1e-6)))
    c0 = [a0 + y * e2 + z * e3 + s0 * up for y, z in TG.secao(n, b0, h0)]
    c1 = [bf + y * e2 + z * e3 + s1 * up for y, z in TG.secao(n, b1, h1)]
    return dict(a=a, b=b, a0=a0, bf=bf, e1=e1, e2=e2, e3=e3, n=n, m=m, L=L, c0=c0, c1=c1, b0=b0, h0=h0, b1=b1,
                h1=h1, up=up, s0=s0, s1=s1)


def _altura(g, fim: bool, off: float) -> dict:
    o = g["bf"] if fim else g["a0"]
    b, h = (g["b1"], g["h1"]) if fim else (g["b0"], g["h0"])
    zs = [z for _, z in TG.secao(g["n"], b, h)]
    ys = [y for y, _ in TG.secao(g["n"], b, h)]
    base = o + min(ys) * g["e2"] + min(zs) * g["e3"] + (g["s1"] if fim else g["s0"]) * g["up"]
    return _cota(base, base + g["e3"] * h, -g["e2"], f"h = {_txt(h)}", off)


def _largura(g, fim: bool, off: float) -> dict | None:
    if g["n"] < 3:
        return None
    o = g["bf"] if fim else g["a0"]
    b, h = (g["b1"], g["h1"]) if fim else (g["b0"], g["h0"])
    z = min(z for _, z in TG.secao(g["n"], b, h))
    return _cota(o - b / 2 * g["e2"] + z * g["e3"], o + b / 2 * g["e2"] + z * g["e3"], -g["e3"],
                 f"b = {_txt(b)}", off)


def _fora(g, k: int) -> np.ndarray:
    """Do eixo da treliça para o banzo k (perpendicular à linha)."""
    d = g["c0"][k] - g["a0"]
    d = d - float(d @ g["e1"]) * g["e1"]
    return _u(d) if float(np.linalg.norm(d)) > 1e-6 else -g["e3"]


def cota_trelica(chave: str, v: dict, a, b, segs=None) -> dict | None:
    """Cota da chave com os valores v (PropertyManager da Treliça) na linha a→b; segs: prévia (excentricidades)."""
    t = {**T3.PADRAO, **v}
    g = geo_trelica(a, b, t)
    off = 0.35 * max(g["h0"], g["b0"], 200.0)
    c0, c1, m = g["c0"][0], g["c1"][0], g["m"]
    if chave == "painel":
        return _cota(c0, c0 + (c1 - c0) / m, _fora(g, 0), _real(g["L"] / m, float(t["painel"])), off)
    if chave == "planta_n":
        k = min(m, max(1, int(t.get("planta_n", 1) or 1)))
        return _cota(c0, c0 + (c1 - c0) * k / m, _fora(g, 0), f"{k} × {_txt(g['L'] / m)}", off)
    if chave in ("h0", "h1"):
        return _altura(g, chave == "h1", off)
    if chave in ("b0", "b1"):
        return _largura(g, chave == "b1", off)
    if chave == "recuo0":
        return _cota(g["a"], g["a0"], -g["e3"], _txt(float(t.get("recuo0", 0) or 0)), off)
    if chave == "recuo1":
        return _cota(g["bf"], g["b"], -g["e3"], _txt(float(t.get("recuo1", 0) or 0)), off)
    if chave.startswith("e_") and chave[2:] in TO.PAPEIS:
        return _excentricidade(g, chave[2:], float(t.get(chave, 0) or 0), segs, off)
    return None


def _excentricidade(g, papel: str, e: float, segs, off: float) -> dict | None:
    """Do eixo do 1º tubo do papel (prévia sem excentricidade) para fora da face, e mm."""
    if abs(e) < 1e-6:
        return None
    s = next((s for s in segs or [] if s[2] == papel), None)
    if s is None:
        return None
    M = (np.asarray(s[0], float) + np.asarray(s[1], float)) / 2
    d = M - g["a0"]
    d = d - float(d @ g["e1"]) * g["e1"]
    rad = _u(d) if float(np.linalg.norm(d)) > 1e-6 else g["e3"]
    return _cota(M, M + rad * e, g["e1"], f"e = {_txt(e)}", off * 0.6)


# ---- torre e andaime -------------------------------------------------------------------------------------------------
def _normal(c) -> np.ndarray:
    return A._normal(np.asarray(c, float))


def _fora_canto(c) -> np.ndarray:
    c = np.asarray(c, float)
    n = _normal(c)
    d = c[0] - c.mean(axis=0)
    return _u(d - float(d @ n) * n)


def cota_torre(chave: str, v: dict, cantos) -> dict | None:
    t = {**T3.PADRAO, **v}
    c = np.asarray(cantos, float)
    n = _normal(c) * (-1 if t.get("inverter") else 1)
    alt = float(t["altura"])
    m = max(1, round(alt / max(float(t["painel"]), 1e-6)))
    off = 0.15 * max(alt, 500.0)
    fora = _fora_canto(c)
    if chave == "altura":
        return _cota(c[0], c[0] + n * alt, fora, _txt(alt), off)
    if chave == "painel":
        return _cota(c[0], c[0] + n * alt / m, fora, _real(alt / m, float(t["painel"])), off)
    if chave == "planta_n":
        k = min(m, max(1, int(t.get("planta_n", 1) or 1)))
        return _cota(c[0], c[0] + n * alt * k / m, fora, f"{k} × {_txt(alt / m)}", off)
    return None


def cota_andaime(chave: str, v: dict, cantos) -> dict | None:
    t = {**T3.PADRAO, **T3.PADRAO_ANDAIME, **v}
    if t.get("forma", "grade") != "grade":
        return None
    c = np.asarray(cantos, float)
    if len(c) != 4:
        return None
    O, U, V = c[0], c[1] - c[0], c[3] - c[0]
    if np.linalg.norm(V) > np.linalg.norm(U):
        U, V = V, U
    n = _normal(c)
    alt, niv = float(t["altura"]), float(t["nivel"])
    nk = max(1, math.ceil(alt / max(niv, 1e-6) - 1e-9))
    off = 0.12 * max(alt, float(np.linalg.norm(U)), 500.0)
    fora = _fora_canto(c)
    if chave == "altura":
        return _cota(O, O + n * alt, fora, _txt(alt), off)
    if chave == "nivel":
        return _cota(O, O + n * alt / nk, fora, _real(alt / nk, niv), off)
    if chave == "mont_topo":
        return _cota(O + n * alt, O + n * (alt + float(t.get("mont_topo", 0) or 0)), fora,
                     _txt(float(t.get("mont_topo", 0) or 0)), off)
    if chave in ("vao_c", "vaos_c", "vao_l", "vaos_l"):
        lado, s = (U, "c") if chave.endswith("c") else (V, "l")
        L = float(np.linalg.norm(lado))
        try:
            xs = A.posicoes(L, t.get(f"modo_{s}", "iguais"), float(t[f"vao_{s}"]), t.get(f"vaos_{s}", ""))
        except (ValueError, ZeroDivisionError):
            return None
        if len(xs) < 2:
            return None
        d = _u(lado)
        return _cota(O + d * xs[0], O + d * xs[1], -_u(V if s == "c" else U), _txt(xs[1] - xs[0]), off)
    if chave == "ponta":
        p = float(t.get("ponta", 0) or 0)
        k = 0 if t.get("base", True) else 1
        base = O + n * alt * k / nk
        return _cota(base - _u(U) * p, base, -_u(V), _txt(p), off * 0.5)
    return None


# ---- ligação com o PropertyManager -----------------------------------------------------------------------------------
CHAVES = {"trelica": {"painel", "planta_n", "h0", "h1", "b0", "b1", "recuo0", "recuo1",
                      *(f"e_{p}" for p in TO.PAPEIS)},
          "torre": {"altura", "painel", "planta_n"},
          "andaime": {"altura", "nivel", "mont_topo", "vao_c", "vaos_c", "vao_l", "vaos_l", "ponta"},
          "contrav": {"painel"}}


def _cantos(ls: list, ids: list):
    por_id = {ln["id"]: k for k, ln in enumerate(ls)}
    ks = [por_id[i] for i in ids if i in por_id]
    if not ks:
        return None
    try:
        return TG.contorno_fechado(ls, ks[0]) if len(ks) == 1 else TG.retangulo_de_linhas([ls[k] for k in ks])
    except ValueError:
        return None


def cota_do_campo(ctrl, chave: str, digitado=None) -> dict | None:
    """Cota do campo `chave` do PropertyManager aberto (ControleEsboco); digitado = valor ainda não confirmado."""
    modo, fs = ctrl.ferr_solda, getattr(ctrl, "_fs", None) or {}
    ids = fs.get("linhas") or []
    if chave not in CHAVES.get(modo, ()) or not ids:
        return None
    v = ctrl._valores()
    if digitado is not None:
        v[chave] = digitado
    ls = ctrl.linhas
    try:
        if modo == "contrav":
            from interface.esboco.cotas_outros import cota_contrav
            return cota_contrav(v, ls, ids)
        if modo == "trelica":
            ln = next((ln for ln in ls if ln["id"] == ids[0]), None)
            if ln is None:
                return None
            segs = ctrl.segmentos_previa() if chave.startswith("e_") else None
            return cota_trelica(chave, v, ln["a"], ln["b"], segs)
        cantos = _cantos(ls, ids)
        if cantos is None:
            return None
        return (cota_torre if modo == "torre" else cota_andaime)(chave, v, cantos)
    except (ValueError, KeyError, TypeError, ZeroDivisionError):
        return None


def ligar(ctrl, chaves, cota) -> int:
    """Liga a cota nos campos `chaves` do PropertyManager aberto; cota(ctrl, chave, digitado) → dict | None (as
    outras ferramentas: cotas_mao, cotas_plataforma, cotas_outros). Devolve quantos ligou."""
    from interface import cota_campo as CC
    n = 0
    for chave, w in ctrl.pfs.campos.items():
        if chave in chaves:
            CC.registrar(w, lambda dig=None, k=chave: cota(ctrl, k, dig), lambda: getattr(ctrl.j, "vista", None))
            n += 1
    return n


def registrar(ctrl) -> int:
    """Liga a cota em cada campo geométrico do PropertyManager da ferramenta aberta. Devolve quantos ligou."""
    return ligar(ctrl, CHAVES.get(ctrl.ferr_solda, ()), cota_do_campo)
