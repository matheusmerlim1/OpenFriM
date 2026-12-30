"""Ver malha (pedido de 27/dez, como o "Mostrar malha" do SOLIDWORKS Simulation): a malha de ANÁLISE das cascas
(elementos e nós) e a das barras (nós de junta, nós intermediários e a divisão em elementos), com contagens e a
qualidade dos elementos de casca:

- razão de aspecto: quadrilátero = maior lado ÷ menor lado; triângulo (nó repetido) = L²max·√3 ÷ (4·área)
  (1 = triângulo equilátero) — o SOLIDWORKS sugere < 3 na maior parte e acusa > 10;
- jacobiano: menor ÷ maior determinante de J nos 4 cantos do quadrilátero (1 = paralelogramo; ≤ 0 = elemento
  dobrado, inválido); triângulo = 1.

dados(proj, combo) → dict só com numpy (a vista desenha; o relatório não usa)."""
from __future__ import annotations

import numpy as np

AR_RUIM = 10.0                 # razão de aspecto acima disto: elemento ruim (SOLIDWORKS: > 10 merece olhar)
JAC_RUIM = 0.2                 # jacobiano abaixo disto: elemento muito distorcido


def qualidade(P: np.ndarray, quads: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(razão de aspecto, jacobiano) de cada elemento (quads: índices em P, 4 por elemento; triângulo repete o nó)."""
    Q = np.asarray(P, float)[np.asarray(quads, int).reshape(-1, 4)]
    m = len(Q)
    ar, jac = np.ones(m), np.ones(m)
    if not m:
        return ar, jac
    tri = np.array([len(set(map(int, q))) == 3 for q in np.asarray(quads).reshape(-1, 4)])
    lados = np.linalg.norm(np.roll(Q, -1, axis=1) - Q, axis=2)          # (m, 4)
    # quadriláteros
    q = ~tri
    if q.any():
        L = lados[q]
        ar[q] = L.max(axis=1) / np.maximum(L.min(axis=1), 1e-12)
        a, b = np.roll(Q[q], -1, axis=1) - Q[q], np.roll(Q[q], 1, axis=1) - Q[q]
        n = np.cross(Q[q][:, 2] - Q[q][:, 0], Q[q][:, 3] - Q[q][:, 1])
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        det = np.einsum("mki,mi->mk", np.cross(a, b), n)                  # área orientada em cada canto
        jac[q] = det.min(axis=1) / np.maximum(det.max(axis=1), 1e-12)
    if tri.any():
        T = Q[tri]
        A = np.array([0.5 * np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0]) + np.cross(t[2] - t[0], t[3] - t[0]))
                      for t in T])
        Lm = lados[tri].max(axis=1)
        ar[tri] = Lm ** 2 * np.sqrt(3.0) / (4 * np.maximum(A, 1e-12))
    return ar, jac


def _beam(proj, combo: str) -> dict | None:
    """Malha das BARRAS (beam) do modelo do usuário, para comparar com a de análise em CASCAS: pontos no sistema do
    SAP2000, elementos, nós de junta (None em BARRAS — a malha de análise já é a das barras)."""
    from . import casca_config as CC
    m = proj.sap
    if not CC.em_cascas(m) or not m.barras:
        return None
    guard = proj.__dict__.setdefault("_malha_beam", {})
    ch = (combo, id(proj.__dict__.get("_sap_casca")))         # refeita quando a cópia convertida é refeita
    if ch not in guard:
        from .sap.mastan import montar_mastan
        mod, mapa = montar_mastan(m, combo)
        xyz = np.array([[n.x, n.y, n.z] for n in mod.nos], float) + np.asarray(mapa.get("origem") or (0, 0, 0))
        P = np.column_stack([xyz[:, 0], -xyz[:, 2], xyz[:, 1]]) if len(xyz) else np.zeros((0, 3))
        E = np.array([[b.ni - 1, b.nj - 1] for b in mod.barras], int).reshape(-1, 2)
        nos = np.unique(E.reshape(-1)) if len(E) else np.zeros(0, int)
        juntas = sorted({mapa["juntas"][j] - 1 for j in m.juntas if j in mapa["juntas"]} & set(nos.tolist()))
        guard.clear()
        guard[ch] = {"pontos": P, "barras": E, "nos": nos, "juntas": juntas}
    return guard[ch]


def dados(proj, combo: str) -> dict:
    """{"pontos" (n, 3) SAP, "quads" (e, 4), "barras" (b, 2), "nos_barra" [índices], "juntas" [índices],
    "ar", "jac", "n_nos", "n_cascas", "n_barras", "n_nos_casca", "n_nos_barra", "ruins", "beam", "ajuste"} — "beam" (em
    CASCAS) = malha das barras do modelo (beam): {"pontos", "barras", "nos", "juntas"}."""
    g = proj.geometria(combo)
    P, E = g["pontos"], g["elementos"]
    cas = proj.cascas(combo)
    quads = cas["quads"] if cas is not None else np.zeros((0, 4), int)
    ar, jac = qualidade(P, quads)
    nos_barra = np.unique(E.reshape(-1)) if len(E) else np.zeros(0, int)
    nos_casca = np.unique(quads.reshape(-1)) if len(quads) else np.zeros(0, int)
    juntas = sorted(set(g["juntas"].values()) & set(nos_barra.tolist()))
    return {"pontos": P, "quads": quads, "barras": E, "nos_barra": nos_barra, "juntas": juntas,
            "ar": ar, "jac": jac, "n_nos": int(len(np.union1d(nos_barra, nos_casca))), "n_cascas": int(len(quads)),
            "n_barras": int(len(E)), "n_nos_casca": int(len(nos_casca)), "n_nos_barra": int(len(nos_barra)),
            "ruins": int(((ar > AR_RUIM) | (jac < JAC_RUIM)).sum()), "beam": _beam(proj, combo),
            "ajuste": getattr(proj.__dict__.get("_sap_casca"), "casca_ajuste", None)}


def resumo(d: dict) -> str:
    """Texto da legenda, uma informação por linha (como as informações da malha do SOLIDWORKS): total, cascas e
    qualidade, barras da análise e, em CASCAS, a malha das barras (beam) do modelo."""
    linhas = [f"Malha de análise: {d['n_nos']} nós"]
    if d["n_cascas"]:
        linhas.append(f"Cascas: {d['n_cascas']} elementos, {d['n_nos_casca']} nós")
        nt = int(sum(1 for q in d["quads"] if len(set(map(int, q))) == 3))
        if nt:                                          # casca-4: forma do elemento (nucleo.casca_forma)
            linhas.append(f"Forma: {d['n_cascas'] - nt} quadriláteros, {nt} triângulos")
        linhas.append(f"Razão de aspecto máx. {float(d['ar'].max()):.2f}; jacobiano mín. {float(d['jac'].min()):.2f}")
        if d["ruins"]:
            linhas.append(f"{d['ruins']} elemento(s) ruim(ns) (em vermelho)")
    if d["n_barras"]:
        n, nj = d["n_nos_barra"], len(d["juntas"])
        linhas.append(f"Barras: {d['n_barras']} elementos, {n} nós ({nj} de junta, {n - nj} intermediários)")
    aj = d.get("ajuste")
    if aj and aj.get("ajustada"):                       # malha automática engrossada para caber (casca_malha_auto)
        linhas.append(f"Malha ajustada à memória: elemento {aj['fator']:g}× o automático, {aj['cascas']} cascas "
                      f"(pedido: {aj['cascas_pedido']}), ~{aj['mb'] / 1024:.1f} GB estimados")
    bm = d.get("beam")
    if bm is not None:
        n, nj = len(bm["nos"]), len(bm["juntas"])
        linhas.append(f"Malha das barras (beam): {len(bm['barras'])} elementos, {n} nós ({nj} de junta, "
                      f"{n - nj} intermediários)")
    return "\n".join(linhas)
