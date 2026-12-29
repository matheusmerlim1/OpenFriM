"""Seção de concreto do modelo (Frame Section do SAP2000: Concrete Rectangular / Circular + Reinforcement): forma,
dimensões, material concreto, propriedades brutas como o SAP2000 calcula (nucleo.sap.props_sap: A, I22, I33, J,
AS2 = AS3 = 5/6·A no retângulo, 0,9·A no círculo) e a armadura em s["Concreto"] (nucleo.concreto.armadura).

Modificadores de propriedade (como o "Set Modifiers" do SAP2000; padrão 1,0): presets de seção fissurada —
NBR 6118 15.7.3 (pilar 0,8·EcIc, viga 0,4·EcIc) e ACI 318-19 6.6.3.1.1 (pilar 0,70·Ig, viga 0,35·Ig)."""
from __future__ import annotations

import copy
import math

from nucleo.sap.props_sap import props_sap

from . import armadura as AR

FISSURADA = {"Nenhum (1,0 — como o SAP2000)": {"pilar": 1.0, "viga": 1.0},
             "NBR 6118 15.7.3 (pilar 0,8 / viga 0,4)": {"pilar": 0.8, "viga": 0.4},
             "ACI 318-19 6.6.3.1.1 (pilar 0,70 / viga 0,35)": {"pilar": 0.70, "viga": 0.35}}
COR_CONCRETO = "#9e9e9e"


def e_concreto(s: dict | None) -> bool:
    return bool(s) and isinstance(s.get("Concreto"), dict)


def montar(nome: str, forma: str, b: float, h: float, material: str, conc: dict,
           fissurada: str | None = None) -> dict:
    """Seção do SAP2000 (dict) com a armadura. forma "Rectangular" (b × h) ou "Circle" (Ø = h)."""
    if forma not in ("Rectangular", "Circle"):
        raise ValueError("forma de seção de concreto: Rectangular ou Circle")
    if not h > 0 or (forma == "Rectangular" and not b > 0):
        raise ValueError("dimensões da seção de concreto têm de ser > 0")
    if forma == "Circle":
        b = h
    s = {"SectionName": nome, "Material": material, "Shape": forma, "t3": float(h), "t2": float(b)}
    s.update(props_sap(s))
    if forma == "Circle":
        s.update(S33=math.pi * h ** 3 / 32, S22=math.pi * h ** 3 / 32, Z33=h ** 3 / 6, Z22=h ** 3 / 6)
    else:
        s.update(S33=b * h * h / 6, S22=h * b * b / 6, Z33=b * h * h / 4, Z22=h * b * b / 4)
    c = copy.deepcopy(conc)
    c["fissurada"] = fissurada if fissurada in FISSURADA else next(iter(FISSURADA))
    f = FISSURADA[c["fissurada"]][c.get("elemento", "pilar")]
    if f != 1.0:
        s.update(I2Mod=f, I3Mod=f)
    s["Concreto"] = c
    return s


def criar(m, nome: str, forma: str, b: float, h: float, material: str, conc: dict,
          fissurada: str | None = None) -> str:
    """Põe a seção no modelo (substitui se já existe; as barras que a usam continuam nela) e dá a cor de concreto."""
    from .materiais import e_concreto as mat_concreto, garantir_armadura
    from nucleo.renomear import motivo_nome
    if nome not in m.secoes and motivo_nome(nome):  # erros-45: 'V 20"' salvava e reabria como 'V 20'
        raise ValueError(motivo_nome(nome))
    if not mat_concreto(m.materiais.get(material)):
        raise ValueError(f"material '{material}' não é concreto")
    for k in ("aco_long", "aco_estribo"):
        garantir_armadura(m, conc.get(k) or "CA-50")
    velha = m.secoes.get(nome)
    if velha is not None and not e_concreto(velha):
        raise ValueError(f"já existe a seção '{nome}' (de aço)")
    m.secoes[nome] = montar(nome, forma, b, h, material, conc, fissurada)
    from nucleo.cores_modelo import cores
    cores(m)["perfil"].setdefault(nome, COR_CONCRETO)
    return nome


def atribuir(m, barras, nome: str) -> list:
    """Barras passam a usar a seção (Assign › Frame Sections)."""
    if nome not in m.secoes:
        raise ValueError(f"seção '{nome}' não existe")
    feitas = []
    for f in barras:
        if f in m.barras:
            m.barras[f]["secao"] = nome
            feitas.append(f)
    return feitas


def nome_sugerido(forma: str, b: float, h: float, elemento: str, material: str) -> str:
    pre = "P" if elemento == "pilar" else "V"
    med = f"D{h:g}" if forma == "Circle" else f"{b:g}X{h:g}"
    return f"{pre}{med}-{material}"


def lista(m) -> list[str]:
    return [k for k, s in m.secoes.items() if e_concreto(s)]


def resumo(s: dict) -> str:
    """'Pilar 300 × 500 — 8Ø16 · Ø6,3 c/15' para a árvore e as tabelas."""
    c = s["Concreto"]
    h, b = float(s["t3"]), float(s["t2"])
    med = f"Ø{AR.fmt(h)}" if s.get("Shape") == "Circle" else f"{AR.fmt(b)} × {AR.fmt(h)}"
    el = "Pilar" if c.get("elemento") == "pilar" else "Viga"
    return f"{el} {med} — {AR.legenda(c, s.get('Shape', 'Rectangular'), b, h)}"
