"""Normas de verificação de barras de aço disponíveis na interface (texto de cada uma no acervo do Projeto Uva).

Cada norma: função verificar_barra(sec, E, nu, Fy, L, estacoes, metodo, combos_13=..., cm=...) → Resultado (razão
máxima, equação/item que governou, combinação, estação, detalhes)."""
from __future__ import annotations

from functools import partial

from . import aisc360_16, asd89, nbr8800

NORMAS = {
    "AISC 360-16": dict(func=aisc360_16.verificar_barra, metodos=["ASD", "LRFD"], titulo="ANSI/AISC 360-16",
                        nota="Capítulos E, F e H (igual ao Steel Frame Design do SAP2000)."),
    "AISC 360-22": dict(func=aisc360_16.verificar_barra, metodos=["ASD", "LRFD"], titulo="ANSI/AISC 360-22",
                        nota="Para perfis I, U e tubo circular as equações usadas (E3, E4, E7-7, F2, F3, F6, F8, "
                             "H1-1) são as mesmas da 360-16."),
    "NBR 8800:2008": dict(func=nbr8800.verificar_barra, metodos=list(nbr8800.GAMA_A1), titulo="ABNT NBR 8800:2008",
                          nota="Estados-limites últimos (5.2, 5.3, 5.4, 5.5.1.2; Anexos E, F, G). Use combinações "
                               "ÚLTIMAS (majoradas pela NBR 8681)."),
    "AISC ASD 1989": dict(func=asd89.verificar_barra, metodos=["Tensões admissíveis"], titulo="AISC ASD (1989)",
                          nota="Tensões admissíveis (D1, E2, F1–F3, H1, H2). Combinações de serviço (sem "
                               "majoração); acréscimo de 1/3 nas combinações marcadas (A5.2)."),
    "API RP 2A-WSD": dict(func=partial(asd89.verificar_barra, api=True), metodos=["Tensões admissíveis"],
                          titulo="API RP 2A-WSD, 22ª ed. (2014)",
                          nota="Tubos pela seção 6 (6.2, 6.3); perfis I e U pela AISC 335-89 (ASD 1989), como manda "
                               "a 6.1.1. Acréscimo de 1/3 nas combinações com carga ambiental de projeto (6.1.2)."),
}
PADRAO = "AISC 360-16"
TABELA = "OPENSEES INTERFACE - VERIFICACAO"     # tabela própria no .$2k (o SAP2000 ignora)


def norma_do_modelo(m) -> str:
    n = getattr(m, "verificacao", {}).get("Norma", PADRAO)
    return n if n in NORMAS else PADRAO


def metodo_do_modelo(m) -> str:
    n = norma_do_modelo(m)
    v = getattr(m, "verificacao", {})
    if n.startswith("AISC 360"):
        return m.preferencias_aco.get("Provision", "ASD")
    met = v.get("Metodo")
    return met if met in NORMAS[n]["metodos"] else NORMAS[n]["metodos"][0]


def opcoes_do_modelo(m) -> dict:
    v = getattr(m, "verificacao", {})
    c13 = {c.strip() for c in str(v.get("Combos13", "")).replace(",", ";").split(";") if c.strip()}
    try:
        cm = float(str(v.get("Cm", 0.85)).replace(",", "."))
    except ValueError:
        cm = 0.85
    return {"combos_13": c13, "cm": cm}
