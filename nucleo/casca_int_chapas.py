"""Casca-6 (29/dez): no INTELIGENTE automático, as barras SOB uma chapa viram casca no trecho coberto por ela.

Antes (casca-5) a viga sob a chapa ficava barra e a chapa ficava "como em barras" (presa ao eixo da viga, que gira
como seção rígida — a torção da barra prende a borda da chapa; e os trechos de casca nas pontas, com o empenamento
impedido, encurtavam o vão de torção): a chapa de 8 mm sobre duas W200 fletia −1,108 mm contra −1,668 mm do SAP2000
(Cascas −1,640). Com a viga em casca debaixo da chapa, a chapa encosta na mesa de verdade (casca_chapas.ligar: a
fileira de contato da mesa, flexão local da mesa e distorção da alma) e o resultado é o do modelo Cascas.

Barra "sob a chapa": paralela ao plano da chapa, com as duas pontas a menos de (altura da seção + espessura da chapa
+ tolerância) do plano, e o trecho dela cuja projeção cai dentro do contorno da chapa (amostrado ao longo da barra).
Só chapas que viram casca (membrana/placa/casca; carga/diafragma quando "CascaChapasCarga" = converter)."""
from __future__ import annotations

import numpy as np

from . import areas as AR
from . import casca_config as CC

AMOSTRAS = 64


def _tipos(m) -> tuple:
    from .casca_chapas import CONVERTE, carga_converte
    return AR.COM_RIGIDEZ + (CONVERTE if carga_converte(m) else ())


def _plano(P: np.ndarray):
    """(origem, normal unitária, base u, v) do polígono (Newell)."""
    o = P.mean(axis=0)
    n = np.zeros(3)
    for a, b in zip(P, np.roll(P, -1, axis=0)):
        n += np.cross(a - o, b - o)
    if np.linalg.norm(n) < 1e-9:
        return None
    n /= np.linalg.norm(n)
    u = P[1] - P[0] if np.linalg.norm(P[1] - P[0]) > 1e-9 else np.cross(n, [1.0, 0, 0])
    u = u - (u @ n) * n
    u /= np.linalg.norm(u)
    return o, n, u, np.cross(n, u)


def chapas(m) -> list:
    """[(nome da chapa, origem, normal, u, v, anel 2D, furos 2D, espessura)] das chapas que viram casca."""
    defs = {c["nome"]: c for c in (getattr(m, "esboco", None) or {}).get("chapas", [])}
    tipos, out = _tipos(m), []
    for a in m.areas.values():
        nome = a.get("chapa")
        if not nome or (m.secoes_area.get(a.get("secao")) or {}).get("tipo") not in tipos:
            continue
        P = np.array([m.juntas[j] for j in a["nos"] if j in m.juntas], float)
        pl = _plano(P) if len(P) >= 3 else None
        if pl is None:
            continue
        o, n, u, v = pl
        sa = m.secoes_area.get(a.get("secao")) or {}
        t = float((defs.get(nome) or {}).get("espessura") or 0) or float(sa.get("espessura") or 0)
        d2 = (lambda Q: np.c_[(Q - o) @ u, (Q - o) @ v])
        furos = [d2(np.asarray(f, float)) for f in a.get("furos") or []]
        out.append((nome, o, n, u, v, d2(P), furos, t))
    return out


def trechos_chapas(m) -> tuple[dict, list]:
    """({barra: [(de, até) mm]}, porquê) — os trechos das barras sob as chapas que viram casca."""
    from .casca_chapas import _dentro
    cs = chapas(m)
    if not cs:
        return {}, []
    tol = CC.tolerancia(m)
    out: dict = {}
    por: dict = {}
    for f, b in m.barras.items():
        xi, xj = (np.asarray(m.juntas[b[k]], float) for k in ("i", "j"))
        L = float(np.linalg.norm(xj - xi))
        if L <= 1e-6:
            continue
        e = (xj - xi) / L
        h = float((m.secoes.get(b.get("secao")) or {}).get("t3") or 0.0)
        s = np.linspace(0.0, L, AMOSTRAS + 1)
        X = xi + np.outer(s, e)
        for nome, o, n, u, v, anel, furos, t in cs:
            if abs(e @ n) > 1e-3 or np.abs((np.array([xi, xj]) - o) @ n).max() > h + t + tol:
                continue
            ok = _dentro(np.c_[(X - o) @ u, (X - o) @ v], anel, furos, tol)
            if not ok.any():
                continue
            tr = _corridas(s, ok)
            if tr:
                out.setdefault(f, []).extend(tr)
                por.setdefault(nome, set()).add(f)
    porque = [f"chapa {nome}: {len(fs)} barra(s) sob ela em casca" for nome, fs in sorted(por.items())]
    return out, porque


def _corridas(s: np.ndarray, ok: np.ndarray) -> list:
    """Trechos contínuos [s0, s1] onde ok (amostras dentro); meia amostra além de cada ponta dentro da chapa."""
    out, k, n = [], 0, len(s)
    ds = float(s[1] - s[0]) if n > 1 else 0.0
    while k < n:
        if not ok[k]:
            k += 1
            continue
        k0 = k
        while k + 1 < n and ok[k + 1]:
            k += 1
        a = 0.0 if k0 == 0 else float(s[k0]) - ds / 2
        b = float(s[-1]) if k == n - 1 else float(s[k]) + ds / 2
        if b - a > 1e-6:
            out.append((a, b))
        k += 1
    return out
