"""Eixos locais AVANÇADOS de barra do SAP2000 (FRAME LOCAL AXES ASSIGNMENTS 2 - ADVANCED) — caça erros-42.

Antes: aviso "eixos locais avançados de barra ignorados (só o ângulo foi lido)" — a barra ficava com os eixos padrão
e V2/M2 ↔ V3/M3 (e as verificações) trocados ou girados. Medido no SAP2000 26 (testes/bateria_sap_erros42_eixos,
FrameObj.GetTransformationMatrix de 8 balanços):
- o plano 1-2 (LocalPlane = 12) ou 1-3 (13) contém o eixo 1 e o vetor de referência V; o eixo 2 (ou 3) é a parte de
  V perpendicular ao eixo 1, no sentido de V; o outro fecha o triedro (3 = 1 × 2; 2 = 3 × 1);
- V (PlOption1): "Coord Dir" = CoordDir1 (±X, ±Y, ±Z do sistema PlCoordSys) ou, se ela é paralela ao eixo 1,
  CoordDir2; "Two Joints" = do nó PlVecJt1 ao PlVecJt2; "User Vector" = (PlVecX, PlVecY, PlVecZ);
- o Angle da tabela 1 gira DEPOIS em torno do eixo 1 (barra 4: plano 12 com +Z e 30°).
Aqui vira o ângulo equivalente em b["ang"] (o resto do programa só conhece o ângulo); gravado de volta como Angle
(mesmos eixos, sem a definição avançada)."""
from __future__ import annotations

import math

import numpy as np

from nucleo.sap.constantes import eixo2_padrao

PARALELO = 1e-3                                    # seno abaixo do qual V é paralelo ao eixo 1
DIRECOES = {"X": (1.0, 0, 0), "Y": (0, 1.0, 0), "Z": (0, 0, 1.0)}


def _direcao(txt, sistema) -> np.ndarray | None:
    t = str(txt or "").strip().upper()
    sinal = -1.0 if t.startswith("-") else 1.0
    t = t.lstrip("+-")
    if t not in DIRECOES:
        return None
    return sinal * (sistema @ np.array(DIRECOES[t]))


def _sistema(sistemas: dict, nome) -> np.ndarray | None:
    """Matriz (colunas = eixos X, Y, Z) do sistema de coordenadas (nucleo/sistemas_coord.ler); None se não existe."""
    nome = str(nome or "GLOBAL").upper()
    return np.eye(3) if nome == "GLOBAL" else sistemas.get(nome)


def vetor(sistemas: dict, r: dict, x1: np.ndarray, rj, juntas: dict) -> np.ndarray | None:
    """Vetor de referência V da linha da tabela (None = não dá para montar: fica o eixo padrão)."""
    op = str(r.get("PlOption1", "Coord Dir"))
    if op == "Two Joints":
        try:
            return juntas[rj(r["PlVecJt2"])] - juntas[rj(r["PlVecJt1"])]
        except (KeyError, ValueError):
            return None
    S = _sistema(sistemas, r.get("PlCoordSys"))
    if S is None:
        return None
    if op == "User Vector":
        return S @ np.array([float(r.get(k, 0.0) or 0.0) for k in ("PlVecX", "PlVecY", "PlVecZ")])
    for k in ("CoordDir1", "CoordDir2"):
        v = _direcao(r.get(k), S)
        if v is not None and np.linalg.norm(np.cross(v, x1)) > PARALELO:
            return v
    return None


def angulo(x1: np.ndarray, plano: int, V: np.ndarray) -> float | None:
    """Ângulo (graus) em torno de 1 do eixo 2 padrão até o eixo 2 dado pelo plano e V."""
    p = V - float(V @ x1) * x1
    if np.linalg.norm(p) <= PARALELO * np.linalg.norm(V):
        return None
    p /= np.linalg.norm(p)
    e2 = np.cross(p, x1) if plano == 13 else p                   # plano 13: p é o eixo 3; 2 = 3 × 1
    d2 = eixo2_padrao(x1)
    d3 = np.cross(x1, d2)
    return math.degrees(math.atan2(float(e2 @ d3), float(e2 @ d2)))


def ler(T: dict, barras: dict, juntas: dict, rf, rj, aviso) -> None:
    """Soma o ângulo dos eixos avançados ao Angle já lido (barras com AdvanceAxes = Yes)."""
    from nucleo.sap.modelo_sap import _sim
    from nucleo.sistemas_coord import ler as _sistemas
    sistemas = _sistemas(T)
    ativas = {rf(r["Frame"]) for r in T.get("FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL", [])
              if _sim(r.get("AdvanceAxes", "No"))}
    feitas = set()
    for r in T.get("FRAME LOCAL AXES ASSIGNMENTS 2 - ADVANCED", []):
        f = rf(r["Frame"])
        if f not in ativas or f not in barras:
            continue
        b = barras[f]
        x1 = juntas[b["j"]] - juntas[b["i"]]
        x1 = x1 / np.linalg.norm(x1)
        V = vetor(sistemas, r, x1, rj, juntas)
        a = None if V is None else angulo(x1, int(float(r.get("LocalPlane", 12) or 12)), V)
        if a is None:
            continue
        b["ang"] = (b.get("ang", 0.0) or 0.0) + a
        feitas.add(f)
    if ativas - feitas:
        aviso(f"eixos locais avançados de {len(ativas - feitas)} barra(s) não lidos (vetor de referência paralelo à barra, "
              "sistema de coordenadas ou direção não reconhecidos): ficam os eixos padrão com o ângulo")
