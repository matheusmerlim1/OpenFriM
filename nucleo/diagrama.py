"""Diagrama de esforços como o SAP2000 (Display › Show Forces/Stresses › Frames: "Fill diagram"): cada barra vira
uma faixa preenchida a partir do eixo, com a largura proporcional ao esforço em cada estação, pintada pelo valor
(09/dez: "no sap ao analisar um perfil ele mostra de forma diferente o momento fletor e força cortante").

Planos e lados (convenção do SAP2000, CSI Analysis Reference 7.22):
- P, V2, T e M3 no plano 1-2; V3 e M2 no plano 1-3;
- momentos do lado TRACIONADO: M3 > 0 comprime a face +2 → desenhado para −2; M2 > 0 comprime a face +3 → para −3;
- P, V2, V3, T: valor positivo para o lado + do eixo do plano.
Saída sem dependência de tela: pontos (n, 3), faces no formato do VTK [3, a, b, c, …] e o valor em cada ponto.
"""
from __future__ import annotations

import numpy as np

PLANO = {"P": (2, 1.0), "V2": (2, 1.0), "T": (2, 1.0), "M3": (2, -1.0), "V3": (3, 1.0), "M2": (3, -1.0)}


def estacoes_por_barra(linhas: list[dict], comp: str) -> dict:
    """{barra: [(x mm, valor)]} na ordem das estações (as duplicadas por carga concentrada ficam as duas)."""
    out: dict = {}
    for r in linhas:
        out.setdefault(int(r["Frame"]), []).append((float(r["Station"]), float(r[comp])))
    return out


def faixa(base_i, u, w, est: list[tuple[float, float]], escala: float):
    """Faixa de uma barra: base no eixo (ponto I + x·u), ponta em base + valor·escala·w. Troca de sinal entre duas
    estações: corta no zero (dois triângulos), como o SAP."""
    pts, faces, vals = [], [], []

    def ponto(p, v):
        pts.append(p)
        vals.append(v)
        return len(pts) - 1

    for (x0, v0), (x1, v1) in zip(est[:-1], est[1:]):
        b0, b1 = base_i + x0 * u, base_i + x1 * u
        if abs(x1 - x0) < 1e-9:                                  # salto (carga concentrada): só a linha vertical
            continue
        if v0 * v1 < 0:                                          # cruza o zero
            xz = x0 + (x1 - x0) * v0 / (v0 - v1)
            bz = base_i + xz * u
            a, b, c = ponto(b0, v0), ponto(b0 + v0 * escala * w, v0), ponto(bz, 0.0)
            faces += [3, a, b, c]
            a, b, c = ponto(bz, 0.0), ponto(b1 + v1 * escala * w, v1), ponto(b1, v1)
            faces += [3, a, b, c]
            continue
        a, b = ponto(b0, v0), ponto(b1, v1)
        c, d = ponto(b1 + v1 * escala * w, v1), ponto(b0 + v0 * escala * w, v0)
        faces += [3, a, b, c, 3, a, c, d]
    return pts, faces, vals


def diagrama(m, linhas: list[dict], comp: str, tamanho: float, fracao: float = 0.08):
    """Diagrama de todas as barras: (pontos, faces, valores, extremos). A maior |esforço| vira fracao × tamanho do
    modelo (mm). extremos = [(ponto da ponta, valor, barra)] do máximo e do mínimo de cada barra (rótulos)."""
    if comp not in PLANO:
        raise ValueError(f"esforço '{comp}' sem diagrama")
    por = estacoes_por_barra(linhas, comp)
    vmax = max((abs(v) for est in por.values() for _, v in est), default=0.0)
    escala = fracao * tamanho / vmax if vmax > 0 else 0.0
    eixo, lado = PLANO[comp]
    P, F, V, ext = [], [], [], []
    from nucleo.sap.eixos_lote import eixos_sap_lote
    fs = [f for f, est in sorted(por.items()) if f in m.barras and len(est) >= 2]
    X1, E2, E3 = eixos_sap_lote(m, fs)        # = m.eixos_sap(f) barra a barra (SAP2000: no U, 2 e 3 invertidos)
    for ib, f in enumerate(fs):
        est = por[f]
        x1, e2, e3 = X1[ib], E2[ib], E3[ib]
        w = lado * (e2 if eixo == 2 else e3)
        pi = np.asarray(m.juntas[m.barras[f]["i"]], float)
        pts, faces, vals = faixa(pi, x1, w, est, escala)
        n0 = len(P)
        P += pts
        k = 0
        while k < len(faces):
            F += [faces[k]] + [n0 + i for i in faces[k + 1:k + 1 + faces[k]]]
            k += faces[k] + 1
        V += vals
        for x, v in {max(est, key=lambda t: t[1]), min(est, key=lambda t: t[1])}:
            if abs(v) > 0.05 * vmax:
                ext.append((pi + x * x1 + v * escala * w, v, f))
    return (np.array(P, float).reshape(-1, 3), np.array(F, int), np.array(V, float), ext)


def _eixos2(m, barras, k) -> dict:
    """{barra: eixo 2 (ou None)} das barras dos trechos k: todas de uma vez (eixos_lote, igual bit a bit a m.eixos;
    rodada 6 de tempo: ~0,3 s por desenho no andaime de 17 mil barras); a que der erro sozinha fica sem eixos, como
    antes."""
    if barras is None:
        return {}
    fs = list(dict.fromkeys(int(f) for f in np.asarray(barras)[k].tolist()))
    ok = [f for f in fs if f in m.barras]
    out: dict = dict.fromkeys(fs)
    try:
        from nucleo.sap.eixos_lote import eixos_lote
        out.update(zip(ok, eixos_lote(m, ok)[1]))
    except Exception:  # noqa: BLE001 — barra com dado ruim: uma a uma, como antes
        for f in ok:
            try:
                out[f] = m.eixos(f)[1]
            except Exception:  # noqa: BLE001
                out[f] = None
    return out


def diagrama_elementos(m, pontos, elementos, valores, barras, tamanho: float, fracao: float = 0.08):
    """Diagrama preenchido de um resultado por trecho de barra (tensão, deslocamento…), como o "Frame stresses" do
    SAP2000 em modo diagrama: em cada trecho, faixa no plano 1-2 da barra com altura proporcional ao valor (sinal
    mantido). Devolve (pontos, faces, valores)."""
    P0 = np.asarray(pontos, float)
    E = np.asarray(elementos, int)
    v = np.asarray(valores, float)
    vmax = float(np.max(np.abs(v))) if len(v) else 0.0
    escala = fracao * tamanho / vmax if vmax > 0 else 0.0
    if not len(E):
        return np.zeros((0, 3)), np.zeros(0, int), np.zeros(0)
    # em lote (23/dez: ~0,5 s por desenho no andaime de 37 mil elementos): cada trecho tem o mesmo valor nas duas
    # pontas, então faixa() dá sempre o retângulo b0, b1, b1 + v·e·w, b0 + v·e·w — as mesmas contas, por linha
    A, B = E[:, 0], E[:, 1]
    U = P0[B] - P0[A]
    L = np.linalg.norm(U, axis=1)
    ok = L >= 1e-9
    k = np.flatnonzero(ok)
    U = U[k] / L[k][:, None]
    W = np.empty_like(U)
    cache = _eixos2(m, barras, k)
    for j, e in enumerate(k.tolist()):
        w = cache.get(int(barras[e]) if barras is not None else None)
        if w is None:                                            # sem eixos: perpendicular qualquer
            u = U[j]
            w = np.cross(u, [0, 0, 1.0]) if abs(u[2]) < 0.99 else np.array([1.0, 0, 0])
            w = w / np.linalg.norm(w)
        W[j] = w
    base = P0[A[k]]
    b0, b1 = base + 0.0 * U, base + L[k][:, None] * U
    h = (v[k] * escala)[:, None] * W
    P = np.stack([b0, b1, b1 + h, b0 + h], axis=1).reshape(-1, 3)
    n0 = 4 * np.arange(len(k))[:, None]
    F = (np.array([3, 0, 1, 2, 3, 0, 2, 3])[None, :] + n0 * np.array([0, 1, 1, 1, 0, 1, 1, 1])[None, :]).ravel()
    return P, F.astype(int), np.repeat(v[k], 4)
