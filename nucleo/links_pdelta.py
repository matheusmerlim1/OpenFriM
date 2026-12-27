"""P-Δ do link de comprimento nulo entre dois nós na flambagem (erros-26).

O link de mola entre dois nós (nucleo/links_mola.aplicar_entre, nucleo/molas_par) não tinha rigidez geométrica: λ1
15,7592 contra 15,2385 do SAP2000 26 (+3,4 %) no conjunto com as 6 rigidezes finitas. Rodadas no SAP2000 isolaram o
termo: só aparece com força axial P no link (U1) E deformação transversal possível (U2 ou U3 com mola): a força P
age na direção 1 girada pela rotação média dos dois nós e o binário P·Δ da deformação transversal Δ vai metade para
cada nó — a matriz simétrica

    G = ½ [θa + θb]ᵀ C (u_b − u_a) + transposta,   C = −P·[e1]×   (P de tração > 0, e1 = eixo 1 do link na malha)

(GDL de translação × rotação; nos de rotação × rotação e translação × translação, nada). Com ela o λ do SAP2000 sai
nos 3 modos (15,2385 / 48,6804 / 130,767) e nas variantes (só U1+U3, ângulo 0, U1 de 2e3 a 2e8 N/mm).

Decisão física (como a da mola de ponta, erros-24): o SAP2000 26 NÃO põe o termo quando U1 do link é FIXO (λ igual ao
sem termo), mas põe com U1 de 2e8 N/mm — o λ não tende ao do fixo quando a mola endurece (salto de 3 %). Aqui o P do
U1 fixo entra também (força da penalidade, s·(e1·Δ)): o fixo é o limite da mola rígida. Divergência registrada nos
testes (test_erro_link_pdelta)."""
from __future__ import annotations

import numpy as np


def registrar(mod, a: int, b: int, e1, k_u1, fixo: bool) -> None:
    """Guarda o link (nós da malha a, b; eixo 1 na malha; rigidez de U1 ou None; U1 fixo) em mod.links_kg."""
    if not fixo and not k_u1:
        return                                          # U1 livre: sem força axial, sem termo
    if getattr(mod, "links_kg", None) is None:
        mod.links_kg = []
    mod.links_kg.append((int(a), int(b), tuple(float(x) for x in e1), float(k_u1 or 0.0), bool(fixo)))


def _diag(K) -> np.ndarray:
    return np.asarray(K.diagonal() if hasattr(K, "diagonal") and not isinstance(K, np.ndarray) else np.diag(K))


def forcas(mod, K, desloc) -> list[float]:
    """P (tração > 0) de cada link de mod.links_kg pelos deslocamentos da 1ª ordem. U1 fixo: a penalidade s sai da
    diagonal da K montada (s = diagonal − o resto, que é ~1/fator dela: erro ~1e-5)."""
    d = np.asarray(desloc, float).reshape(-1)
    dg = _diag(K) if any(f for *_, f in getattr(mod, "links_kg", None) or []) else None
    out = []
    for a, b, e1, k, fixo in getattr(mod, "links_kg", None) or []:
        e = np.asarray(e1, float)
        ta, tb = slice(6 * (a - 1), 6 * a - 3), slice(6 * (b - 1), 6 * b - 3)
        along = float(e @ (d[tb] - d[ta]))
        if fixo:
            i = int(np.argmax(np.abs(e)))
            s = min(abs(float(dg[6 * (a - 1) + i])), abs(float(dg[6 * (b - 1) + i]))) / max(e[i] ** 2, 1e-12)
            out.append(s * along)
        else:
            out.append(k * along)
    return out


def _cruz(v) -> np.ndarray:
    x, y, z = v
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])


def triplas(mod, P: list[float]) -> tuple[list, list, list]:
    """(linhas, colunas, valores) da matriz geométrica dos links (soma-se à KG)."""
    li, co, va = [], [], []
    for (a, b, e1, _, _), p in zip(getattr(mod, "links_kg", None) or [], P):
        if not p:
            continue
        C = -p * _cruz(e1)
        ta, tb = np.arange(6 * (a - 1), 6 * a - 3), np.arange(6 * (b - 1), 6 * b - 3)
        for r in (np.arange(6 * (a - 1) + 3, 6 * a), np.arange(6 * (b - 1) + 3, 6 * b)):
            for t, sinal in ((tb, 0.5), (ta, -0.5)):
                B = sinal * C
                li += np.repeat(t, 3).tolist() + np.repeat(r, 3).tolist()
                co += np.tile(r, 3).tolist() + np.tile(t, 3).tolist()
                va += B.ravel().tolist() + B.T.ravel().tolist()
    return li, co, va


def somar(mod, K, KG, desloc):
    """KG + a rigidez geométrica dos links (densa ou esparsa; GDL internos além dos nós ficam como estão)."""
    if not getattr(mod, "links_kg", None) or desloc is None:
        return KG
    li, co, va = triplas(mod, forcas(mod, K, desloc))
    if not va:
        return KG
    if isinstance(KG, np.ndarray):
        KG = KG.copy()
        np.add.at(KG, (np.asarray(li), np.asarray(co)), np.asarray(va))
        return KG
    from scipy.sparse import coo_matrix
    return (KG + coo_matrix((va, (li, co)), shape=KG.shape)).tocsr()
