"""Encaixe do contorno do perfil no corte do sólido com a linha num ponto cardinal ou vértice (nucleo.leitor_sw).

Busca em grade (âncora × ângulo a cada 3°) + refino a 1°, 0,2° e 0,05°, com o MESMO resultado da busca exaustiva
antiga (18/dez, tempo da importação do SOLIDWORKS: treliça de 1500 mm 27 s → < 2 s). O erro de uma célula (âncora,
ângulo) é a média, nos pontos do contorno, da distância ao corte; só se calcula exato onde a célula PODE ser o
mínimo, com limites exatos:
  * subconjunto dos pontos: a distância ao corte é 1-Lipschitz (|d(p) − d(q)| ≤ |p − q|, e a rotação conserva
    |p − q|) → limites de TODAS as células numa consulta só à árvore;
  * corte quase igual a um já visto (barras iguais da mesma peça): com δ = distância de Hausdorff entre os cortes,
    o erro de cada célula muda no máximo δ → limites e erros exatos do outro corte, alargados de δ.
Célula com limite inferior acima do menor limite superior da mesma âncora não é o mínimo; as demais têm o erro exato
com as mesmas contas (mesma média, mesma ordem) da busca antiga → mínimo e desempate (primeiro índice) iguais."""
from __future__ import annotations

import math

import numpy as np

FOLGA = 1e-7                 # mm: arredondamento dos limites (as contas exatas não dependem dela)
PASSOS = (24, 6)             # subconjuntos dos limites: 1 ponto em cada 24, depois em cada 6
PERTO = 0.05                 # mm: corte a menos disto de um já visto reaproveita os limites dele
_VISTOS: dict = {}           # (contorno, âncoras, grade) → [_Corte] dos cortes já vistos (os 8 últimos)


class _Corte:
    """Um corte já encaixado: pontos, árvore, limites da grade e erros exatos calculados."""

    def __init__(self, S, arv, inf, teto):
        self.S, self.arv, self.inf, self.teto, self.exato = S, arv, inf, teto, {}
        self.grade = np.full(inf.shape, np.nan)         # erros exatos da grade (âncora × ângulo) já calculados


def _girar_varios(Q: np.ndarray, tetas) -> np.ndarray:
    """leitor_sw._girar de Q (n×2) para cada ângulo → (k, n, 2), elemento a elemento as mesmas contas."""
    c = np.array([math.cos(t) for t in tetas])[:, None]
    s = np.array([math.sin(t) for t in tetas])[:, None]
    x, y = Q[:, 0][None, :], Q[:, 1][None, :]
    return np.stack([x * c + y * s, -x * s + y * c], axis=-1)


def _chave(pk, t) -> tuple:
    return np.asarray(pk, float).tobytes(), float(t)


def erros_exatos(arv, pc: np.ndarray, celulas, guardar: dict | None = None) -> list[float]:
    """Erro (média das distâncias ao corte) de cada célula (âncora, ângulo), como leitor_sw fazia uma a uma."""
    if not celulas:
        return []
    G = np.concatenate([_girar_varios(pc - pk, [t]) for pk, t in celulas])
    d = arv.query(G.reshape(-1, 2))[0].reshape(len(celulas), len(pc))
    e = [float(linha.mean()) for linha in d]
    if guardar is not None:
        guardar.update({_chave(pk, t): v for (pk, t), v in zip(celulas, e)})
    return e


def _limites(arv, pc: np.ndarray, ancoras, grade, celulas: np.ndarray, passo: int) -> tuple[np.ndarray, np.ndarray]:
    """(inferior, superior) do erro das células (linhas [âncora, ângulo], em ordem de âncora), por 1 ponto em cada
    `passo`."""
    n = len(pc)
    sub = np.arange(0, n, passo)
    dd = np.sqrt(((pc[:, None, :] - pc[sub][None, :, :]) ** 2).sum(-1))
    dono = dd.argmin(axis=1)
    folga = float(dd[np.arange(n), dono].sum()) / n + FOLGA   # média de |p − q(p)|
    peso = np.bincount(dono, minlength=len(sub)) / n
    G = np.concatenate([_girar_varios(pc[sub] - ancoras[a], grade[celulas[celulas[:, 0] == a, 1]])
                        for a in np.unique(celulas[:, 0])])
    media = arv.query(G.reshape(-1, 2))[0].reshape(len(celulas), len(sub)) @ peso
    return media - folga, media + folga


def limites_da_grade(arv, pc: np.ndarray, ancoras, grade) -> tuple[np.ndarray, np.ndarray]:
    """(limite inferior do erro de cada célula, âncora × ângulo; limite superior do mínimo de cada âncora)."""
    celulas = np.array([(a, i) for a in range(len(ancoras)) for i in range(len(grade))])
    inf_tudo = np.zeros((len(ancoras), len(grade)))
    teto = np.full(len(ancoras), math.inf)
    for passo in PASSOS:
        if len(pc) >= 2 * passo:
            inf, sup = _limites(arv, pc, ancoras, grade, celulas, passo)
            inf_tudo[celulas[:, 0], celulas[:, 1]] = inf
            for a in np.unique(celulas[:, 0]):
                teto[a] = min(teto[a], sup[celulas[:, 0] == a].min())
            celulas = celulas[inf <= teto[celulas[:, 0]]]
    return inf_tudo, teto


def _hausdorff(arv1, S1, arv2, S2) -> float:
    """Maior distância de um ponto de um conjunto ao outro (nos dois sentidos): |d_S1(q) − d_S2(q)| ≤ isto."""
    return max(float(arv2.query(S1)[0].max()), float(arv1.query(S2)[0].max()))


def _corte(arv, S, pc, ancoras, grade) -> tuple[_Corte, _Corte | None, float]:
    """(este corte, corte quase igual já visto ou None, δ entre os dois)."""
    k = (pc.tobytes(), np.asarray(ancoras, float).tobytes(), np.asarray(grade).tobytes())
    vistos = _VISTOS.setdefault(k, [])
    ref, d = None, math.inf
    for v in vistos:
        if abs(len(v.S) - len(S)) <= len(S) // 4 + 2:
            d = _hausdorff(arv, S, v.arv, v.S)
            if d <= PERTO:
                ref = v
                break
    if ref is not None:                     # fica o já visto como base (tem os erros exatos de mais células)
        return _Corte(S, arv, ref.inf - d - FOLGA, ref.teto + d + FOLGA), ref, d
    este = _Corte(S, arv, *limites_da_grade(arv, pc, ancoras, grade))
    vistos.insert(0, este)
    del vistos[8:]
    if len(_VISTOS) > 256:
        _VISTOS.pop(next(iter(_VISTOS)))
    return este, ref, d


def _faixa(ref: _Corte | None, d: float, pk, t) -> tuple[float, float]:
    """Limites do erro da célula pelo erro exato do corte quase igual (se calculado), senão (0, ∞)."""
    e = ref.exato.get(_chave(pk, t)) if ref is not None else None
    return (0.0, math.inf) if e is None else (e - d - FOLGA, e + d + FOLGA)


def _min_exato(arv, pc, celulas, inf, sup, este) -> tuple[float, int]:
    """(menor erro, primeiro índice dele) entre as células, calculando exato só as que podem ser o mínimo."""
    idx = np.where(np.asarray(inf) <= min(sup))[0]
    e = erros_exatos(arv, pc, [celulas[i] for i in idx], este.exato)
    j = int(np.argmin(e))
    return e[j], int(idx[j])


def melhor_na_grade(arv, pc, ancoras, grade, este, ref, d) -> list[tuple[float, int] | None]:
    """Por âncora: (menor erro, primeiro índice do ângulo com esse erro) — igual a np.argmin da lista completa; None
    = âncora que não pode ganhar (o limite inferior dela passa, com folga, do erro exato de todas as que ficaram)."""
    lim = {}
    for a in range(len(ancoras)):
        inf, sup = este.inf[a], este.teto[a]
        if ref is not None:                             # erros exatos do corte quase igual, alargados de δ
            g = ref.grade[a]
            ok = ~np.isnan(g)
            if ok.any():
                inf = np.where(ok, np.maximum(inf, g - d - FOLGA), inf)
                sup = min(sup, float(g[ok].min()) + d + FOLGA)
        lim[a] = (inf, sup)
    piso = {a: lim[a][0][lim[a][0] <= lim[a][1]].min() for a in lim}
    exato: dict = {}
    while True:                                     # âncoras em ordem de piso, até o piso passar do pior exato
        pior = max((v[0] for v in exato.values()), default=None)
        novas = [a for a in piso if a not in exato and piso[a] <= pior + 1e-5] if exato else \
            [min(piso, key=piso.get)]
        if not novas:
            break
        for a in novas:
            inf, sup = lim[a]
            idx = np.where(inf <= sup)[0]
            e = erros_exatos(arv, pc, [(ancoras[a], grade[i]) for i in idx], este.exato)
            este.grade[a, idx] = e
            j = int(np.argmin(e))
            exato[a] = (e[j], int(idx[j]))
    return [exato.get(a) for a in range(len(ancoras))]


def buscar(arv, S, pc: np.ndarray, ancoras, grade, girar: bool) -> tuple[float, np.ndarray, float]:
    """Melhor (erro, âncora, ângulo): grade e depois refino a 1°, 0,2° e 0,05° em torno do melhor."""
    este, ref, d = _corte(arv, S, pc, ancoras, grade)
    melhor = None
    for pk, ei in zip(ancoras, melhor_na_grade(arv, pc, ancoras, grade, este, ref, d)):
        if ei is None:
            continue
        e, i = ei
        if melhor is None or e < melhor[0] - 1e-6:
            melhor = (float(e), pk, float(grade[i]))
    e0, pk, t0 = melhor
    for h in ((np.radians(1.0), np.radians(0.2), np.radians(0.05)) if girar else ()):
        cand = [t0 + j * h for j in range(-3, 4)]
        fx = [_faixa(ref, d, pk, t) for t in cand]
        e0, j = _min_exato(arv, pc, [(pk, t) for t in cand], [f[0] for f in fx], [f[1] for f in fx], este)
        t0 = cand[j]
    return e0, pk, t0
