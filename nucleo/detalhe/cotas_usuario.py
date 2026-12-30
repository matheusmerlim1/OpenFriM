"""Cotas colocadas pelo usuário (a "Cota inteligente" do SOLIDWORKS), presas aos NÓS do modelo — medem a distância
real do modelo e se atualizam quando ele muda (nó que sumiu: a cota some junto).

Registro (estado "cotas_usuario"): {"id", "vista", "tipo", "nos", "modo", "lado", "texto", "prefixo", "tol",
"sufixo", "serie"}
    tipo  "lin"  — distância entre 2 nós: modo "h" (horizontal da vista), "v" (vertical) ou "a" (alinhada; na
                   isométrica, a distância 3D verdadeira); com "serie" = "cadeia" (entre nós sucessivos) ou "base"
                   (todos a partir do 1º — cota de linha de base), nos = 3 ou mais
          "ang"  — ângulo entre 2 barras: nos = [vértice, ponta 1, ponta 2] (no plano da vista; isométrica: 3D)
          "el"   — elevação do nó (EL +3000), como as automáticas
    lado  afastamento (mm de papel) da linha de cota em relação aos nós (ângulo: raio do arco)
    texto texto escrito no lugar da medida ("" = a medida); prefixo/sufixo/tol em volta (ex.: "2x ", " ±2")"""
from __future__ import annotations

import math

import numpy as np

from nucleo.detalhe import cotas as C, projecao as P

TIPOS = ("lin", "ang", "el")
MODOS = ("h", "v", "a")
FINA, H_COTA, SETA = 0.13, 2.5, 2.5
PASSO = 8.0                   # mm entre as cotas de linha de base


def modo_pela_posicao(p, q, s) -> str:
    """Como o SOLIDWORKS escolhe pela posição do cursor s: acima/abaixo do vão em x → horizontal; ao lado do vão em
    y → vertical; senão alinhada."""
    dentro_x = min(p[0], q[0]) <= s[0] <= max(p[0], q[0])
    dentro_y = min(p[1], q[1]) <= s[1] <= max(p[1], q[1])
    if dentro_x and not dentro_y:
        return "h"
    if dentro_y and not dentro_x:
        return "v"
    return "a"


def direcao(modo: str, p, q) -> np.ndarray:
    if modo == "h":
        return np.array([1.0, 0.0])
    if modo == "v":
        return np.array([0.0, 1.0])
    d = np.asarray(q, float) - np.asarray(p, float)
    n = float(np.hypot(*d))
    return d / n if n > 1e-9 else np.array([1.0, 0.0])


def lado_pela_posicao(modo: str, p, q, s) -> float:
    d = direcao(modo, p, q)
    n = np.array([-d[1], d[0]])
    meio = (np.asarray(p, float) + np.asarray(q, float)) / 2
    return float((np.asarray(s, float) - meio) @ n)


def _num(v: float) -> str:
    return f"{abs(v):.0f}"


def _texto(r: dict, medida: str) -> str:
    t = str(r.get("texto") or "").strip() or medida
    tol = str(r.get("tol") or "").strip()
    return f"{r.get('prefixo') or ''}{t}{(' ' + tol) if tol else ''}{r.get('sufixo') or ''}"


def _pares(r: dict, nos: list) -> list[tuple]:
    if len(nos) < 2:
        return []
    if r.get("serie") == "base":
        return [(nos[0], b, k) for k, b in enumerate(nos[1:])]
    return [(a, b, 0) for a, b in zip(nos[:-1], nos[1:])]


def renderizar(m, v, r: dict) -> list[dict]:
    """Cotas desenháveis de um registro numa vista (folha.Vista): pontos no papel relativos ao centro da vista."""
    nos = [n for n in r.get("nos") or [] if n in m.juntas]
    if len(nos) != len(r.get("nos") or []) or not nos:
        return []
    X = {n: np.asarray(m.juntas[n], float) for n in nos}
    from nucleo.detalhe import quebra as Q
    qs = getattr(v.geo, "quebras", None) or []                     # vista interrompida: nós deslocados
    loc = {n: v.local(*P.ponto_vista(v.nome, Q.mapear(qs, X[n]) if qs else X[n])) for n in nos}
    base = {"usuario": True, "rid": r.get("id"), "lado": float(r.get("lado", 10.0)), "oculta": False}
    tp = r.get("tipo")
    if tp == "el":
        z = float(X[nos[0]][2])
        return [dict(base, id=f"u:{r.get('id')}", tipo="uel", pts=[loc[nos[0]]], auto=C.texto_el(z),
                     texto=_texto(r, C.texto_el(z)))]
    if tp == "ang" and len(nos) == 3:
        o, a, b = (X[n] for n in nos)
        if v.nome == "iso":
            u1, u2 = a - o, b - o
        else:
            u1 = np.subtract(P.ponto_vista(v.nome, a), P.ponto_vista(v.nome, o))
            u2 = np.subtract(P.ponto_vista(v.nome, b), P.ponto_vista(v.nome, o))
        c = float(u1 @ u2) / max(float(np.linalg.norm(u1) * np.linalg.norm(u2)), 1e-12)
        ang = math.degrees(math.acos(max(-1.0, min(1.0, c))))
        med = f"{ang:.1f}°".replace(".0°", "°")
        return [dict(base, id=f"u:{r.get('id')}", tipo="uang", pts=[loc[n] for n in nos], auto=med,
                     texto=_texto(r, med))]
    modo = r.get("modo") if r.get("modo") in MODOS else "a"
    out = []
    for k, (a, b, i) in enumerate(_pares(r, nos)):
        if modo == "a":
            d = (X[b] - X[a]) if v.nome == "iso" else np.subtract(P.ponto_vista(v.nome, X[b]),
                                                                  P.ponto_vista(v.nome, X[a]))
            val = float(np.linalg.norm(d))
        else:
            pa, pb = P.ponto_vista(v.nome, X[a]), P.ponto_vista(v.nome, X[b])
            val = pb[0] - pa[0] if modo == "h" else pb[1] - pa[1]
        med = _num(val)
        out.append(dict(base, id=f"u:{r.get('id')}:{k}", tipo="ulin", modo=modo, pts=[loc[a], loc[b]],
                        lado=base["lado"] + i * PASSO * (1 if base["lado"] >= 0 else -1), auto=med,
                        texto=_texto(r, med), ordem=k))
    return out


def aplicar(m, folhas: list, est: dict) -> None:
    """Põe as cotas do usuário nas vistas (folha.Vista.cotas) de todas as folhas."""
    por_id = {v.id: v for fo in folhas for v in fo.vistas}
    for r in est.get("cotas_usuario") or []:
        v = por_id.get(str(r.get("vista")))
        if v is not None and r.get("tipo") in TIPOS:
            v.cotas += renderizar(m, v, r)


# ---- desenho ---------------------------------------------------------------------------------------------------
def _seta(x, y, dx, dy) -> tuple:
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    bx, by = x - ux * SETA, y - uy * SETA
    return ("p", [(x, y), (bx - uy * 0.45, by + ux * 0.45), (bx + uy * 0.45, by - ux * 0.45)], True)


def normal(c: dict) -> tuple[float, float]:
    """Direção (no papel) em que arrastar a cota muda o "lado"."""
    if c["tipo"] == "uel":
        return 1.0, 0.0
    if c["tipo"] == "uang":
        o, a, b = (np.asarray(p, float) for p in c["pts"])
        m = _unit(a - o) + _unit(b - o)
        m = _unit(m) if np.hypot(*m) > 1e-9 else np.array([0.0, 1.0])
        return float(m[0]), float(m[1])
    d = direcao(c["modo"], *c["pts"])
    return float(-d[1]), float(d[0])


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    n = float(np.hypot(*v))
    return v / n if n > 1e-12 else v


def prims(c: dict) -> list:
    t, lado = c["texto"], float(c["lado"])
    if c["tipo"] == "uel":
        x, y = c["pts"][0]
        x1 = x + max(lado, 2.0)
        return [("l", x + 1.0, y, x1 + 18.0, y, FINA), ("p", [(x1 + 1.5, y + 2.6), (x1 + 4.5, y + 2.6), (x1 + 3.0, y)],
                                                         False), ("t", x1 + 6.0, y + 0.8, H_COTA, t, "eb", 0.0)]
    if c["tipo"] == "uang":
        o, a, b = (np.asarray(p, float) for p in c["pts"])
        R = max(abs(lado), 4.0)
        t1, t2 = math.atan2(*(a - o)[::-1]), math.atan2(*(b - o)[::-1])
        dt = (t2 - t1 + math.pi) % (2 * math.pi) - math.pi
        k = max(6, int(abs(dt) * 12))
        arc = [(o[0] + R * math.cos(t1 + dt * i / k), o[1] + R * math.sin(t1 + dt * i / k)) for i in range(k + 1)]
        out = [("l", *arc[i], *arc[i + 1], FINA) for i in range(k)]
        s = 1.0 if dt >= 0 else -1.0
        out += [_seta(*arc[0], s * math.sin(t1), -s * math.cos(t1)),
                _seta(*arc[-1], -s * math.sin(t2), s * math.cos(t2))]
        ate = c.get("eixo_ate") or (0.0, 0.0)          # a linha de centro da peça já é a perna (traço-ponto)
        for tt, p, e in ((t1, a, ate[0]), (t2, b, ate[1])):
            if np.hypot(*(p - o)) < R and e < R + 1.45:
                out.append(("l", o[0], o[1], o[0] + (R + 1.5) * math.cos(tt), o[1] + (R + 1.5) * math.sin(tt), FINA))
        from nucleo.detalhe.angulo_lugar import R_TXT, angulo_texto
        tm = angulo_texto(t1, dt, R, c.get("txt_fora"))
        if c.get("txt_fora"):                           # texto fora do setor: o arco se estende até ele
            te = t1 + dt if c["txt_fora"][0] > 0 else t1
            ext = [(o[0] + R * math.cos(te + (tm - te) * i / 6), o[1] + R * math.sin(te + (tm - te) * i / 6))
                   for i in range(7)]
            out += [("l", *ext[i], *ext[i + 1], FINA) for i in range(6)]
        out.append(("t", o[0] + (R + R_TXT) * math.cos(tm), o[1] + (R + R_TXT) * math.sin(tm) - 1.2, H_COTA, t, "cb",
                    0.0))
        return out
    p, q = (np.asarray(x, float) for x in c["pts"])
    d = direcao(c["modo"], p, q)
    n = np.array([-d[1], d[0]])
    s = float(((p + q) / 2) @ n) + lado
    P1, Q1 = p + n * (s - p @ n), q + n * (s - q @ n)
    sg = 1.0 if lado >= 0 else -1.0
    out = []
    for x, X in ((p, P1), (q, Q1)):
        if np.hypot(*(X - x)) > 1.0:
            a0, a1 = x + n * sg * 1.0, X + n * sg * 1.5
            out.append(("l", float(a0[0]), float(a0[1]), float(a1[0]), float(a1[1]), FINA))
    L = float((Q1 - P1) @ d)
    u = d if L >= 0 else -d
    fora = abs(L) < 2.4 * SETA
    sd = -1.0 if fora else 1.0
    out += [("l", float(P1[0]), float(P1[1]), float(Q1[0]), float(Q1[1]), FINA),
            _seta(float(P1[0]), float(P1[1]), *(-u * sd)), _seta(float(Q1[0]), float(Q1[1]), *(u * sd))]
    ang = math.degrees(math.atan2(u[1], u[0]))
    if ang > 90.01 or ang < -89.99:
        ang -= 180 * (1 if ang > 0 else -1)
    nn = np.array([-math.sin(math.radians(ang)), math.cos(math.radians(ang))])
    m = (P1 + Q1) / 2 + nn * 0.7
    out.append(("t", float(m[0]), float(m[1]), H_COTA, t, "cb", float(ang)))
    return out
