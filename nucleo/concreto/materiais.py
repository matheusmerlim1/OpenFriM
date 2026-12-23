"""Materiais de concreto armado como no SAP2000 (Define › Materials: Concrete e Rebar), com os valores da NBR 6118:2014.

Concreto (8.2.8): Eci = αE·5 600·√fck (fck ≤ 50 MPa) ou Eci = 21 500·αE·(fck/10 + 1,25)^(1/3) (55 a 90 MPa);
Ecs = αi·Eci com αi = 0,8 + 0,2·fck/80 ≤ 1,0 — o Ecs é o módulo da análise (E1 no SAP2000). αE pelo agregado graúdo:
basalto/diabásio 1,2, granito/gnaisse 1,0, calcário 0,9, arenito 0,7. γ = 25 kN/m³ (8.2.2), ν = 0,2 (8.2.9).
Resistência à tração (8.2.5): fctm = 0,3·fck^(2/3) (≤ 50) ou 2,12·ln(1 + 0,11·fck); fctk,inf = 0,7·fctm.
Aço (8.3): CA-50 fyk = 500 MPa, CA-60 fyk = 600 MPa, Es = 210 GPa (8.3.5); fu = 1,08·fyk (CA-50) e 1,05·fyk (CA-60).

No modelo: m.materiais[nome] = {"tipo": "Concrete", "fck", "E" (= Ecs), "Eci", "alfaE", "nu", "gama"} ou
{"tipo": "Rebar", "E", "nu", "gama", "Fy", "Fu"} (unidades N, mm)."""
from __future__ import annotations

import math

AGREGADOS = {"Basalto / diabásio": 1.2, "Granito / gnaisse": 1.0, "Calcário": 0.9, "Arenito": 0.7}
CLASSES = (20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90)
ACOS = {"CA-50": (500.0, 540.0), "CA-60": (600.0, 630.0)}
ES = 210000.0
GAMA_CONCRETO = 2.5e-5                     # N/mm³ (25 kN/m³)
GAMA_ACO = 7.69729e-5                       # N/mm³ (aço da armadura: 76,97 kN/m³, o do SAP2000)
GAMA_C, GAMA_S = 1.4, 1.15                  # 12.4.1 (combinações normais)


def eci(fck: float, alfa_e: float = 1.0) -> float:
    """Módulo de elasticidade inicial (MPa), NBR 6118 8.2.8."""
    if fck <= 50:
        return alfa_e * 5600.0 * math.sqrt(fck)
    return 21500.0 * alfa_e * (fck / 10.0 + 1.25) ** (1.0 / 3.0)


def ecs(fck: float, alfa_e: float = 1.0) -> float:
    """Módulo secante (MPa): αi·Eci, αi = 0,8 + 0,2·fck/80 ≤ 1."""
    return min(0.8 + 0.2 * fck / 80.0, 1.0) * eci(fck, alfa_e)


def fctm(fck: float) -> float:
    return 0.3 * fck ** (2.0 / 3.0) if fck <= 50 else 2.12 * math.log(1 + 0.11 * fck)


def fctk_inf(fck: float) -> float:
    return 0.7 * fctm(fck)


def nome_concreto(fck: float) -> str:
    return f"C{fck:g}"


def concreto(fck: float, alfa_e: float = 1.0) -> dict:
    """Propriedades do concreto da classe fck (MPa) para m.materiais."""
    if not 20 <= fck <= 90:
        raise ValueError("fck fora da faixa da NBR 6118 (20 a 90 MPa)")
    return {"tipo": "Concrete", "fck": float(fck), "E": ecs(fck, alfa_e), "Eci": eci(fck, alfa_e),
            "alfaE": float(alfa_e), "nu": 0.2, "gama": GAMA_CONCRETO}


def armadura(nome: str = "CA-50") -> dict:
    fy, fu = ACOS[nome]
    return {"tipo": "Rebar", "E": ES, "nu": 0.3, "gama": GAMA_ACO, "Fy": fy, "Fu": fu}


def garantir_concreto(m, fck: float, alfa_e: float = 1.0, nome: str | None = None) -> str:
    """Põe (ou atualiza) o concreto no modelo; devolve o nome."""
    nome = nome or nome_concreto(fck)
    velho = m.materiais.get(nome)
    if velho is not None and not e_concreto(velho):          # não troca o aço do modelo por concreto
        raise ValueError(f"já existe o material '{nome}' (não é concreto): dê outro nome")
    m.materiais[nome] = concreto(fck, alfa_e)
    return nome


def garantir_armadura(m, nome: str = "CA-50") -> str:
    if nome not in m.materiais:
        m.materiais[nome] = armadura(nome) if nome in ACOS else armadura("CA-50")
    return nome


def e_concreto(mat: dict | None) -> bool:
    return bool(mat) and (mat.get("tipo") == "Concrete" or "fck" in mat)


def concretos(m) -> list[str]:
    return [k for k, d in m.materiais.items() if e_concreto(d)]


def armaduras(m) -> list[str]:
    return [k for k, d in m.materiais.items() if d.get("tipo") == "Rebar"]


def fck_de(m, nome: str) -> float:
    return float(m.materiais[nome].get("fck", 25.0))


def fyk_de(m, nome: str | None) -> float:
    d = m.materiais.get(nome or "") or {}
    return float(d.get("Fy") or ACOS["CA-50"][0])
