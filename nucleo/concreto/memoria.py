"""Memória de cálculo — estruturas de concreto (seção própria da memória do programa, no estilo dela: texto
afirmativo, tabelas, ABNT): materiais, seções com a armadura, critérios da norma escolhida, verificação das barras
(N–M e cortante), detalhamento e lajes."""
from __future__ import annotations

from . import armadura as AR
from .detalhamento import avisos, contexto
from .lajes import legenda as legenda_laje, lista as lista_lajes
from .normas import norma as obter_norma, norma_do_modelo
from .secoes import lista as lista_secoes


def _n(x, dec=1) -> str:
    return f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")


def tem_concreto(m) -> bool:
    return bool(lista_secoes(m)) or bool(lista_lajes(m))


def escrever(doc, num, proj, conc: dict | None, res_lajes: dict | None = None) -> None:
    m = proj.sap
    if not tem_concreto(m):
        return
    nm = obter_norma(norma_do_modelo(m))
    doc.titulo(num.sec("ESTRUTURAS DE CONCRETO"))
    doc.par(f"As peças de concreto armado são verificadas pela {nm.TITULO}, no estado-limite último, com o diagrama "
            "retangular de tensões no concreto e o aço elastoplástico, por compatibilidade de deformações com as "
            "barras na posição real. Os pilares e as vigas atendem à interação de força normal e momentos nos dois "
            "eixos (verificação simplificada com expoente 1) e ao cortante; as lajes, aos momentos de cálculo de "
            "Wood–Armer em cada direção e face.")
    from .materiais import e_concreto as mat_c
    mats = [[k, _n(d["fck"], 0), _n(d.get("Eci", d["E"]), 0), _n(d["E"], 0), _n(d["gama"] * 1e6, 1)]
            for k, d in m.materiais.items() if mat_c(d)]
    if mats:
        doc.tabela("Concretos", ["Material", "fck (MPa)", "Eci (MPa)", "Ecs (MPa)", "γ (kN/m³)"], mats)
    secs = []
    for nome in lista_secoes(m):
        s = m.secoes[nome]
        ctx = contexto(s, m)
        cob = ctx["conc"].get("cobrimento") or {}
        secs.append([nome, "Pilar" if ctx["elemento"] == "pilar" else "Viga",
                     f"Ø{_n(ctx['h'], 0)}" if ctx["forma"] == "Circle" else f"{_n(ctx['b'], 0)} × {_n(ctx['h'], 0)}",
                     AR.legenda(ctx["conc"], ctx["forma"], ctx["b"], ctx["h"]), _n(ctx["As"], 0),
                     _n(ctx["As"] / ctx["Ac"] * 100, 2), _n(ctx["d"], 0),
                     f"{_n(float(cob.get('sup', 30)), 0)}/{_n(float(cob.get('inf', 30)), 0)}/"
                     f"{_n(float(cob.get('lat', 30)), 0)}"])
    if secs:
        doc.tabela("Seções de concreto e armaduras", ["Seção", "Elemento", "b × h (mm)", "Armadura", "As (mm²)",
                                                       "ρ (%)", "d (mm)", "Cobr. sup/inf/lat (mm)"], secs)
    det = []
    for nome in lista_secoes(m):
        for a in avisos(m.secoes[nome], m, nm.NOME):
            det.append([nome, a["item"], a["texto"]])
    if det:
        doc.tabela("Detalhamento — pontos a ajustar", ["Seção", "Item", "Situação"], det)
    elif secs:
        doc.par("Todas as seções de concreto atendem às prescrições de detalhamento da norma (taxas, bitolas, "
                "espaçamentos e cobrimentos).")
    if conc:
        lin = []
        for f, r in sorted(conc.items()):
            d = r["detalhes"]
            v = d.get("cortante") or {}
            lin.append([str(f), r["secao"], r["combo"], _n(d["N"] / 1e3), _n(d["M2"] / 1e6), _n(d["M3"] / 1e6),
                        _n(d["razao_pmm"], 2), _n(v.get("V", 0.0) / 1e3), _n(d["razao_cortante"], 2),
                        _n(r["razao"], 2), "OK" if r["razao"] <= 1 else "NA"])
        gfs = {r["combo"]: r["detalhes"].get("gama_f", 1.0) for r in conc.values()}     # combinações que governam
        from nucleo.combos_majoradas import texto_memoria
        for t in texto_memoria(gfs, lambda x: _n(x, 2)):
            doc.par(t)
        doc.tabela("Verificação das barras de concreto (OK = atende, NA = não atende)",
                   ["Barra", "Seção", "Comb.", "NSd (kN)", "M2Sd (kN·m)", "M3Sd (kN·m)", "N–M", "VSd (kN)", "V",
                    "Razão", "Sit."], lin, fonte=7)
        notas = sorted({r["detalhes"].get("nota") for r in conc.values() if r["detalhes"].get("nota")})
        for t in notas:
            doc.par(t)
    lajes = lista_lajes(m)
    if lajes and res_lajes is None:
        from .lajes import verificar
        try:
            res_lajes = verificar(proj)                       # só com as rodadas já feitas (não roda nada)
        except (KeyError, ValueError, IndexError):
            res_lajes = {}
    if lajes:
        lin = []
        for c in lajes:
            r = (res_lajes or {}).get(c["nome"]) or {}
            lin.append([c["nome"], _n(c["espessura"], 0), c["material"], legenda_laje(c["laje"]),
                        r.get("camada", "—"), _n(r.get("Md", 0) / 1e3, 2), _n(r.get("MRd", 0) / 1e3, 2),
                        _n(r.get("razao", 0), 2) if r else "—"])
        doc.tabela("Lajes de concreto (momentos por metro de largura)",
                   ["Laje", "h (mm)", "Concreto", "Armadura", "Camada", "Md (kN·m/m)", "MRd (kN·m/m)", "Razão"], lin)

