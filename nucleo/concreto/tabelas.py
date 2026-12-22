"""Tabelas de resultado do concreto com os nomes do SAP2000 (Display › Show Tables › Concrete Design 1 - Column
Summary Data, Concrete Design 2 - Beam Summary Data) e a das lajes; unidades kN, kN·m, mm, mm²."""
from __future__ import annotations


def separar(res: dict | None) -> tuple[dict | None, dict]:
    """(barras de aço, barras de concreto) do resultado de Projeto.verificar_aisc."""
    if not res:
        return res, {}
    conc = {f: r for f, r in res.items() if r.get("concreto")}
    aco = {f: r for f, r in res.items() if not r.get("concreto")}
    return (aco or None) if conc else res, conc


def _status(r) -> str:
    return "No Messages" if r <= 1.0 else "Overstressed"


def pilares(conc: dict):
    nm = next(iter(conc.values()), {}).get("norma", "")
    lin = []
    for f, r in sorted(conc.items()):
        d = r["detalhes"]
        if d.get("elemento") != "pilar":
            continue
        lin.append([f, r["secao"], r["combo"], r["estacao"], d["N"] / 1e3, d["M2"] / 1e6, d["M3"] / 1e6,
                    d["As"], d["rho"] * 100, d["razao_pmm"], d["razao_cortante"], r["razao"], _status(r["razao"])])
    return (f"Concrete Design 1 - Column Summary Data - {nm}",
            ["Frame", "DesignSect", "Combo", "Location (mm)", "P (kN)", "M2 (kN·m)", "M3 (kN·m)", "As (mm²)",
             "Rho (%)", "PMMRatio", "VRatio", "Ratio", "Status"], lin)


def vigas(conc: dict):
    nm = next(iter(conc.values()), {}).get("norma", "")
    lin = []
    for f, r in sorted(conc.items()):
        d = r["detalhes"]
        if d.get("elemento") != "viga":
            continue
        v = d.get("cortante") or {}
        lin.append([f, r["secao"], r["combo"], r["estacao"], d["M3"] / 1e6, d.get("As_nec_sup", 0.0),
                    d.get("As_nec_inf", 0.0), v.get("V", 0.0) / 1e3, v.get("VRd", 0.0) / 1e3, d["razao_pmm"],
                    d["razao_cortante"], r["razao"], _status(r["razao"])])
    return (f"Concrete Design 2 - Beam Summary Data - {nm}",
            ["Frame", "DesignSect", "Combo", "Location (mm)", "M3 (kN·m)", "TopAreaReq (mm²)", "BotAreaReq (mm²)",
             "V (kN)", "VRd (kN)", "FlexRatio", "VRatio", "Ratio", "Status"], lin)


def lajes(res: dict):
    lin = [[n, r["camada"], r["combo"], r["Md"] / 1e3, r["MRd"] / 1e3, r["razao"], _status(r["razao"])]
           for n, r in sorted(res.items())]
    return ("Concrete Design 3 - Slab Summary Data (Wood-Armer)",
            ["Slab", "Layer", "Combo", "Md (kN·m/m)", "MRd (kN·m/m)", "Ratio", "Status"], lin)


def todas(conc: dict, res_lajes: dict | None = None) -> list:
    out = [t for t in (pilares(conc), vigas(conc)) if t[2]] if conc else []
    if res_lajes:
        out.append(lajes(res_lajes))
    return out
