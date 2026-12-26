"""Carga de temperatura das barras no .$2k do SAP2000 (FRAME LOADS - TEMPERATURE) — erros-15. Antes a tabela não
era lida nem avisada: o modelo do SAP2000 com temperatura abria no programa sem ela. A variação uniforme (Type =
Temperature, Temp = ΔT) vira a deformação axial imposta α·ΔT (a mesma do Strain11, que todo o programa já trata),
com o α (A1) do material da seção da barra; no .$2k gravado depois ela sai como FRAME LOADS - STRAIN (mesma análise
no SAP2000). Gradiente (Gradient2/Gradient3) e joint pattern ainda não: ficam fora, com aviso."""
from __future__ import annotations

TABELA = "FRAME LOADS - TEMPERATURE"


def ler(m, T: dict, rf, aviso=lambda t: None) -> None:
    alfa = {str(r["Material"]): float(r.get("A1", 0.0) or 0.0)
            for r in T.get("MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES", []) if "Material" in r}
    fora = 0
    for r in T.get(TABELA, []) or []:
        try:
            f = rf(r["Frame"])
        except (KeyError, ValueError, TypeError):
            continue
        if f not in m.barras or r.get("LoadPat") not in m.padroes:
            continue
        if str(r.get("Type", "Temperature")) != "Temperature" or str(r.get("JtPattern", "None")) not in ("None", ""):
            fora += 1
            continue
        mat = str((m.secoes.get(m.barras[f]["secao"]) or {}).get("Material", ""))
        e = alfa.get(mat, 0.0) * float(r.get("Temp", 0.0) or 0.0)
        if e:
            m.padroes[r["LoadPat"]].deformacoes.append((f, e))
    if fora:
        aviso(f"{fora} carga(s) de temperatura com gradiente ou joint pattern ignorada(s) (só a variação uniforme "
              "é lida, como deformação axial α·ΔT)")
