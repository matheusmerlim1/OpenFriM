"""Normas de verificação de barras de aço disponíveis na interface (texto de cada uma no acervo do Projeto Uva).

Cada norma: função verificar_barra(sec, E, nu, Fy, L, estacoes, metodo, combos_13=..., cm=...) → Resultado (razão
máxima, equação/item que governou, combinação, estação, detalhes)."""
from __future__ import annotations

from functools import partial

from . import aisc360_16, asd89, combinacoes, dnv_c101, nbr8800, nbr14762

NORMAS = {
    "AISC 360-16": dict(func=aisc360_16.verificar_barra, metodos=["ASD", "LRFD"], titulo="ANSI/AISC 360-16",
                        nota="Capítulos E, F, G e H (igual ao Steel Frame Design do SAP2000)."),
    "AISC 360-22": dict(func=partial(aisc360_16.verificar_barra, edicao=22), metodos=["ASD", "LRFD"],
                        titulo="ANSI/AISC 360-22",
                        nota="Para perfis I, U e tubo circular as equações usadas (E3, E4, E7-7, F2, F3, F6, F8, "
                             "H1-1) são as mesmas da 360-16; tubo retangular com a F7 e cantoneira simples com a F10 "
                             "da 360-22."),
    "NBR 8800:2008": dict(func=nbr8800.verificar_barra, metodos=list(nbr8800.GAMA_A1), titulo="ABNT NBR 8800:2008",
                          nota="Estados-limites últimos (5.2, 5.3, 5.4, 5.5.1.2; Anexos E, F, G). Use combinações "
                               "ÚLTIMAS (majoradas pela NBR 8681)."),
    "NBR 14762:2010": dict(func=nbr14762.verificar_barra, metodos=list(nbr8800.GAMA_A1), titulo="ABNT NBR 14762:2010",
                           nota="Perfis formados a frio (U, cantoneira, composto): 9.7 (γ = 1,20), 9.8 (γ = 1,10), "
                                "9.9 (interação linear), largura efetiva 9.2.2. Tubos e laminados pela NBR 8800."),
    "NBR 8800 + NBR 14762": dict(func=nbr14762.verificar_ambas, metodos=list(nbr8800.GAMA_A1),
                                 titulo="ABNT NBR 8800:2008 e ABNT NBR 14762:2010 (a mais desfavorável)",
                                 nota="Cada barra formada a frio pelas duas normas; vale a maior razão (as duas no "
                                      "detalhe). Tubos e laminados só pela NBR 8800."),
    "AISC ASD 1989": dict(func=asd89.verificar_barra, metodos=["Tensões admissíveis"], titulo="AISC ASD (1989)",
                          nota="Tensões admissíveis (D1, E2, F1–F3, H1, H2). Combinações de serviço (sem "
                               "majoração); acréscimo de 1/3 nas combinações marcadas (A5.2)."),
    "API RP 2A-WSD": dict(func=partial(asd89.verificar_barra, api=True), metodos=["Tensões admissíveis"],
                          titulo="API RP 2A-WSD, 22ª ed. (2014)",
                          nota="Tubos pela seção 6 (6.2, 6.3); perfis I, U, tubo retangular, cantoneira e dupla "
                               "cantoneira pela AISC 335-89 (ASD 1989), como manda a 6.1.1. Acréscimo de 1/3 nas "
                               "combinações com carga ambiental de projeto (6.1.2)."),
    "DNV-OS-C101 (LRFD)": dict(func=dnv_c101.verificar_barra, metodos=list(dnv_c101.GAMA_M), titulo="DNV-OS-C101",
                               nota="Cargas majoradas pela Tabela 1 (ULS a e b); resistência nominal da AISC 360 "
                                    "(Sec.4 1.3 aceita o AISC) ÷ γm da Tabela 2 (ULS 1,15; ALS 1,00)."),
}

# ---- o que vem preenchido ao escolher a norma (aba Norma) -----------------------------------------------------------
# gerar: combinações a partir do tipo dos padrões (combinacoes.py);
# parametros: opções do gerador {chave: {rótulo: valor}};
# tensoes: usa o acréscimo de 1/3 e Cm; majoradas(metodo): espera combinações majoradas (estados-limites) ou de serviço.
_LRFD = lambda met: met != "ASD"  # noqa: E731
EXTRA = {
    "AISC 360-16": dict(gerar=combinacoes.sem_gerador("AISC 360-16"), prefixo="AISC", majoradas=_LRFD,
                        analise="Direct Analysis"),
    "AISC 360-22": dict(gerar=combinacoes.sem_gerador("AISC 360-22"), prefixo="AISC", majoradas=_LRFD,
                        analise="Direct Analysis"),
    "NBR 8800:2008": dict(gerar=combinacoes.nbr8800, prefixo="NBR", majoradas=lambda met: True,
                          parametros={"psi0_uso": combinacoes.NBR_PSI0_USO}),
    "NBR 14762:2010": dict(gerar=combinacoes.nbr8800, prefixo="NBR", majoradas=lambda met: True,
                           parametros={"psi0_uso": combinacoes.NBR_PSI0_USO}),
    "NBR 8800 + NBR 14762": dict(gerar=combinacoes.nbr8800, prefixo="NBR", majoradas=lambda met: True,
                                 parametros={"psi0_uso": combinacoes.NBR_PSI0_USO}),
    "AISC ASD 1989": dict(gerar=partial(combinacoes.tensoes_admissiveis, norma="AISC ASD 1989"), prefixo="ASD",
                          majoradas=lambda met: False, tensoes=True),
    "API RP 2A-WSD": dict(gerar=partial(combinacoes.tensoes_admissiveis, norma="API RP 2A-WSD"), prefixo="API",
                          majoradas=lambda met: False, tensoes=True),
    "DNV-OS-C101 (LRFD)": dict(gerar=combinacoes.dnv_c101, prefixo="DNV", majoradas=lambda met: True,
                               parametros={"gama_gq_a": {"1,2 — cargas bem definidas": 1.2,
                                                         "1,3 — cargas não bem definidas (nota 1)": 1.3},
                                           "gama_e_b": {"1,2 — unidade habitada": 1.2,
                                                        "1,15 — desabitada/evacuada (nota 3)": 1.15}}),
}
for _n, _e in EXTRA.items():
    NORMAS[_n].update({"tensoes": False, "parametros": {}, "analise": None, **_e})
# verificação em lote (nucleo.normas.lote): (preparar, razoes) de cada norma — 18/dez
_AISC = (aisc360_16.preparar_lote, aisc360_16.razoes_lote)
for _n, _l in {"AISC 360-16": _AISC, "AISC 360-22": (partial(aisc360_16.preparar_lote, edicao=22),
                                                     aisc360_16.razoes_lote_22),
               "NBR 8800:2008": (nbr8800.preparar_lote, nbr8800.razoes_lote),
               "NBR 14762:2010": (nbr14762.preparar_lote, nbr8800.razoes_lote),      # só os não formados a frio
               "NBR 8800 + NBR 14762": (nbr14762.preparar_lote, nbr8800.razoes_lote),
               "AISC ASD 1989": (asd89.preparar_lote, asd89.razoes_lote),
               "API RP 2A-WSD": (partial(asd89.preparar_lote, api=True), asd89.razoes_lote),
               "DNV-OS-C101 (LRFD)": (dnv_c101.preparar_lote, aisc360_16.razoes_lote)}.items():
    NORMAS[_n]["lote"] = _l
PARAMETROS_ROTULO = {"psi0_uso": "ψ0 do uso e ocupação (Tab. 2)", "gama_gq_a": "γf de G e Q na combinação a)",
                     "gama_e_b": "γf de E na combinação b)"}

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
    try:                                            # comprimento destravado à torção / FLT fixo (mm), 20/dez
        lz = float(str(v.get("Lz", "") or 0).replace(",", "."))
    except ValueError:
        lz = 0.0
    from .sobrescritas import fatores_preferencias          # Ω/φ das preferências do SAP2000 (erros-40)
    fat = fatores_preferencias(getattr(m, "preferencias_aco", None) or {})
    return {"combos_13": c13, "cm": cm, **({"kl_global": True} if _sim(v.get("KLGlobal")) else {}),
            **({"lz": lz} if lz > 0 else {}), **({"fatores": fat} if fat else {})}


def estado_norma(m) -> tuple:
    """O que a verificação lê da aba Norma (norma, método, opções, preferências do aço e as demais chaves da
    verificação), sem a grafia ("Yes"/"Sim", "0.85"/vazio): igual antes e depois de regravar a aba = nada mudou
    (r33: o F6 regrava a aba e descartava as análises e a flambagem já feitas)."""
    o = opcoes_do_modelo(m)
    o = {**o, "combos_13": tuple(sorted(o["combos_13"]))}
    fixas = {"Norma", "Metodo", "Combos13", "Cm", "KLGlobal", "Lz"}
    resto = tuple(sorted((str(k), repr(v)) for k, v in getattr(m, "verificacao", {}).items() if k not in fixas))
    pref = tuple(sorted((str(k), repr(v)) for k, v in (getattr(m, "preferencias_aco", None) or {}).items()))
    return norma_do_modelo(m), metodo_do_modelo(m), tuple(sorted(o.items())), pref, resto


def _sim(v) -> bool:
    return str(v).strip().lower() in ("sim", "yes", "true", "1")


def gerar_combinacoes(norma: str, padroes: dict, **parametros) -> "combinacoes.Geracao":
    """Combinações da norma a partir do tipo dos padrões (DesignType); avisa padrões sem tipo."""
    e = NORMAS[norma]
    ger = e["gerar"](padroes, prefixo=e["prefixo"] + "-", **parametros)
    falta = combinacoes.tipos_faltando(padroes)
    if falta and ger.combos:
        ger.avisos.insert(0, f"{len(falta)} padrão(ões) sem tipo (Dead/Live/Wind…): {', '.join(falta[:6])} — "
                             "tratados como permanente se têm peso próprio, senão como sobrecarga. "
                             "Ajuste na aba Cargas.")
    return ger


def combos_13_automaticas(m) -> str:
    """Combinações marcadas para verificação que contêm padrão ambiental (Wind/Wave/Quake) → texto 'C1; C2'."""
    from ..conversor_sap import expandir
    amb = {nm for nm, p in m.padroes.items() if combinacoes.categoria(getattr(p, "tipo", ""), p.peso_proprio) == "E"}
    out = []
    for c, d in m.combos.items():
        if d.get("aco") != "Strength":
            continue
        try:
            pads = {p for p, f in expandir(m, c) if f}
        except Exception:  # noqa: BLE001
            continue
        if pads & amb:
            out.append(c)
    return "; ".join(out)


def parametros_do_modelo(m, norma: str) -> dict:
    """Opções do gerador de combinações gravadas no modelo (verificacao['P_<chave>']); padrão = 1ª opção."""
    v = getattr(m, "verificacao", {})
    out = {}
    for k, ops in NORMAS[norma]["parametros"].items():
        try:
            out[k] = float(str(v.get("P_" + k, "")).replace(",", "."))
        except ValueError:
            out[k] = next(iter(ops.values()))
        if out[k] not in ops.values():
            out[k] = next(iter(ops.values()))
    return out
