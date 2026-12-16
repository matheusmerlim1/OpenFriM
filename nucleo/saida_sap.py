"""Resultados do modelo MASTAN2 convertidos de volta para a convenção e as tabelas do SAP2000.

Eixos: MASTAN (X, Y, Z) = SAP (X, Z, −Y) → SAP U1 = dx, U2 = −dz, U3 = dy (idem rotações).
Esforços nas barras (CSI Analysis Reference, 7.22): forças positivas na face positiva no sentido dos eixos locais;
M3 > 0 comprime a face +2, M2 > 0 comprime a face +3. Eixos locais 1, 2, 3 do SAP = x', y', z' do modelo (β ajustado).
Unidades de saída: kN, kN·m, mm, rad (modelo em N, mm).
"""
from __future__ import annotations

import numpy as np


def mastan_para_sap6(v: np.ndarray) -> np.ndarray:
    return np.array([v[0], -v[2], v[1], v[3], -v[5], v[4]])


def tabela_deslocamentos(msap, mapa, res, caso: str) -> list[dict]:
    lin = []
    for j in sorted(msap.juntas):
        d = mastan_para_sap6(res.desloc[mapa["juntas"][j] - 1])
        lin.append(dict(Joint=j, OutputCase=caso, U1=d[0], U2=d[1], U3=d[2], R1=d[3], R2=d[4], R3=d[5]))
    return lin


def tabela_reacoes(msap, mapa, res, caso: str) -> list[dict]:
    lin = []
    for j in sorted(msap.restricoes):
        r = mastan_para_sap6(res.reacoes[mapa["juntas"][j] - 1])
        lin.append(dict(Joint=j, OutputCase=caso, F1=r[0] / 1e3, F2=r[1] / 1e3, F3=r[2] / 1e3,
                        M1=r[3] / 1e6, M2=r[4] / 1e6, M3=r[5] / 1e6))
    return lin


def theta_elementos(info: dict) -> list[float]:
    """Ângulo (rad) dos eixos de cada elemento da barra em relação aos eixos 2, 3 do SAP2000: um número para a barra
    toda ou uma lista, um por elemento (abraçadeira que gira, nucleo.abracadeira_giro)."""
    th = info.get("theta", 0.0) or 0.0
    return [float(t) for t in th] if isinstance(th, (list, tuple)) else [float(th)] * len(info["elementos"])


def tabela_esforcos(msap, mapa, res, caso: str) -> list[dict]:
    lin = []
    for f in sorted(msap.barras):
        info = mapa["barras"][f]
        est = info["estacoes"]
        ths = theta_elementos(info)
        for k, e in enumerate(info["elementos"]):
            F = np.array(res.esforcos[e - 1], float)
            th = ths[k]
            c, sn = np.cos(th), np.sin(th)
            if th:                                 # eixos principais do elemento → eixos 2, 3 do SAP2000
                for a, b in ((1, 2), (4, 5), (7, 8), (10, 11)):
                    F[a], F[b] = c * F[a] - sn * F[b], sn * F[a] + c * F[b]
            pontos = [(est[k], -F[0], -F[1], -F[2], -F[3], F[4], -F[5])]
            if k == len(info["elementos"]) - 1 or True:
                pontos.append((est[k + 1], F[6], F[7], F[8], F[9], -F[10], F[11]))
            for x, P, V2, V3, T, M2, M3 in pontos:
                if lin and lin[-1]["Frame"] == f and abs(lin[-1]["Station"] - x) < 1e-6:
                    continue          # estação interna repetida (mesmo valor dos dois lados, salvo carga concentrada)
                lin.append(dict(Frame=f, Station=x, OutputCase=caso, P=P / 1e3, V2=V2 / 1e3, V3=V3 / 1e3,
                                T=T / 1e6, M2=M2 / 1e6, M3=M3 / 1e6))
    return lin


def envoltoria_barras(linhas: list[dict]) -> dict:
    """Máximos absolutos por barra e caso: {(frame, caso): {P, V2, V3, T, M2, M3}}."""
    env = {}
    for r in linhas:
        k = (r["Frame"], r["OutputCase"])
        e = env.setdefault(k, {c: 0.0 for c in ("P", "V2", "V3", "T", "M2", "M3")})
        for c in e:
            if abs(r[c]) > abs(e[c]):
                e[c] = r[c]
    return env
