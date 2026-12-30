"""Geometria REAL das ligações em casca (casca-5, 29/dez — pórtico em U: no canto a viga e o pilar chegavam os dois ao
eixo do nó, presos por corpo rígido, e as cascas se sobrepunham; σ de 57–78 MPa só de membrana no canto, artefato).

Em cada junta com 2+ barras convertidas (casca_conversao.converter), como o aparar/estender do SOLIDWORKS:
- PRINCIPAL = a barra que passa pela junta (junta no meio do vão, ou duas barras alinhadas que se encontram nela);
  sem nenhuma, a regra "CascaRegraLigacao": "pilar" (padrão — o pilar passa: a mais vertical) ou "viga" (a mais
  horizontal). A principal que termina na junta é ESTENDIDA até cobrir as outras (pilar até o topo da viga);
- as outras (SECUNDÁRIAS) param na parede da principal que o eixo delas encontra (face da mesa/alma, plano médio):
  cada ponto da seção da ponta vai, ao longo do eixo da barra, até o plano dessa parede (recorte / "coping": o tubo
  da mão-francesa termina na mesa com a boca inclinada) e fica SOLDADO nela — as translações do ponto iguais às da
  casca da principal naquele lugar (interpolação nos 4 nós do elemento: a ligação colada de malhas diferentes do
  SOLIDWORKS). Sem corpo rígido dentro da ligação; ele fica só nas pontas que continuam presas à junta (principal,
  base, transição barra → casca do modo inteligente).
Ponta com rótula/liberação ou sem parede encontrada: como antes (corpo rígido na junta).
Ativo no modo Inteligente (padrão) e no Cascas quando "CascaLigacaoReal" = 1 (o Cascas de antes fica igual)."""
from __future__ import annotations

import numpy as np

from . import casca_config as CC

K_REAL, K_REGRA = "CascaLigacaoReal", "CascaRegraLigacao"
REGRAS = {"pilar": "O pilar passa (a viga para na face do pilar)", "viga": "A viga passa (o pilar para na viga)"}
ALINHADAS = 0.996                                   # cos ≈ 5°: duas barras alinhadas = a mesma passando


def ativo(m) -> bool:
    v = CC._v(m).get(K_REAL)
    if v not in (None, ""):
        try:
            return float(v) != 0                      # lido do .$2k vem 1.0 / 0.0
        except (TypeError, ValueError):
            return str(v).lower() in ("true", "sim", "real")
    return CC.modelo(m) == "inteligente"


def definir(m, real=None, regra=None) -> None:
    if regra is not None:
        if regra not in REGRAS:
            raise ValueError(f"regra {regra!r}: use {', '.join(REGRAS)}")
        CC._v(m).pop(K_REGRA, None) if regra == "pilar" else CC._v(m).__setitem__(K_REGRA, regra)
    if real is not None:                               # o padrão do modelo de análise não fica gravado
        CC._v(m).pop(K_REAL, None)
        if bool(real) != ativo(m):
            CC._v(m)[K_REAL] = 1 if real else 0


def _regra(m) -> str:
    r = str(CC._v(m).get(K_REGRA, "pilar") or "pilar")
    return r if r in REGRAS else "pilar"


def _convertidas(m, ajuste, so) -> dict:
    """{barra: (A, B, E, P3, linhas)} das barras que viram casca (as mesmas contas de casca_conversao.converter)."""
    from .casca_conversao import _eixo, ajustes, tamanho
    from .casca_perfil import secao
    aj, out = ajustes(m), {}
    for f, b in m.barras.items():
        if (aj.get(str(f)) or {}).get("barra") or (so is not None and f not in so):
            continue
        s = m.secoes.get(b.get("secao")) or {}
        Lj = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
        g = secao(s, tamanho(m, f, ajuste, Lj)) if Lj > 1e-6 else None
        if g is None:
            continue
        A, B, e1, e2, e3 = _eixo(m, f, s)
        if np.linalg.norm(B - A) > 1e-6:
            out[f] = (A, B, np.array([e1, e2, e3]), np.outer(g["pts"][:, 0], e2) + np.outer(g["pts"][:, 1], e3),
                      g["linhas"])
    return out


def planejar(m, ajuste=None, so=None) -> dict:
    """{(barra, "I"|"J"): {"t": recuo ao longo do eixo (negativo = estende), "q", "n" (plano da parede) ou None,
    "u": direção da barra saindo da junta, "P": [barras principais]}} das juntas com 2+ barras convertidas."""
    if not ativo(m):
        return {}
    conv = _convertidas(m, ajuste, so)
    if not conv:
        return {}
    from .sap.geometria import nos_no_meio
    meio = nos_no_meio(m)
    por: dict = {}
    for f in conv:
        b = m.barras[f]
        for lado in ("I", "J"):
            if not b.get("rel_" + lado.lower()):
                por.setdefault(b[lado.lower()], []).append((f, lado))
    passa = {j: f for f, v in meio.items() if f in conv for _, j in v}
    out = {}
    for j, pontas in por.items():
        if len(pontas) + (j in passa) < 2:
            continue
        u = {p: _u(conv, *p) for p in pontas}
        if j in passa:
            princ, fim = [passa[j]], []
        else:
            par = next(((a, b) for a in pontas for b in pontas if a < b and u[a] @ u[b] < -ALINHADAS), None)
            if par:
                princ, fim = [par[0][0], par[1][0]], []
            else:
                z = {p: abs(u[p][2]) for p in pontas}
                p0 = max(pontas, key=lambda p: z[p] if _regra(m) == "pilar" else -z[p])
                princ, fim = [p0[0]], [p0]
        sec = [p for p in pontas if p[0] not in princ]
        if not sec:
            continue
        for p in sec:
            hit = _parede(conv, princ, p, u[p])
            if hit is not None:
                out[p] = {**hit, "u": u[p], "P": princ}
        for p in fim:                                  # a principal que termina na junta vai até cobrir as outras
            ext = max((float(np.max(-(conv[s[0]][3] @ u[p]))) for s in sec if s in out), default=0.0)
            if ext > 1e-6:
                out[p] = {"t": -ext, "q": None, "n": None, "u": u[p], "P": []}
    return out


def _u(conv, f, lado):
    A, B, E = conv[f][:3]
    return E[0] if lado == "I" else -E[0]


def _parede(conv, princ, p, u):
    """Plano médio da parede da principal que o eixo da secundária encontra primeiro (t ≥ 0) e o recuo da ponta."""
    f, lado = p
    A, B, E, P3, _ = conv[f]
    X0 = A if lado == "I" else B
    melhor = None
    for fp in princ:
        Ap, Bp, Ep, P3p, linhas = conv[fp]
        for _, ids, _t in linhas:
            for a, b in zip(ids, ids[1:]):
                w = P3p[b] - P3p[a]
                lw = float(np.linalg.norm(w))
                n = np.cross(Ep[0], w)
                if lw < 1e-9 or np.linalg.norm(n) < 1e-9:
                    continue
                n /= np.linalg.norm(n)
                q = Ap + P3p[a]
                den = float(u @ n)
                if abs(den) < 1e-6:
                    continue
                t = float((q - X0) @ n) / den
                h = X0 + t * u - q
                s = float(h @ w) / lw
                if t >= -1e-6 and -1.0 <= s <= lw + 1.0 and (melhor is None or t < melhor[0]):
                    melhor = (t, q, n)
    if melhor is None:
        return None
    t, q, n = melhor
    tau = -(P3 @ n) / float(u @ n)                     # cada ponto da seção até o plano: t + τ_i
    return {"t": t + float(tau.max()), "q": q, "n": n}


def estacoes(lig: dict, f: int, x: np.ndarray, L: float, h: float) -> np.ndarray:
    """Estações com as pontas recuadas (secundária) ou estendidas (principal); tira as que ficariam a menos de 0,3·h
    da ponta nova (a estação da junta fica na principal estendida). Trecho curto demais para o recuo (menos de 2
    elementos): a ponta fica como antes (corpo rígido na junta) — a entrada sai de lig."""
    x0 = x = np.asarray(x, float)
    for lado in ("I", "J"):
        d = lig.get((f, lado))
        if d is None:
            continue
        t = d["t"]
        if lado == "I":
            y = np.r_[t, x] if t < -0.3 * h else np.r_[t, x[1:][x[1:] > t + 0.3 * h]]
        else:
            fim = L - t
            y = np.r_[x, fim] if t < -0.3 * h else np.r_[x[:-1][x[:-1] < fim - 0.3 * h], fim]
        if len(y) < 3 or np.any(np.diff(y) <= 0):
            lig.pop((f, lado))
            return estacoes(lig, f, x0, L, h)
        x = y
    return x


def mover(lig: dict, f: int, mc, J: np.ndarray) -> None:
    """Pontos da seção da ponta recuada → no plano da parede da principal (ao longo do eixo da barra)."""
    for lado, k in (("I", 0), ("J", len(J) - 1)):
        d = lig.get((f, lado))
        if d is None or d["n"] is None:
            continue
        for j in J[k]:
            p = np.asarray(mc.juntas[int(j)], float)
            tau = float((d["q"] - p) @ d["n"]) / float(d["u"] @ d["n"])
            mc.juntas[int(j)] = p + tau * d["u"]


def pontas_presas(lig: dict, f: int, pontas: list, n: int) -> list:
    """As pontas que continuam presas à junta por corpo rígido (a secundária aparada não)."""
    fora = {0 if lado == "I" else n for (g, lado), d in lig.items() if g == f and d["n"] is not None}
    return [(k, jt) for k, jt in pontas if k not in fora]


def amarrar(mc, lig: dict) -> None:
    """mc.casca_amarras = [(nó, [(nó do elemento, N)])]: cada ponto da ponta recuada nos 4 nós do elemento da parede
    da principal onde ele cai (ou no mais perto, sem sair do elemento)."""
    out = []
    for (f, lado), d in lig.items():
        if d["n"] is None or f not in mc.casca_mapa:
            continue
        J = mc.casca_mapa[f]["juntas"]
        nos = J[0] if lado == "I" else J[-1]
        quads = []
        for fp in d["P"]:
            for k, _ in mc.casca_mapa.get(fp, {}).get("areas", ()):
                Q = np.array([mc.juntas[j] for j in mc.areas[k]["nos"]], float)
                nq = np.cross(Q[1] - Q[0], Q[3] - Q[0])
                if np.linalg.norm(nq) > 0 and abs(nq @ d["n"]) / np.linalg.norm(nq) > 0.999 \
                        and abs((Q[0] - d["q"]) @ d["n"]) < 1.0:
                    quads.append((mc.areas[k]["nos"], Q))
        if not quads:
            continue
        for j in nos:
            p = np.asarray(mc.juntas[int(j)], float)
            out.append((int(j), _pesos(p, quads)))
    if out:
        mc.casca_amarras = getattr(mc, "casca_amarras", []) + out


def _pesos(p, quads):
    melhor = None
    for nos, Q in quads:
        a, b = Q[1] - Q[0], Q[3] - Q[0]
        xi, eta = float((p - Q[0]) @ a / (a @ a)), float((p - Q[0]) @ b / (b @ b))
        fora = max(0.0, -xi, xi - 1, -eta, eta - 1)
        if melhor is None or fora < melhor[0]:
            melhor = (fora, nos, min(max(xi, 0.0), 1.0), min(max(eta, 0.0), 1.0))
    _, nos, xi, eta = melhor
    N = ((1 - xi) * (1 - eta), xi * (1 - eta), xi * eta, (1 - xi) * eta)
    return [(int(n), float(w)) for n, w in zip(nos, N) if w > 1e-12]


def na_malha(m, mod, mapa: dict) -> None:
    """mc.casca_amarras → equações (mod.restricoes_lin): u do ponto = Σ N·u dos nós do elemento (3 translações)."""
    inat = set(mapa.get("inativos", []))
    for j, pesos in getattr(m, "casca_amarras", None) or ():
        if j in inat or j not in mapa["juntas"]:
            continue
        nos = [mapa["juntas"][j]] + [mapa["juntas"][n] for n, _ in pesos]
        eqs = [[(0, g, 1.0)] + [(1 + i, g, -w) for i, (_, w) in enumerate(pesos)] for g in range(3)]
        mod.restricoes_lin.append((nos, eqs))
