"""Solda chumbador–membro no ressalto de concreto (21/dez, pedido "nada de verificar à parte no memorial"): na ligação
"ressalto" (nucleo/chumbadores_geom) cada chumbador é soldado na parede da barra do apoio (em geral um tubo) por
filetes ao longo da linha de contato — em geral 2 filetes, um de cada lado da barra, de comprimento Lw. A solda leva
a força do chumbador para o membro. Unidades SI: N, mm, MPa.

Dados (campos do chumbador; só valem no ressalto): perna b (solda_b, padrão 5 mm), comprimento Lw de cada filete
(solda_lw, padrão 100 mm — ≥ 4·d até M24/Ø25, digitável), eletrodo (solda_eletrodo: E60 fw = 415 MPa, E70 fw = 485 MPa
(padrão)) e nº de filetes por chumbador (solda_linhas, padrão 2).

Solicitação de cálculo de cada chumbador: a resultante √(T² + V²) da tração T e do corte V do chumbador (as mesmas de
nucleo/chumbadores_aci.forcas, já com o fator das reações); vale o mais carregado. Carga admissível do fabricante
(reações de serviço × 1,0): × 1,6 (D.FATOR_SERVICO) para ir ao valor de cálculo, salvo fator digitado.

Resistência de UM filete (a menor das duas), pela norma do modelo (campo "norma_solda", posto por
nucleo/chumbadores.resultados; sem modelo = NBR 8800):
- NBR 8800:2008 6.2.5 (Tabela 8): metal da solda Fw,Rd = 0,60·fw·Aw/γw2, Aw = 0,707·b·Lw (garganta efetiva),
  γw2 = 1,35; metal-base da barra ao cisalhamento Fw,Rd = 0,60·fy·AMB/γa1, AMB = b·Lw, γa1 = 1,10;
- AISC 360-16 J2.4 (normas AISC/API/DNV do modelo): φRn = 0,75·0,60·FEXX·Awe, Awe = 0,707·b·Lw; metal-base
  φRn = 1,00·0,60·Fy·ABM (J4.2, escoamento por cisalhamento), ABM = b·Lw.
fy da barra: o do material (ASTM A307, sem fy na especificação: 0,6·futa = 248 MPa); produto de catálogo (aço da
haste não informado): 240 MPa (classe 4.6, o menor dos chumbadores), a favor da segurança."""
from __future__ import annotations

import math

from nucleo import chumbadores_dados as D

ELETRODOS = {"E60": ("E60XX (fw = 415 MPa)", 415.0), "E70": ("E70XX (fw = 485 MPa)", 485.0)}
PADRAO = {"solda_b": 5.0, "solda_lw": 100.0, "solda_eletrodo": "E70", "solda_linhas": 2}
NBR, AISC = "NBR 8800", "AISC 360"
GAMA_W2, GAMA_A1 = 1.35, 1.10
PHI_W, PHI_MB = 0.75, 1.00
FY_PRODUTO = 240.0
ROTULOS = {NBR: "solda barra–membro (NBR 8800 6.2.5)", AISC: "solda barra–membro (AISC 360 J2.4)"}


def norma(m) -> str:
    """NBR 8800 se a norma de verificação do modelo é NBR; AISC 360 nas demais (AISC, API, DNV)."""
    from nucleo.normas import norma_do_modelo
    return NBR if norma_do_modelo(m).startswith("NBR") else AISC


def normalizar(c: dict) -> None:
    """Confere e completa os dados da solda (no lugar)."""
    for k, v in PADRAO.items():
        if c.get(k) in (None, ""):
            c[k] = v
    if c["solda_eletrodo"] not in ELETRODOS:
        raise ValueError(f"eletrodo desconhecido: {c['solda_eletrodo']} (use {', '.join(ELETRODOS)})")
    c["solda_b"], c["solda_lw"] = float(c["solda_b"]), float(c["solda_lw"])
    c["solda_linhas"] = int(c["solda_linhas"])
    if c["solda_b"] <= 0 or c["solda_lw"] <= 0 or not 1 <= c["solda_linhas"] <= 4:
        raise ValueError("solda: perna e comprimento maiores que zero; de 1 a 4 filetes por chumbador")


def fy_barra(ch: dict) -> float:
    """fy (MPa) do aço da barra do chumbador (metal-base da solda)."""
    if ch.get("produto") not in (None, D.TODOS):
        return FY_PRODUTO
    _, fya, futa, _ = D.material(ch["material"])
    return fya if fya else 0.6 * futa


def resistencia_filete(ch: dict) -> tuple[float, float]:
    """(metal da solda, metal-base da barra) — resistência de cálculo (N) de UM filete."""
    b, lw = float(ch["solda_b"]), float(ch["solda_lw"])
    fw = ELETRODOS[ch["solda_eletrodo"]][1]
    aw, amb = 0.707 * b * lw, b * lw
    if ch.get("norma_solda") == AISC:
        return PHI_W * 0.60 * fw * aw, PHI_MB * 0.60 * fy_barra(ch) * amb
    return 0.60 * fw * aw / GAMA_W2, 0.60 * fy_barra(ch) * amb / GAMA_A1


def resistencia(ch: dict) -> float:
    """Resistência de cálculo (N) da solda de UM chumbador: nº de filetes × o menor de solda e metal-base."""
    return int(ch["solda_linhas"]) * min(resistencia_filete(ch))


def escala(ch: dict) -> float:
    """Fator que leva as forças do chumbador ao valor de cálculo: 1,6 na carga admissível do fabricante (reações de
    serviço × 1,0) sem fator digitado; 1,0 nos demais (as forças já são de cálculo)."""
    from nucleo import chumbadores_catalogo as K
    return D.FATOR_SERVICO if K.admissivel(ch.get("produto")) and not ch.get("fator") else 1.0


def razao(ch: dict, f: dict) -> float | None:
    """√(T² + V²) do chumbador mais carregado ÷ resistência da solda; None fora do ressalto e da laje."""
    if ch.get("ligacao") not in ("ressalto", "laje"):
        return None
    s = max((math.hypot(float(t), float(v)) for t, v in zip(f["T"], f["V"])), default=0.0)
    return s * escala(ch) / resistencia(ch)


def rotulo(ch: dict) -> str:
    return ROTULOS[AISC if ch.get("norma_solda") == AISC else NBR]


def nota(ch: dict) -> str:
    """Texto da solda para o memorial (ressalto e laje)."""
    b, lw = (f"{float(ch[k]):g}".replace(".", ",") for k in ("solda_b", "solda_lw"))
    el, fw = ch["solda_eletrodo"], ELETRODOS[ch["solda_eletrodo"]][1]
    nl = int(ch["solda_linhas"])
    dados = (f"Solda barra–membro: {nl} filete{'s' if nl > 1 else ''} de perna {b} mm × {lw} mm por chumbador, "
             f"eletrodo {el}XX (fw = {fw:g} MPa); solicitação = √(T² + V²) do chumbador mais carregado")
    if ch.get("norma_solda") == AISC:
        return (f"{dados}; AISC 360-16 J2.4: φRn = 0,75·0,60·FEXX·Awe (Awe = 0,707·b·Lw), limitada pelo metal-base "
                "da barra 1,00·0,60·Fy·b·Lw (J4.2).")
    return (f"{dados}; NBR 8800:2008 6.2.5: Fw,Rd = 0,60·fw·Aw/γw2 (Aw = 0,707·b·Lw, γw2 = 1,35), limitada pelo "
            "metal-base da barra 0,60·fy·b·Lw/γa1 (γa1 = 1,10).")
