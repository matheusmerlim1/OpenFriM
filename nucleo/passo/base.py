"""Formatação do passo a passo: números, barras, equações, seções e fatores."""
from __future__ import annotations
import math
import re
from nucleo.normas import aisc360_16 as A
from nucleo.normas import dnv_c101


def _n(v, casas=3):
    """Número para a equação (ponto decimal; o conversor troca por vírgula) — a memória de cálculo usa esta mesma."""
    if v is None or not math.isfinite(v):
        return "0"
    if v and abs(v) < 10 ** (3 - casas):              # valor pequeno: pelo menos 4 algarismos significativos
        casas = min(8, 3 - math.floor(math.log10(abs(v))))
    s = f"{v:.{casas}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def _b(v, casas=2):
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _eq(doc, texto: str, sufixo: str = ""):
    """Uma equação por linha: 'a = 1; b = 2 → c = 3' vira três (o conversor do Word lê uma por vez)."""
    partes = [p.strip() for p in re.split(r";\s+|\s+→\s+", texto) if p.strip()]
    for k, p in enumerate(partes):
        # sempre com algo depois: no Word a equação sozinha no parágrafo vai para o centro (as outras ficam à esquerda)
        doc.eq(p, (sufixo if k == len(partes) - 1 else "") or " ")


def _sec(proj, f):
    m = proj.sap
    b = m.barras[f]
    s = m.secoes[b["secao"]]
    mat = m.materiais[s["Material"]]
    if s.get("Shape") == "Box/Tube":                 # tubo retangular: propriedades com que o SAP2000 dimensiona
        from nucleo.sap.props_sap import de_projeto
        return b, s, mat, A.Secao.do_sap(de_projeto(s))
    return b, s, mat, A.Secao.do_sap(s)


# ---- ficha no formato do SAP2000 --------------------------------------------------------------------------------
def ficha_sap(doc, proj, f: int, r: dict):
    """Cabeçalho, propriedades e esforços da barra, como o Steel Stress Check Information do SAP2000."""
    b, s, mat, sec = _sec(proj, f)
    d = r["detalhes"]
    norma = r.get("norma", "")
    doc.tabela("Barra e verificação", ["Barra", "Seção", "Forma", "Material", "L (mm)", "Norma", "Método",
                                       "Combinação", "Estação (mm)"],
               [[f, b["secao"], sec.forma, s["Material"], _b(r["L"], 0), norma, r.get("metodo", ""), r["combo"],
                 _b(r["estacao"], 0)]])
    doc.tabela("Propriedades da seção", ["A (mm²)", "I33 (mm⁴)", "I22 (mm⁴)", "J (mm⁴)", "Cw (mm⁶)", "S33 (mm³)",
                                         "S22 (mm³)", "Z33 (mm³)", "Z22 (mm³)", "r33 (mm)", "r22 (mm)"],
               [[_b(sec.A, 1), f"{sec.Ix:.4g}", f"{sec.Iy:.4g}", f"{sec.J:.4g}", f"{sec.Cw:.4g}", _b(sec.Sx, 0),
                 _b(sec.Sy, 0), _b(sec.Zx, 0), _b(sec.Zy, 0), _b(sec.rx, 2), _b(sec.ry, 2)]])
    G = mat["E"] / (2 * (1 + mat.get("nu", 0.3)))
    doc.tabela("Material", ["E (MPa)", "Fy (MPa)", "ν", "G (MPa)"],
               [[_b(mat["E"], 0), _b(mat["Fy"], 1), _b(mat.get("nu", 0.3), 2), _b(G, 0)]])
    doc.tabela("Comprimentos e fatores (padrão do SAP2000, sem sobrescritas)",
               ["", "K", "L (mm)", "Cb"], [["Flexão eixo maior (33)", "1,00", _b(r["L"], 0), ""],
                                           ["Flexão eixo menor (22)", "1,00", _b(r["L"], 0), ""],
                                           ["Flambagem lateral com torção", "1,00", _b(r["L"], 0),
                                            _b(d.get("Cb", 1.0), 3)]])
    if "fa" in d:                                                   # tensões admissíveis (ASD 89 / API)
        doc.tabela("Tensões na estação (convenção do SAP: P > 0 tração)",
                   ["fa (MPa)", "fbx (MPa)", "fby (MPa)", "Fa (MPa)", "Fbx (MPa)", "Fby (MPa)"],
                   [[_b(d["fa"], 2), _b(d["fbx"], 2), _b(d["fby"], 2), _b(d["Fa"], 1), _b(d["Fbx"], 1),
                     _b(d["Fby"], 1)]])
        doc.tabela("Razão (D/C)", ["Equação", "Razão", "Situação"],
                   [[r["eq"], _b(r["razao"], 3), "OK" if r["razao"] <= 1 else "NÃO ATENDE"]])
        return
    Pr, Pc = d["Pr"], abs(d["Pc"])
    a = abs(Pr) / Pc if Pc else 0.0
    mx = d["Mrx"] / d["Mcx"] if d["Mcx"] else 0.0
    my = d["Mry"] / d["Mcy"] if d.get("Mcy") else 0.0
    doc.tabela("Esforços na estação (convenção do SAP: P > 0 tração)",
               ["P (kN)", "M33 (kN·m)", "M22 (kN·m)"], [[_b(Pr / 1e3, 3), _b(d["Mrx"] / 1e6, 3), _b(d["Mry"] / 1e6, 3)]])
    eq = str(r.get("eq", ""))
    forte = eq.endswith("a") if eq.startswith(("H1-1", "H1.3a")) else a >= 0.2
    k = 8 / 9 if forte else 1.0
    pa = a if forte else a / 2
    if eq in ("H2-1", "H3-6"):                       # cantoneira simples (w, z) e torção (H3-6): soma linear
        k, pa = 1.0, a
    doc.tabela(f"Razão D/C ({r['eq']}) = parcela axial + parcela M33 + parcela M22",
               ["Parcela", "Solicitante", "Resistente", "Razão", "Parcela na soma"],
               [["Axial", _b(abs(Pr) / 1e3, 2) + " kN", _b(Pc / 1e3, 2) + " kN", _b(a, 3), _b(pa, 3)],
                ["M33", _b(d["Mrx"] / 1e6, 3) + " kN·m", _b(d["Mcx"] / 1e6, 2) + " kN·m", _b(mx, 3), _b(k * mx, 3)],
                ["M22", _b(d["Mry"] / 1e6, 3) + " kN·m", _b(d.get("Mcy", 0) / 1e6, 2) + " kN·m", _b(my, 3),
                 _b(k * my, 3)],
                *_linha_torcao(d, eq),
                ["Total", "", "", "", _b(r["razao"], 3) + (" OK" if r["razao"] <= 1 else " NÃO ATENDE")]])


def _linha_torcao(d: dict, eq: str) -> list:
    """H3-6 (tubo retangular com torção significativa): a parcela (Vr2/Vc2 + Vr3/Vc3 + Tr/Tc)²."""
    if eq != "H3-6" or not d.get("Tc"):
        return []
    from nucleo.normas.aisc_tubo_ret import parcela_detalhe
    v = parcela_detalhe(d)
    return [["Cortante + torção", _b(d["Tr"] / 1e6, 3) + " kN·m", _b(d["Tc"] / 1e6, 3) + " kN·m",
             _b(d["Tr"] / d["Tc"], 3), _b(v * v, 3)]]


# ---- AISC 360 (e DNV-OS-C101, que usa as resistências nominais da AISC ÷ γm) -------------------------------------
def _fator_aisc(norma, metodo):
    if norma.startswith("DNV"):
        gm = dnv_c101.GAMA_M.get(metodo, 1.15)
        return (lambda k: 1 / gm), f"÷ γm = ÷ {_n(gm, 2)}", "gamma.M", gm
    if metodo == "ASD":
        return (lambda k: 1 / A.OMEGA[k]), "÷ Ω", "Omega", None
    return (lambda k: A.PHI[k]), "× φ", "phi", None


def _op_fator(metodo, gm, k):
    """'/1.67', '*0.9' ou '/1.15' — o fator de resistência escrito na fórmula."""
    if gm:
        return f"/{_n(gm, 2)}"
    return f"/{_n(A.OMEGA[k], 2)}" if metodo == "ASD" else f"*{_n(A.PHI[k], 2)}"


def _txt_valor(metodo, gm, k):
    if gm:
        return ""
    return f" = {_b(A.OMEGA[k])}" if metodo == "ASD" else f" = {_b(A.PHI[k])}"
