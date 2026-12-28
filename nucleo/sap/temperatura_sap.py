"""Carga de temperatura das barras no .$2k do SAP2000 (FRAME LOADS - TEMPERATURE) — erros-15. Antes a tabela não
era lida nem avisada: o modelo do SAP2000 com temperatura abria no programa sem ela. A variação uniforme (Type =
Temperature, Temp = ΔT) vira a deformação axial imposta α·ΔT (a mesma do Strain11, que todo o programa já trata),
com o α (A1) do material da seção da barra; no .$2k gravado depois ela sai como FRAME LOADS - STRAIN (mesma análise
no SAP2000). Gradiente (Gradient2/Gradient3, erros-16): TempGrad2/TempGrad3 (°C por unidade de comprimento) viram a
curvatura imposta α·∇T nos eixos 2/3 da barra (ModeloSAP Padrao.curvaturas, nucleo/temperatura_barra); no .$2k
gravado voltam como gradiente. Joint pattern (erros-39, medido em testes/bateria_sap_erros39 "temp_jp"/"def_jp"):
na variação uniforme (e no Strain11) o valor em cada nó é Temp × padrão, linear ao longo da barra — os nós da barra
só sentem o alongamento total, α·Temp·média dos dois nós·L (fator_padrao); no gradiente segue fora, com aviso."""
from __future__ import annotations

TABELA = "FRAME LOADS - TEMPERATURE"


def fator_padrao(m, jp: dict, f, r) -> float:
    """Média do padrão de nós (JtPattern do registro r; jp = pressao_area.padroes_nos) nos dois nós da barra f; 1 sem
    padrão (nó sem valor: 0)."""
    pn = str(r.get("JtPattern", "None") or "None")
    if pn in ("None", "") or f not in m.barras:
        return 1.0
    v = jp.get(pn, {})
    b = m.barras[f]
    return 0.5 * (v.get(b["i"], 0.0) + v.get(b["j"], 0.0))


def ler(m, T: dict, rf, aviso=lambda t: None, fL: float = 1.0, jp: dict | None = None) -> None:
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
        tipo = str(r.get("Type", "Temperature"))
        com_jp = str(r.get("JtPattern", "None")) not in ("None", "")
        if tipo not in ("Temperature", "Gradient2", "Gradient3") or (com_jp and tipo != "Temperature"):
            fora += 1
            continue
        a = alfa.get(str((m.secoes.get(m.barras[f]["secao"]) or {}).get("Material", "")), 0.0)
        p = m.padroes[r["LoadPat"]]
        if tipo == "Temperature":
            e = a * float(r.get("Temp", 0.0) or 0.0) * fator_padrao(m, jp or {}, f, r)
            if e:
                p.deformacoes.append((f, e))
            continue
        g = a * float(r.get("Temp" + tipo[:4] + tipo[-1], 0.0) or 0.0) / fL     # TempGrad2/3 → 1/mm
        if g:
            p.curvaturas.append((f, g, 0.0) if tipo == "Gradient2" else (f, 0.0, g))
    if fora:
        aviso(f"{fora} gradiente(s) de temperatura com joint pattern ignorado(s) (só a variação uniforme e o "
              "gradiente sem padrão são lidos)")


def linhas_s2k(m, nome_barra) -> list[dict]:
    """Gradientes de volta para o .$2k (Type = Gradient2/3, TempGrad em °C/mm com α do material da barra)."""
    from nucleo.concreto.s2k import _tipo                 # o A1 que o exportador grava (concreto 1e-5, aço 1,17e-5)
    alfa = {k: 1.0e-5 if _tipo(v) == "Concrete" else 1.17e-5 for k, v in m.materiais.items()}
    out = []
    for nome, p in m.padroes.items():
        for f, a2, a3 in getattr(p, "curvaturas", []):
            a = alfa.get(str((m.secoes.get(m.barras[f]["secao"]) or {}).get("Material", "")), 0.0) if f in m.barras \
                else 0.0
            for g, tipo in ((a2, "2"), (a3, "3")):
                if g and a:
                    out.append({"Frame": nome_barra(f), "LoadPat": nome, "Type": "Gradient" + tipo,
                                f"TempGrad{tipo}": g / a, "JtPattern": "None"})
    return out
