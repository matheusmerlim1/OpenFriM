"""Fundações — sapatas na memória de cálculo (22/dez): quadro com a sapata adotada e a razão de cada apoio e, da
sapata que governa, os dados (geometria, materiais, armadura), as cargas na base, as tensões no solo, a estabilidade,
a flexão (CEB-70), a punção e a ancoragem, em texto afirmativo (ABNT). Itens de norma citados pelo número, com as
regras escritas com as nossas palavras."""
from __future__ import annotations

import math

from nucleo.memoria_calculo.documento import _n


def _br(v: float, casas: int = 2) -> str:
    return "∞" if not math.isfinite(v) else f"{v:.{casas}f}".replace(".", ",")


COLS = ["Apoio", "Sapata adotada", "Combinação", "σmax (kPa)", "σadm (kPa)", "Razão", "Governa", "Situação"]


def tabela(res: list[dict]):
    from nucleo import sapatas_verif as V
    lin = []
    for r in res:
        pr = (r["caso"] or {}).get("pr", {})
        lin.append([r["nome"], r["texto"], r["combo"], pr.get("smax", 0.0), r["s"]["sigma"], r["razao"],
                    V.NOMES.get(r["governa"], "–"), "ATENDE" if r["razao"] <= 1.0 else "NÃO ATENDE"])
    return ("Sapatas", COLS, lin)


def partes(doc, proj, rods: list) -> list:
    """Parte da seção VERIFICAÇÕES COMPLEMENTARES (formato de secao_verificacao.complementares)."""
    from nucleo import sapatas as SP
    try:
        res = SP.resultados(proj, rods)
    except (ValueError, KeyError):
        res = []
    if not res:
        return []
    nota = ("A sapata não faz parte do modelo de barras: cada uma é verificada com a reação do apoio em cada "
            "combinação, somados o peso próprio (25 kN/m³) e o do aterro.")
    return [("Fundações — sapatas", "Sapatas por apoio", tabela(res), "Razão", nota, lambda: escrever(doc, res))]


def escrever(doc, res: list[dict]) -> None:
    """Dados e contas da sapata que governa (maior razão)."""
    r = max(res, key=lambda x: x["razao"])
    s, c = r["s"], r["caso"]
    doc.par(f"Sapata que governa: apoio {r['nome']} — {r['texto']}; combinação {r['combo']}.")
    _dados(doc, r)
    if not c:
        return
    _solo(doc, s, c)
    _concreto(doc, r, s, c)


def _dados(doc, r) -> None:
    s = r["s"]
    lin = [["Planta A × B", f"{s['A']:.0f} × {s['B']:.0f} mm"],
           ["Altura h (face do pilar) / h0 (borda)", f"{s['h']:.0f} / {s['h0']:.0f} mm"],
           ["Pilar a0 × b0", f"{r['a0']:.0f} × {r['b0']:.0f} mm ({r['origem']})"],
           ["Aterro sobre a sapata", f"{s['hs']:.0f} mm, γs = {_br(s['gs'], 1)} kN/m³"],
           ["Concreto / aço", f"fck = {_br(s['fck'], 0)} MPa; CA-50"],
           ["Cobrimentos inferior / lateral", f"{s['c_inf']:.0f} / {s['c_lat']:.0f} mm"],
           ["Solo", f"σadm = {_br(s['sigma'], 0)} kPa; μ = {_br(s['mu'], 2)}"],
           ["Armadura", _arm(s)],
           ["Classificação", "rígida (NBR 6118 22.6.1: h ≥ (A − a0)/3)" if r["rigida"] else
            "flexível (NBR 6118 22.6.1: h < (A − a0)/3)"]]
    if s["ped"]:
        lin.insert(3, ["Pedestal", f"{s['ap']:.0f} × {s['bp']:.0f} × {s['hp']:.0f} mm"])
    if s["molas"]:
        lin.append(["Apoio na análise", f"elástico, kv = {_br(s['kv'], 0)} kN/m³ (molas U3, R1, R2)"])
    doc.tabela("Sapata adotada", ["Parâmetro", "Valor"], lin, dividir=False)


def _arm(s) -> str:
    from nucleo.sapatas_dados import texto_armadura
    return texto_armadura(s)


def _solo(doc, s, c) -> None:
    pr = c["pr"]
    doc.par("Cargas na base da sapata (reação do apoio de serviço + peso da sapata e do aterro; momentos somados ao "
            "da força horizontal pela altura até a base):")
    doc.par(texto_majorada(c.get("fator", 1.4), _br))
    doc.eq(f"N = {_n(c['N'], 1)} + {_n(c['Gs'], 1)} + {_n(c['Gt'], 1)} = {_n(c['Nt'], 1)}'kN")
    doc.eq(f"M.x = {_n(c['Mx'], 2)}'kN*m")
    doc.eq(f"M.y = {_n(c['My'], 2)}'kN*m")
    casos = {"nucleo": "a resultante fica no núcleo central e toda a base fica comprimida",
             "uniaxial": "a resultante sai do núcleo central: distribuição triangular, parte da base sem contato",
             "biaxial": "a resultante sai do núcleo central nas duas direções: área comprimida obtida por iteração",
             "tomba": "a resultante sai da base", "tracao": "a sapata fica tracionada"}
    doc.par(f"Tensões no solo: {casos[pr['caso']]}. σmax = {_br(pr['smax'], 1)} kPa ≤ σadm = "
            f"{_br(s['sigma'], 0)} kPa; base comprimida = {_br(100 * pr['frac'], 0)} % (mínimo de 2/3 pela "
            f"prática usual da NBR 6122).")
    doc.par(f"Estabilidade: tombamento FS = {_br(c['fs_t'], 2)} e escorregamento FS = {_br(c['fs_e'], 2)} "
            f"(mínimo de 1,5 nos dois).")


def texto_majorada(fator: float, br) -> str:
    """Frase da marca "combinação já majorada (ELU)" (nucleo.combos_majoradas) da combinação que governa."""
    if fator == 1.0:
        return ("Combinação já majorada (ELU): os esforços da análise já são de cálculo; para o solo, o tombamento "
                "e o escorregamento a reação foi dividida por 1,4.")
    return f"Combinação de serviço: esforços majorados por γf = {br(fator, 2)} na flexão, na punção e na ancoragem."


def _concreto(doc, r, s, c) -> None:
    da, db = c["d"]
    doc.par("Flexão pelo método do CEB-70 (sapata rígida): seção de referência 0,15·a0 para dentro da face do pilar; "
            f"carga do pilar majorada (fator {_br(c['fator'], 2)}), sem o peso da sapata e do aterro.")
    for k, d in (("a", da), ("b", db)):
        doc.eq(f"M.d{k.upper()} = {_n(c['Md_' + k], 2)}'kN*m")
        doc.par(f"Barras em {k.upper()}: d = {d:.0f} mm; As,nec = {_br(c['as_nec'][k], 0)} mm² (mínimo "
                f"{_br(c['asmin_' + k], 0)} mm², NBR 6118 Tabela 17.3); As,ef = {_br(c['as_ef'][k], 0)} mm².")
    if c.get("as_sup") is not None:
        doc.par(f"Malha superior: com levantamento o peso sobre a parte sem contato pede As = "
                f"{_br(c['as_sup'], 0)} mm² na face de cima.")
    p = c["puncao"]
    doc.par(f"Punção (NBR 6118 19.5.3.1), contorno C na face do pilar: τSd = {_br(p['tsd2'], 3)} MPa ≤ τRd2 = "
            f"{_br(p['trd2'], 3)} MPa.")
    if p["tsd1"] is not None:
        doc.par(f"Sapata flexível, contorno C' a 2d (NBR 6118 19.5.3.2), com o termo do momento: τSd = "
                f"{_br(p['tsd1'], 3)} MPa ≤ τRd1 = {_br(p['trd1'], 3)} MPa.")
    fim = "com gancho nas pontas" if s["gancho"] else "barras retas"     # frase inteira: o tradutor casa o modelo
    doc.par(f"Ancoragem (NBR 6118 9.4.2): lb,nec = {c['lb_a']:.0f} mm em A (disponível {c['disp_a']:.0f} mm) e "
            f"{c['lb_b']:.0f} mm em B (disponível {c['disp_b']:.0f} mm), {fim}.")
    if c.get("lb_arr") is not None:
        doc.par(f"Arranques: lb,nec = {c['lb_arr']:.0f} mm na altura disponível de {c['disp_arr']:.0f} mm.")
    if r["razao"] <= 1.0:
        doc.par(f"Razão máxima {_br(r['razao'], 2)} — a sapata atende a todas as verificações.")
    else:
        doc.par(f"Razão máxima {_br(r['razao'], 2)} — a sapata não atende: aumentar a sapata ou a armadura.")
