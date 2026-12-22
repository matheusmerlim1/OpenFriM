"""Detalhes da verificação de uma barra de concreto (janela "Detalhes da verificação", como o Concrete Design
Details do SAP2000): as duas parcelas que governam — flexão composta oblíqua N–M2–M3 (razão radial no diagrama de
interação) e cortante —, os esforços de cálculo, a armadura (As, ρ, d), o As necessário da viga e os avisos."""
from __future__ import annotations

KN, KNM = 1e3, 1e6


def e_concreto(r: dict | None) -> bool:
    return bool(((r or {}).get("detalhes") or {}).get("concreto"))


def parcelas(r: dict) -> dict:
    """Mesmo formato de nucleo.detalhes_verificacao (equacao, formula, termos, total, entradas, notas)."""
    d = r.get("detalhes") or {}
    v = d.get("cortante") or {}
    termos = [{"nome": "Flexão composta N–M2–M3", "expr": "S/SRd (radial)", "valor": float(d.get("razao_pmm", 0))},
              {"nome": f"Cortante {v.get('eixo', 'V2')}", "expr": "VSd/VRd",
               "valor": float(d.get("razao_cortante", 0))}]
    ent = [("γf aplicado aos esforços", d.get("gama_f", 1.0), ""), ("NSd (+ compressão)", d.get("N", 0) / KN, "kN"),
           ("M2Sd", d.get("M2", 0) / KNM, "kN·m"), ("M3Sd", d.get("M3", 0) / KNM, "kN·m"),
           ("As (barras reais)", d.get("As", 0), "mm²"), ("ρ = As/Ac", 100 * d.get("rho", 0), "%"),
           ("d (altura útil)", d.get("d", 0), "mm")]
    if v:
        ent += [("VSd", v.get("V", 0) / KN, "kN"), ("VRd2 / VRd,max", v.get("VRd_max", 0) / KN, "kN"),
                ("VRd = Vc + Vs", v.get("VRd", 0) / KN, "kN"), ("Espaçamento dos estribos", v.get("s", 0), "mm")]
    for k, rot in (("As_nec_inf", "As necessária embaixo"), ("As_nec_sup", "As necessária em cima")):
        if k in d:
            ent.append((rot, d[k], "mm²"))
    notas = [f"Armadura: {d.get('legenda', '')}"] + ([d["nota"]] if d.get("nota") else [])
    notas += [f"{a.get('item', '')}: {a['texto']}" for a in d.get("avisos") or [] if a.get("nivel") != "ok"]
    return {"equacao": str(r.get("eq", "")), "formula": "maior entre N–M2–M3 e cortante ≤ 1,0", "termos": termos,
            "total": float(r.get("razao", 0)), "entradas": ent, "notas": notas}
