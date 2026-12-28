"""Tensões e momentos das cascas nos EIXOS DA ÁREA, como o SAP2000 os mostra (decisão do usuário, 28/dez, erros-38).

O cálculo de cada elemento é feito nos eixos dele (eixo 1 ao longo do 1º lado — areas_elemento.plano); antes os
resultados S11, S22, S12 e M11, M22, M12 saíam nesses eixos, que dependem de como a malha corta a área. Agora saem
nos eixos locais da ÁREA (nucleo/sap/areas_sap_bordas.eixos_area: 3 normal, 2 para cima — área horizontal: 2 = +Y,
1 = X — girados do ângulo da AREA LOCAL AXES). Cada elemento leva c["e1a"] = eixo 1 da área nos eixos da malha
(nucleo/sap/areas_sap); as áreas das barras convertidas em cascas (análise em CASCAS) têm o eixo 1 ao longo da barra
(o 1º lado da área, m.areas[k]["eixo1"] = "lado"). Só a SAÍDA gira (Projeto.cascas, casca_tensoes, desenho, lajes
de concreto): rigidez, KG e forças nodais (esforços integrados das barras convertidas) ficam nos eixos do elemento.

Giro do tensor (θ = ângulo do eixo 1 da área medido do eixo 1 do elemento, c = cos θ, s = sen θ):
    S11' = c²·S11 + s²·S22 + 2cs·S12;  S22' = s²·S11 + c²·S22 − 2cs·S12;  S12' = cs·(S22 − S11) + (c² − s²)·S12
(igual para M). Von Mises não muda; a tensão "normal" (máx. |S11|, |S22| da face) passa a ser a dos eixos da área."""
from __future__ import annotations

import numpy as np

PARES = (("s11", "s22", "s12"), ("m11", "m22", "m12"))
TOL = 1e-12                       # |sen θ| abaixo disso (e cos θ > 0): eixos iguais, nada a girar (bit a bit)


def angulos(R: np.ndarray, e1a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(cos θ, sen θ) do eixo 1 da área e1a (m, 3) nos eixos dos elementos R (m, 3, 3; linhas e1, e2, e3)."""
    c = np.einsum("mi,mi->m", e1a, R[:, 0])
    s = np.einsum("mi,mi->m", e1a, R[:, 1])
    n = np.hypot(c, s)
    n[n == 0.0] = 1.0
    return c / n, s / n


def _girar3(a, b, t, c, s):
    cc, ss, cs = c * c, s * s, c * s
    return cc * a + ss * b + 2 * cs * t, ss * a + cc * b - 2 * cs * t, cs * (b - a) + (cc - ss) * t


def girar(out: dict, idx, R: np.ndarray, e1a: np.ndarray, t: np.ndarray) -> None:
    """Gira em out (dict de arrays, chaves de casca_tensoes.CHAVES) as linhas idx para os eixos da área e refaz a
    tensão normal das faces (t = espessuras). As faces topo/fundo ainda NÃO trocadas (inv vem depois)."""
    idx = np.asarray(idx, int)
    if not idx.size:
        return
    c, s = angulos(np.asarray(R, float), np.asarray(e1a, float))
    mexe = (np.abs(s) > TOL) | (c < 0)
    idx, c, s, t = idx[mexe], c[mexe], s[mexe], np.asarray(t, float)[mexe]
    if not idx.size:
        return
    for ch in PARES:
        novos = _girar3(*(np.asarray(out[k], float)[idx] for k in ch), c, s)
        for k, v in zip(ch, novos):
            out[k][idx] = v
    fb = 6.0 / (t * t)
    s11, s22, m11, m22 = (out[k][idx] for k in ("s11", "s22", "m11", "m22"))
    out["normal_topo"][idx] = np.maximum(np.abs(s11 + fb * m11), np.abs(s22 + fb * m22))
    out["normal_fundo"][idx] = np.maximum(np.abs(s11 - fb * m11), np.abs(s22 - fb * m22))
    out["normal_meio"][idx] = np.maximum(np.abs(s11), np.abs(s22))
    out["normal"][idx] = np.maximum(out["normal_topo"][idx], out["normal_fundo"][idx])


def girar_um(r: dict, xyz, c: dict) -> dict:
    """O mesmo giro para o resultado de um elemento (areas_elemento.tensoes, faces ainda não trocadas)."""
    if c.get("e1a") is None:
        return r
    from .areas_elemento import _local
    R = _local(np.asarray(xyz, float))[1]
    o = {k: np.array([float(v)]) for k, v in r.items()}
    girar(o, [0], R[None], np.asarray(c["e1a"], float)[None], np.array([float(c["t"])]))
    return {k: float(v[0]) for k, v in o.items()}


def girar_lote(out: dict, X: np.ndarray, cascas: list, feitos) -> None:
    """casca_tensoes: gira as cascas feitas no lote (as do laço já vêm giradas por girar_um)."""
    ids = [i for i in np.flatnonzero(feitos).tolist() if cascas[i].get("e1a") is not None]
    if not ids:
        return
    from .areas_elemento import _local
    q4 = [i for i in ids if len(cascas[i]["nos"]) == 4]
    R = np.zeros((len(ids), 3, 3))
    if len(q4) == len(ids):
        from .areas_pilha import local
        P = X[np.array([cascas[i]["nos"] for i in ids]) - 1]
        _, Rp, ok = local(np.ascontiguousarray(P))
        R[ok] = Rp[ok]                     # degenerados não saem do lote (feitos = só os ok): R nula, sem giro
    else:
        for k, i in enumerate(ids):
            R[k] = _local(X[np.asarray(cascas[i]["nos"]) - 1])[1]
    e1a = np.array([cascas[i]["e1a"] for i in ids], float)
    girar(out, ids, R, e1a, np.array([float(cascas[i]["t"]) for i in ids]))
