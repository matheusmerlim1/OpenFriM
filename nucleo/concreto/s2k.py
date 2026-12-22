"""Concreto no .$2k, com as tabelas e os campos do SAP2000 (v26):

- MATERIAL PROPERTIES 01 - GENERAL (Type = Steel | Concrete | Rebar | Other), 02 - BASIC MECHANICAL PROPERTIES,
  03A - STEEL DATA (aço de perfil), 03B - CONCRETE DATA (Fc, eFc…) e 03E - REBAR DATA (Fy, Fu, EffFy, EffFu);
- REBAR SIZES (RebarID "16d", Area, Diameter) das bitolas usadas;
- FRAME SECTION PROPERTIES 02 - CONCRETE COLUMN (RebarMatL, RebarMatC, ReinfConfig, LatReinf, Cover, NumBars3Dir,
  NumBars2Dir, NumBarsCirc, BarSizeL, BarSizeC, SpacingC, NumCBars2, NumCBars3, ReinfType Design/Check) e
  03 - CONCRETE BEAM (TopCover e BotCover até o centro das barras, TopLeftArea/TopRghtArea/BotLeftArea/BotRghtArea);
- o arranjo completo (camadas, bitolas misturadas, barras a mais/a menos, zonas de estribo) vai também em
  s["Concreto"] na tabela própria OPENSEES INTERFACE - SECOES (JSON, constantes.GEOMETRIA) e as lajes em
  OPENSEES INTERFACE - LAJES — nada se perde ao reabrir; um .$2k só do SAP2000 é lido pelas tabelas 02/03."""
from __future__ import annotations

import json
import math

from . import armadura as AR
from .secoes import e_concreto

T_LAJES = "OPENSEES INTERFACE - LAJES"


def _tipo(d: dict) -> str:
    t = d.get("tipo")
    if t in ("Concrete", "Rebar"):
        return t
    return "Steel" if "Fy" in d else "Other"


def tabelas_materiais(m, L) -> list:
    """Tabelas de material (L = _linha do exportador)."""
    ms = m.materiais.items()
    return [
        ("MATERIAL PROPERTIES 01 - GENERAL", [L(Material=k, Type=_tipo(d), SymType="Isotropic") for k, d in ms]),
        ("MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES",
         [L(Material=k, UnitWeight=d.get("gama", 0.0), UnitMass=d.get("massa", d.get("gama", 0.0) / 9806.65), E1=d["E"],
            G12=d["E"] / (2 * (1 + d["nu"])), U12=d["nu"], A1=1.0e-5 if _tipo(d) == "Concrete" else 1.17e-5)
          for k, d in ms]),
        ("MATERIAL PROPERTIES 03A - STEEL DATA",
         [L(Material=k, Fy=d["Fy"], Fu=d["Fu"], EffFy=1.1 * d["Fy"], EffFu=1.1 * d["Fu"])
          for k, d in ms if _tipo(d) == "Steel"]),
        ("MATERIAL PROPERTIES 03B - CONCRETE DATA",
         [L(Material=k, Fc=float(d["fck"]), eFc=float(d["fck"]), LtWtConc=False, SSCurveOpt="Mander",
            SSHysType="Takeda", SFc=0.002, SCap=0.005, FinalSlope=-0.1, FAngle=0.0, DAngle=0.0)
          for k, d in ms if _tipo(d) == "Concrete"]),
        ("MATERIAL PROPERTIES 03E - REBAR DATA",
         [L(Material=k, Fy=d["Fy"], Fu=d["Fu"], EffFy=1.1 * d["Fy"], EffFu=1.1 * d["Fu"], SSCurveOpt="Simple",
            SSHysType="Kinematic", SHard=0.01, SCap=0.09, FinalSlope=-0.1, UseCTDef=False)
          for k, d in ms if _tipo(d) == "Rebar"])]


def rebar_id(d: float) -> str:
    return f"{float(d):g}d"


def _bitola(txt, tamanhos: dict) -> float:
    t = str(txt or "").strip()
    if t in tamanhos:
        return tamanhos[t]
    try:
        return float(t.rstrip("dD").lstrip("#Ø"))
    except ValueError:
        return 16.0


def tabelas_secoes(m, L) -> list:
    col, vig, usadas = [], [], set()
    for nm, s in m.secoes.items():
        if not e_concreto(s):
            continue
        c = s["Concreto"]
        e = c.get("estribo") or {}
        forma, h = s.get("Shape"), float(s["t3"])
        b = float(s.get("t2") or h)
        bs = AR.barras(c, forma, b, h)
        usadas |= {d for *_, d in bs} | {float(e.get("d", 6.3))}
        if c.get("elemento") == "pilar":
            p = c.get("pilar") or {}
            col.append(L(SectionName=nm, RebarMatL=c.get("aco_long", "CA-50"), RebarMatC=c.get("aco_estribo", "CA-50"),
                         ReinfConfig="Circular" if forma == "Circle" else "Rectangular",
                         LatReinf="Spiral" if e.get("tipo") == "Spiral" else "Ties",
                         Cover=float((c.get("cobrimento") or {}).get("lat", 30)), NumBars3Dir=int(p.get("n_b", 2)),
                         NumBars2Dir=int(p.get("n_h", 2)), NumBarsCirc=int(p.get("n_circ", 6)),
                         BarSizeL=rebar_id(p.get("d_face", 12.5)), BarSizeC=rebar_id(e.get("d", 6.3)),
                         SpacingC=float(e.get("s", 150)), NumCBars2=int(e.get("ramos2", 2)),
                         NumCBars3=int(e.get("ramos3", 2)), ReinfType=c.get("modo", "Check")))
        else:
            sup = [q for q in bs if q[0] > 0]
            inf = [q for q in bs if q[0] <= 0]
            dsup = h / 2 - (sum(AR.area(d) * y for y, _, d in sup) / AR.area_aco(sup)) if sup else 50.0
            dinf = h / 2 + (sum(AR.area(d) * y for y, _, d in inf) / AR.area_aco(inf)) if inf else 50.0
            vig.append(L(SectionName=nm, RebarMatL=c.get("aco_long", "CA-50"), RebarMatC=c.get("aco_estribo", "CA-50"),
                         TopCover=float(dsup), BotCover=float(dinf), TopLeftArea=AR.area_aco(sup),
                         TopRghtArea=AR.area_aco(sup), BotLeftArea=AR.area_aco(inf), BotRghtArea=AR.area_aco(inf)))
    tam = [L(RebarID=rebar_id(d), Area=AR.area(d), Diameter=float(d)) for d in sorted(usadas)]
    lajes = [L(Chapa=c["nome"], Dados=c["laje"]) for c in (getattr(m, "esboco", None) or {}).get("chapas", [])
             if c.get("laje")]
    return [("REBAR SIZES", tam), ("FRAME SECTION PROPERTIES 02 - CONCRETE COLUMN", col),
            ("FRAME SECTION PROPERTIES 03 - CONCRETE BEAM", vig), (T_LAJES, lajes)]


def _agregado(d: dict) -> None:
    """αE e Eci de volta (o .$2k só guarda E1 = Ecs): αE = E/Ecs(αE = 1), na classe de agregado mais próxima."""
    from .materiais import AGREGADOS, eci, ecs
    fck, E = d["fck"], float(d.get("E") or 0.0)
    if not (20 <= fck <= 90 and E > 0):
        return
    a = E / ecs(fck, 1.0)
    perto = min(AGREGADOS.values(), key=lambda v: abs(v - a))
    d.setdefault("alfaE", perto if abs(perto - a) <= 0.01 * perto else round(a, 4))
    d.setdefault("Eci", eci(fck, d["alfaE"]))


def ler(m, T: dict, tensao: float) -> None:
    """Depois de ler o modelo: tipo dos materiais, concreto/armadura, seções do SAP2000 sem a tabela própria e as
    lajes."""
    for r in T.get("MATERIAL PROPERTIES 01 - GENERAL", []):
        d = m.materiais.get(r.get("Material"))
        if d is not None and str(r.get("Type")) in ("Concrete", "Rebar"):
            d["tipo"] = str(r["Type"])
    for r in T.get("MATERIAL PROPERTIES 03B - CONCRETE DATA", []):
        d = m.materiais.get(r.get("Material"))
        if d is not None:
            d.update(tipo="Concrete", fck=float(r["Fc"]) * tensao)
            _agregado(d)
    for r in T.get("MATERIAL PROPERTIES 03E - REBAR DATA", []):
        d = m.materiais.get(r.get("Material"))
        if d is not None:
            d.update(tipo="Rebar", Fy=float(r["Fy"]) * tensao, Fu=float(r.get("Fu", r["Fy"])) * tensao)
    tam = {str(r["RebarID"]): float(r["Diameter"]) for r in T.get("REBAR SIZES", []) if "Diameter" in r}
    for r in T.get("FRAME SECTION PROPERTIES 02 - CONCRETE COLUMN", []):
        s = m.secoes.get(r.get("SectionName"))
        if s is None or e_concreto(s):
            continue
        c = AR.padrao("pilar")
        d = _bitola(r.get("BarSizeL"), tam)
        cob = float(r.get("Cover", 30))
        c.update(aco_long=str(r.get("RebarMatL", "CA-50")), aco_estribo=str(r.get("RebarMatC", "CA-50")),
                 modo=str(r.get("ReinfType", "Check")), cobrimento={"sup": cob, "inf": cob, "lat": cob})
        c["pilar"] = {"n_b": int(r.get("NumBars3Dir", 2)), "n_h": int(r.get("NumBars2Dir", 2)), "d_canto": d,
                      "d_face": d, "n_circ": int(r.get("NumBarsCirc", 6))}
        c["estribo"].update(d=_bitola(r.get("BarSizeC"), tam), s=float(r.get("SpacingC", 150)),
                            ramos2=int(r.get("NumCBars2", 2)), ramos3=int(r.get("NumCBars3", 2)),
                            tipo="Spiral" if str(r.get("LatReinf")) == "Spiral" else "Ties")
        s["Concreto"] = c
    for r in T.get("FRAME SECTION PROPERTIES 03 - CONCRETE BEAM", []):
        s = m.secoes.get(r.get("SectionName"))
        if s is None or e_concreto(s):
            continue
        c = AR.padrao("viga")
        cams = []
        for face, k in (("sup", "TopLeftArea"), ("inf", "BotLeftArea")):
            A = float(r.get(k, 0) or 0)
            if A > 0:
                cams.append({"face": face, "barras": [[max(2, math.ceil(A / AR.area(16.0))), 16.0]]})
        c["camadas"] = cams or c["camadas"]
        top = float(r.get("TopCover", 50))
        c["cobrimento"] = {"sup": max(top - 14.3, 10.0), "inf": max(float(r.get("BotCover", 50)) - 14.3, 10.0),
                           "lat": 30.0}
        s["Concreto"] = c
    lajes = {str(r["Chapa"]): r["Dados"] for r in T.get(T_LAJES, [])}
    for c in (getattr(m, "esboco", None) or {}).get("chapas", []):
        if c["nome"] in lajes:
            d = lajes[c["nome"]]
            c["laje"] = json.loads(d) if isinstance(d, str) else d
