"""Memória de cálculo: referências (normas e bibliografia) e critérios de projeto — norma, método, fatores de
segurança/resistência com o item de cada um, origem das combinações, análise de estabilidade, materiais e os
critérios próprios do projeto (dados["criterios"]: um por linha, ex. coeficiente dinâmico, cargas adotadas) (19/dez)."""
from __future__ import annotations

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
FATORES_14762 = [("Tração — escoamento da seção bruta", "γ = 1,10", "9.6"),
                 ("Tração — ruptura da seção líquida", "γ = 1,35", "9.6"),
                 ("Compressão", "γ = 1,20", "9.7"),
                 ("Flexão", "γ = 1,10", "9.8.2"),
                 ("Cortante", "γ = 1,10", "9.8.3")]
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


def tabela_fatores(doc, norma: str, metodo: str) -> bool:
    """Tabela dos fatores de resistência/segurança da norma (com o item); False se a norma não tem a lista."""
    fat = [list(x) for x in FATORES.get(_chave(norma, metodo), [])]
    if "14762" in norma:
        fat += [[f"NBR 14762 — {d}", v, i] for d, v, i in FATORES_14762]
    if fat:
        doc.tabela(f"Fatores de resistência/segurança ({norma}{', ' + metodo if metodo else ''})",
                   ["Estado-limite", "Fator", "Item"], fat)
    return bool(fat)


def escrever(doc, num, m, norma: str, metodo: str, dados: dict, analises: list[str], mats: list[str]):
    """Subseção 'Critérios de projeto' (dentro de METODOLOGIA), só em tabelas (20/dez): fatores com o item,
    combinações e estabilidade, critérios próprios do projeto. Materiais ficam no item MATERIAIS."""
    doc.titulo(num.sub("Critérios de projeto — normas e fatores"), 2)
    ch = _chave(norma, metodo)
    tabela_fatores(doc, norma, metodo)
    lin = []
    if ch in COMBOS:
        lin.append(["Combinações", COMBOS[ch]])
    est = ESTABILIDADE.get(ch[0] if ch else "")
    if est:
        lin.append(["Estabilidade", est])
    lin.append(["Análise", ", ".join(analises) or "—"])
    lin += [["Critério do projeto", x.strip()] for x in str(dados.get("criterios", "")).splitlines() if x.strip()]
    doc.tabela("Critérios de projeto", ["Item", "Critério"], lin)


def kl_partes(aisc: dict | None) -> list[tuple[str, str]]:
    """Linhas dos critérios com o λ de cada parte independente do modelo (estruturas sem nó em comum, cada uma com
    a sua flambagem global — nucleo.flambagem_partes), nas combinações que governaram; [] com uma parte só."""
    from nucleo.memoria import br
    por: dict = {}
    n = 0
    for r in (aisc or {}).values():
        k = (r.get("detalhes") or {}).get("kl_global") or {}
        if k.get("partes"):
            n = max(n, k["partes"])
            por.setdefault(k["parte"], {})[r.get("combo")] = k["lambda"]
    if not por:
        return []
    out = [("Partes independentes", f"{n} estruturas sem nó em comum: cada barra usa o λ da sua parte (a "
                                    f"flambagem global de uma parte não entra no KL da outra)")]
    for p in sorted(por):
        out.append((f"λ da parte {p}", "; ".join(f"{c}: {br(v, 3)}" for c, v in sorted(por[p].items(), key=str))))
    return out
