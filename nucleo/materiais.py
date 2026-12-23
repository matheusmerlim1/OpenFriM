"""Biblioteca de materiais (como o diálogo Material do SOLIDWORKS): biblioteca › classe › material.

- "OpenFriM — aços estruturais": lista própria com os valores mínimos das normas (Fy, Fu em MPa); E = 200 GPa,
  ν = 0,3 e γ = 76,97 kN/m³ (o do SAP2000) para aço carbono. Os que têm nome do SAP2000 (A36, A572Gr50, A992Fy50,
  A53GrB, A500GrB) usam os valores do próprio SAP (MATERIAIS_PADRAO: Fy = 36 ksi = 248,2 MPa…) — o SAP é a
  referência. Nomes no modelo sem espaço (SAP2000).
- Bibliotecas do SOLIDWORKS instalado (*.sldmat, XML UTF-16): lidas na hora, nesta máquina. Não são copiadas para o
  repositório (são do SOLIDWORKS); quem não tem o SOLIDWORKS vê só a lista própria.

Unidades no modelo: N, mm → E, Fy, Fu em MPa; gama em N/mm³."""
from __future__ import annotations

import glob
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from functools import lru_cache

from nucleo.edicao.constantes import GAMA_SAP, MATERIAIS_PADRAO

G = 9.80665
GAMA_ACO = GAMA_SAP                      # N/mm³ (76,9729 kN/m³ = 7 849 kg/m³ × g, o do SAP2000)
PROPRIA = "OpenFriM — aços estruturais"


@dataclass
class Material:
    nome: str                     # nome como aparece na biblioteca
    classe: str                   # Aço carbono, Aço inox, Alumínio…
    biblioteca: str
    E: float | None               # MPa
    nu: float | None
    gama: float | None            # N/mm³
    Fy: float | None              # MPa
    Fu: float | None              # MPa
    norma: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def nome_modelo(self) -> str:
        """Nome para o modelo/SAP2000: sem espaços nem símbolos (ASTM A572 Gr 50 → A572Gr50)."""
        return self.extra.get("sap") or nome_modelo(self.nome)

    @property
    def estrutural(self) -> bool:
        return all(v is not None and v > 0 for v in (self.E, self.Fy, self.Fu)) and self.nu is not None

    def props(self) -> dict:
        """Dicionário do material no modelo (mesmo formato de MATERIAIS_PADRAO)."""
        d = dict(E=float(self.E), nu=float(self.nu), gama=float(self.gama or 0.0), Fy=float(self.Fy),
                 Fu=float(self.Fu))
        d["origem"] = f"{self.biblioteca} › {self.classe} › {self.nome}"
        return d


def nome_modelo(nome: str) -> str:
    s = re.sub(r"^(ASTM|ABNT NBR \d+|ABNT|EN 10025-\d|EN)\s+", "", nome.strip())
    s = re.sub(r"\bGrau\b|\bGrade\b", "Gr", s)
    s = re.sub(r"[^A-Za-z0-9_.\-]+", "", s)
    return s[:40] or "MAT"


def _aco(nome, Fy, Fu, norma, sap=None, classe="Aço carbono", E=200000.0, nu=0.3, gama=GAMA_ACO):
    ex = {"sap": sap} if sap else {}
    if sap in MATERIAIS_PADRAO:                       # material do SAP2000: os valores do SAP (referência)
        d = MATERIAIS_PADRAO[sap]
        E, nu, gama, Fy, Fu = d["E"], d["nu"], d["gama"], d["Fy"], d["Fu"]
    return Material(nome, classe, PROPRIA, E, nu, gama, Fy, Fu, norma, ex)


# valores mínimos especificados (MPa)
PROPRIOS = [
    _aco("ASTM A36", 250, 400, "ASTM A36", sap="A36"),
    _aco("ASTM A572 Gr 42", 290, 415, "ASTM A572"),
    _aco("ASTM A572 Gr 50", 345, 450, "ASTM A572", sap="A572Gr50"),
    _aco("ASTM A572 Gr 55", 380, 485, "ASTM A572"),
    _aco("ASTM A572 Gr 60", 415, 520, "ASTM A572"),
    _aco("ASTM A572 Gr 65", 450, 550, "ASTM A572"),
    _aco("ASTM A992", 345, 450, "ASTM A992", sap="A992Fy50"),
    _aco("ASTM A588 Gr A", 345, 485, "ASTM A588"),
    _aco("ASTM A529 Gr 50", 345, 450, "ASTM A529"),
    _aco("ASTM A913 Gr 50", 345, 450, "ASTM A913"),
    _aco("ASTM A283 Gr C", 205, 380, "ASTM A283"),
    _aco("ASTM A516 Gr 70", 260, 485, "ASTM A516"),
    _aco("ASTM A500 Gr B (redondo)", 290, 400, "ASTM A500", sap="A500GrB"),
    _aco("ASTM A500 Gr B (retangular)", 315, 400, "ASTM A500", sap="A500GrB-Ret"),
    _aco("ASTM A500 Gr C (redondo)", 315, 425, "ASTM A500", sap="A500GrC"),
    _aco("ASTM A500 Gr C (retangular)", 345, 425, "ASTM A500", sap="A500GrC-Ret"),
    _aco("ASTM A1085 Gr A", 345, 450, "ASTM A1085"),
    _aco("ASTM A53 Gr B", 240, 415, "ASTM A53", sap="A53GrB"),
    _aco("ASTM A106 Gr B", 240, 415, "ASTM A106", sap="A106GrB"),
    _aco("ABNT NBR 7007 MR250", 250, 400, "ABNT NBR 7007", sap="MR250"),
    _aco("ABNT NBR 7007 AR350", 350, 450, "ABNT NBR 7007", sap="AR350"),
    _aco("ABNT NBR 7007 AR350-COR", 350, 485, "ABNT NBR 7007", sap="AR350COR"),
    _aco("ABNT NBR 7007 AR415", 415, 520, "ABNT NBR 7007", sap="AR415"),
    _aco("EN 10025-2 S235", 235, 360, "EN 10025-2 (t ≤ 16 mm)", sap="S235"),
    _aco("EN 10025-2 S275", 275, 410, "EN 10025-2 (t ≤ 16 mm)", sap="S275"),
    _aco("EN 10025-2 S355", 355, 470, "EN 10025-2 (t ≤ 16 mm)", sap="S355"),
    _aco("ASTM A240 304", 205, 515, "ASTM A240", sap="SS304", classe="Aço inoxidável", E=193000.0, gama=7.85e-5),
    _aco("ASTM A240 304L", 170, 485, "ASTM A240", sap="SS304L", classe="Aço inoxidável", E=193000.0, gama=7.85e-5),
    _aco("ASTM A240 316", 205, 515, "ASTM A240", sap="SS316", classe="Aço inoxidável", E=193000.0, gama=7.85e-5),
    _aco("ASTM A240 316L", 170, 485, "ASTM A240", sap="SS316L", classe="Aço inoxidável", E=193000.0, gama=7.85e-5),
]


# ---------------------------------------------------------------- SOLIDWORKS (*.sldmat)

PASTAS_SW = [r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\lang\*\sldmaterials"]


def arquivos_sldmat() -> list[str]:
    extra = os.environ.get("OPENFRIM_SLDMAT")              # pasta alternativa (testes, outra instalação)
    pastas = ([extra] if extra else []) + PASTAS_SW
    out = []
    for p in pastas:
        out += sorted(glob.glob(os.path.join(p, "*.sldmat")))
    vistos, unicos = set(), []
    for a in out:                                          # mesma biblioteca em vários idiomas: fica a 1ª
        k = os.path.basename(a).lower()
        if k not in vistos:
            vistos.add(k)
            unicos.append(a)
    return unicos


def _num(props, chave):
    el = props.find(chave) if props is not None else None
    try:
        return float(el.get("value")) if el is not None else None
    except (TypeError, ValueError):
        return None


def ler_sldmat(caminho: str) -> list[Material]:
    """Materiais de um arquivo .sldmat (SI: Pa, kg/m³) → Material em MPa e N/mm³."""
    nome_bib = "SOLIDWORKS — " + os.path.splitext(os.path.basename(caminho))[0]
    raiz = ET.parse(caminho).getroot()
    out = []
    for cl in raiz.iter("classification"):
        for mt in cl.findall("material"):
            pr = mt.find("physicalproperties")
            ex, nu, dens = _num(pr, "EX"), _num(pr, "NUXY"), _num(pr, "DENS")
            fy, fu = _num(pr, "SIGYLD"), _num(pr, "SIGXT")
            out.append(Material(
                mt.get("name", "?"), cl.get("name", "?"), nome_bib,
                ex / 1e6 if ex else None, nu, dens * G / 1e9 if dens else None,
                fy / 1e6 if fy else None, fu / 1e6 if fu else None, mt.get("description", "") or ""))
    return out


@lru_cache(maxsize=1)
def bibliotecas() -> dict[str, list[Material]]:
    """{biblioteca: [materiais]} — a própria primeiro, depois as do SOLIDWORKS desta máquina (se houver)."""
    out = {PROPRIA: list(PROPRIOS)}
    for a in arquivos_sldmat():
        try:
            mats = ler_sldmat(a)
        except (ET.ParseError, OSError):
            continue
        if mats:
            out[mats[0].biblioteca] = mats
    return out


def procurar(nome_modelo_: str) -> Material | None:
    """Material da biblioteca pelo nome usado no modelo (A36, A572Gr50…)."""
    for mats in bibliotecas().values():
        for mt in mats:
            if mt.nome_modelo == nome_modelo_:
                return mt
    return None
