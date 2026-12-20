"""Memória de cálculo: referências (normas e bibliografia) e critérios de projeto — norma, método, fatores de
segurança/resistência com o item de cada um, origem das combinações, análise de estabilidade, materiais e os
critérios próprios do projeto (dados["criterios"]: um por linha, ex. coeficiente dinâmico, cargas adotadas) (19/dez)."""
from __future__ import annotations

from nucleo.memoria import br
from nucleo.memoria_calculo import secao_props as SP

ASCE7 = "ASCE/SEI 7-16 – Minimum Design Loads and Associated Criteria for Buildings and Other Structures"
NBR8681 = "ABNT NBR 8681 – Ações e segurança nas estruturas"
AISC89 = "AISC – Specification for Structural Steel Buildings, ASD (1989)"

# (descrição, valor, item da norma)
FATORES = {
    ("AISC 360", "ASD"): [("Tração — escoamento da seção bruta", "Ωt = 1,67", "D2(a)"),
                          ("Compressão", "Ωc = 1,67", "E1"),
                          ("Flexão", "Ωb = 1,67", "F1"),
                          ("Cortante (perfil I laminado: Ωv = 1,50, G2.1(a))", "Ωv = 1,67", "G1"),
                          ("Critério", "Ra ≤ Rn/Ω", "B3.2 (eq. B3-2)")],
    ("AISC 360", "LRFD"): [("Tração — escoamento da seção bruta", "φt = 0,90", "D2(a)"),
                           ("Compressão", "φc = 0,90", "E1"),
                           ("Flexão", "φb = 0,90", "F1"),
                           ("Cortante (perfil I laminado: φv = 1,00, G2.1(a))", "φv = 0,90", "G1"),
                           ("Critério", "Ru ≤ φ·Rn", "B3.1 (eq. B3-1)")],
    ("NBR 8800:2008", ""): [("Escoamento, flambagem e instabilidade — combinações normais", "γa1 = 1,10", "4.8.2, Tabela 3"),
                            ("Ruptura", "γa2 = 1,35", "4.8.2, Tabela 3"),
                            ("Critério", "Sd ≤ Rd", "4.8.1")],
}
COMBOS = {
    ("AISC 360", "ASD"): "Combinações de serviço (ASD) da ASCE/SEI 7-16, 2.4.1, a que a AISC 360-16 remete em B2: "
                         "D; D + L; … (cargas com fator 1,0).",
    ("AISC 360", "LRFD"): "Combinações majoradas (LRFD) da ASCE/SEI 7-16, 2.3.1, a que a AISC 360-16 remete em B2: "
                          "1,4D; 1,2D + 1,6L; …",
    ("NBR 8800:2008", ""): "Combinações últimas normais, NBR 8800:2008, 4.7.7.2.1 (NBR 8681): Fd = Σγg·FG + γq1·FQ1 + "
                           "Σγqj·ψ0j·FQj; γg e γq da Tabela 1, ψ0 da Tabela 2.",
}
ESTABILIDADE = {
    "AISC 360": "Estabilidade pelo Capítulo C da AISC 360-16 (análise direta, C2/C3): K = 1 nas resistências; a análise "
                "tem de considerar 2ª ordem, imperfeições (C2.2) e rigidez reduzida (C2.3).",
    "NBR 8800:2008": "Estabilidade pela NBR 8800:2008, 4.9.7 (efeitos de 2ª ordem e imperfeições).",
}


def _chave(norma, metodo):
    if norma.startswith("AISC 360") or norma == "DNV-OS-C101 (LRFD)":
        return ("AISC 360", "ASD" if metodo == "ASD" else "LRFD")
    if norma.startswith("NBR"):
        return ("NBR 8800:2008", "")
    return None


def referencias(norma: str, normas: dict, dados: dict) -> list[str]:
    refs = [normas.get(norma, {}).get("titulo", norma)]
    if norma.startswith("NBR"):
        refs.append(NBR8681)
    if norma.startswith("AISC 360"):
        refs.append(ASCE7)
    if norma == "API RP 2A-WSD":
        refs.append(AISC89)
    refs += [x.strip() for x in str(dados.get("normas_extra", "")).splitlines() if x.strip()]
    refs += SP.REFERENCIAS
    refs += ["OpenSees – Open System for Earthquake Engineering Simulation (PEER, UC Berkeley)",
             "OpenFriM – interface de modelagem e análise (código aberto)"]
    return refs


def escrever(doc, num, m, norma: str, metodo: str, dados: dict, analises: list[str], mats: list[str]):
    """Subseção 'Critérios de projeto' (dentro de METODOLOGIA)."""
    doc.titulo(num.sub("Critérios de projeto — normas e fatores"), 2)
    ch = _chave(norma, metodo)
    doc.par(f"Norma de verificação das barras: {norma} — método {metodo}.", negrito=True)
    if ch in FATORES:
        doc.tabela(f"Fatores de resistência/segurança ({norma}, {metodo})", ["Estado-limite", "Fator", "Item"],
                   [list(x) for x in FATORES[ch]])
    if ch in COMBOS:
        doc.par(COMBOS[ch])
    est = ESTABILIDADE.get(ch[0] if ch else "")
    if est:
        doc.par(est + f" Análise usada nesta memória: {', '.join(analises) or '—'}.")
    lin = []
    for nm in mats:
        x = m.materiais[nm]
        lin.append([nm, ("ASTM " + nm) if nm.upper().startswith("A") and nm[1:3].isdigit() else nm,
                    br(x.get("Fy") or 0, 0), br(x.get("Fu") or 0, 0), br(x["E"], 0), br(x.get("nu", 0.3), 2)])
    doc.tabela("Materiais — valores nominais", ["Material", "Especificação", "fy (MPa)", "fu (MPa)", "E (MPa)", "ν"], lin)
    crit = [x.strip() for x in str(dados.get("criterios", "")).splitlines() if x.strip()]
    if crit:
        doc.par("Critérios próprios deste projeto:", negrito=True)
        for x in crit:
            doc.item(x)
