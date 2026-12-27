"""Casca solta (pedido de 27/dez: "a verificação tem que ver se tem algo na casca solta"): como o SOLIDWORKS Simulation
acusa corpo livre (sem fixação nem contato/união), aqui a malha de ANÁLISE (nós de casca unidos aos de barra dentro
da tolerância de união — nucleo/casca_config) é dividida em partes conexas e cada área de casca é conferida:

- erro: a parte da casca não tem apoio nem mola ao chão (corpo livre: a análise dá mecanismo);
- aviso: a casca não toca nenhuma barra, mas há barra a menos de PERTO × a tolerância (ou ≤ PERTO_MM) — quase
  encostada: provavelmente devia estar unida (aumente a tolerância de união ou ligue a borda à barra);
- aviso: a área ficou partida em pedaços sem ligação entre si (ilhas na malha da própria área).

Só roda com áreas de membrana/placa/casca (modelo só de barras: nada muda). Itens no formato do Conferir entradas, com
"areas" (as áreas do problema, para o realce na vista) e "alvo" = "cascas" (Configurar cascas)."""
from __future__ import annotations

import numpy as np

from .conferir_entradas import _item, _lista

COM_RIGIDEZ = ("membrana", "placa", "casca")
PERTO = 50.0                  # × tolerância de união: "quase encostada"
PERTO_MM = 100.0


def _tem_casca(m) -> bool:
    from .casca_config import em_cascas
    if em_cascas(m) and m.barras:                    # análise em CASCAS: as barras viram cascas
        return True
    return any((m.secoes_area.get(a.get("secao")) or {}).get("tipo") in COM_RIGIDEZ for a in m.areas.values())


def _partes(mod) -> np.ndarray:
    """Parte (componente conexa) de cada nó da malha: barras, cascas, vínculos e restrições ligam."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(mod.nos)
    pares = [(b.ni - 1, b.nj - 1) for b in mod.barras]
    pares += [(int(c["nos"][0]) - 1, int(x) - 1) for c in mod.cascas for x in c["nos"][1:]]
    pares += [(int(a) - 1, int(b) - 1) for a, b, *_ in getattr(mod, "vinculos", None) or []]
    for nos, *_ in getattr(mod, "restricoes_lin", None) or []:
        pares += [(int(nos[0]) - 1, int(x) - 1) for x in nos[1:]]
    pares += [(int(a) - 1, int(b) - 1) for a, b, *_ in getattr(mod, "molas_par", None) or []
              if isinstance(a, (int, np.integer)) and isinstance(b, (int, np.integer))]
    p = np.asarray(pares, np.int64).reshape(-1, 2)
    G = coo_matrix((np.ones(len(p)), (p[:, 0], p[:, 1])), shape=(n, n))
    return connected_components(G, directed=False)[1]


def _apoiados(mod) -> set:
    """Nós com algum GDL preso ou mola ao chão."""
    out = {no.id for no in mod.nos if any(no.restricao)}
    for x in getattr(mod, "molas", None) or []:
        k = x[0] if isinstance(x, (tuple, list)) else getattr(x, "no", None)
        if isinstance(k, (int, np.integer)):
            out.add(int(k))
    return out


def _dist_barras(P: np.ndarray, A: np.ndarray, B: np.ndarray) -> tuple[float, int]:
    """Menor distância dos pontos P aos segmentos AB e o índice do segmento."""
    if not len(A) or not len(P):
        return np.inf, -1
    melhor, idx = np.inf, -1
    for i in range(0, len(P), 256):
        Q = P[i:i + 256, None, :]
        d = B - A
        L2 = np.maximum((d * d).sum(axis=1), 1e-12)
        s = np.clip(((Q - A) * d).sum(axis=2) / L2, 0.0, 1.0)
        D = np.linalg.norm(Q - (A + s[..., None] * d), axis=2)
        k = int(np.argmin(D))
        if D.flat[k] < melhor:
            melhor, idx = float(D.flat[k]), k % len(A)
    return melhor, idx


def verificar(m) -> list[dict]:
    """Itens de casca solta / quase encostada / partida (vazio sem casca)."""
    if not m.areas or not _tem_casca(m):
        return []
    from . import casca_config as CC
    from .verificar_rigidez import _malha
    orig = m
    if CC.em_cascas(m):
        from .casca_conversao import converter
        m = converter(m)                              # a malha que a análise em cascas vai usar
    mod, mapa = _malha(m)
    if not mod.cascas:
        return []
    lab = _partes(mod)
    apoio = _apoiados(mod)
    parte_apoiada = {int(lab[n - 1]) for n in apoio}
    parte_barra = {int(lab[b.ni - 1]) for b in mod.barras}
    X = np.array([[no.x, no.y, no.z] for no in mod.nos], float)
    bar_a = np.array([X[b.ni - 1] for b in mod.barras]).reshape(-1, 3)
    bar_b = np.array([X[b.nj - 1] for b in mod.barras]).reshape(-1, 3)
    barra_sap = {int(e): f for f, d in (mapa.get("barras") or {}).items() for e in d.get("elementos", [])}
    tol = CC.tolerancia(m)
    out, soltas, perto = [], [], []
    for k, idx in sorted((mapa.get("cascas") or {}).items()):
        if not idx:
            continue
        nos = sorted({int(n) for i in idx for n in mod.cascas[i]["nos"]})
        partes = {int(lab[n - 1]) for n in nos}
        cantos = [j for j in m.areas[k]["nos"] if j in orig.juntas]
        if len(partes) > 1:
            out.append(_casca("aviso", f"Área {k}: a malha da casca ficou em {len(partes)} pedaços sem ligação entre "
                              "si — confira o contorno (linhas que não fecham, furo que corta a área).", cantos, [k]))
        prox = None
        if not partes & parte_barra and len(mod.barras) and not m.areas[k].get("perfil"):
            d, i = _dist_barras(X[np.array(nos) - 1], bar_a, bar_b)
            if d <= max(PERTO * tol, PERTO_MM):
                prox = (d, barra_sap.get(i + 1))          # elemento i + 1 da malha → barra do modelo
        if not partes & parte_apoiada:
            soltas.append((k, cantos, prox))
        elif prox:
            perto.append((k, cantos, *prox))
    soltas = _por_barra(m, orig, soltas)
    if soltas:
        areas = [k for k, *_ in soltas]
        nos = sorted({j for _, c, _ in soltas for j in c})
        quase = [f"área {k} a {p[0]:.1f} mm de uma barra" for k, _, p in soltas if p]
        barras = sorted({p[1] for *_, p in soltas if p and p[1]})
        out.append(_casca("erro", f"Casca solta (corpo livre): área(s) {_lista(areas)} sem apoio e sem união com "
                          "barra apoiada — a análise daria mecanismo. Una a casca às barras (borda sobre a viga, "
                          "dentro da tolerância de união) ou dê um apoio."
                          + (f" Quase encostada: {'; '.join(quase[:4])} (tolerância de união {tol:g} mm)." if quase
                             else ""), nos, areas, barras))
    for k, cantos, d, f in perto:
        out.append(_casca("aviso", f"Área {k}: casca sem união com as barras, a {d:.1f} mm de uma barra "
                          f"(tolerância de união {tol:g} mm) — se deviam estar ligadas, aumente a tolerância em "
                          "Configurar cascas ou leve a borda até a barra.", cantos, [k], [f] if f else []))
    return out


def _casca(nivel, texto, nos, areas, barras=()) -> dict:
    x = _item(nivel, "casca", texto, nos, barras)
    x["areas"], x["alvo"] = list(areas), "cascas"
    return x


def coberto(item: dict, cascas: list[dict]) -> bool:
    """O item "parte sem apoio" do Conferir entradas cujos nós são todos de cascas soltas já acusadas (o item da
    casca, mais claro, fica no lugar dele)."""
    if item.get("tipo") != "apoio" or item.get("nivel") != "erro" or not item.get("nos"):
        return False
    nos = {j for x in cascas if x["nivel"] == "erro" for j in x["nos"]}
    return bool(nos) and set(item["nos"]) <= nos and not item.get("barras")


def _por_barra(m, orig, soltas: list) -> list:
    """Cascas de perfil (barra convertida) soltas: uma entrada por BARRA ("barra <f>") com os nós dela."""
    out, vistas = [], {}
    for k, cantos, prox in soltas:
        pf = (m.areas.get(k) or {}).get("perfil")
        if not pf:
            out.append((k, cantos, prox))
            continue
        f = int(str(pf).split(":")[0])
        if f not in vistas:
            vistas[f] = len(out)
            b = orig.barras.get(f) or {}
            out.append((f"barra {f}", [j for j in (b.get("i"), b.get("j")) if j is not None], prox))
    return out
