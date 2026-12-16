"""Link-cinta (16/dez): link entre dois pontos que trabalha como cinta de elevação — só à tração.

Marcado em m.links[k]["cinta"] = {"fixacao": "enforcada" | "manilha", "EA": N}. Na malha de cálculo vira UMA barra
sem rótula, rigidez axial EA e flexão desprezível (A = EA / E do material 1) — os quatro motores (interno, PyNite,
OpenSees, Code_Aster) tratam essa barra igual a qualquer outra. O estado de cada cinta é iterado por fora do motor como
os cabos (nucleo/cabos.py): cinta comprimida fica FROUXA (rigidez ~0, esforço zero) e a análise roda de novo até
nenhuma mudar. Resultados: tração máxima característica, combinação, comprimento, ângulo com a vertical, se ficou
frouxa e a cinta comercial recomendada (nucleo/cintas_tabela.py). Gravação: tabela própria do .$2k; para o SAP2000
cada cinta sai como link Hook (só tração) com a rigidez EA/L.
"""
from __future__ import annotations

import math

import numpy as np

from nucleo import cintas_tabela as TB

TABELA = "OPENSEES INTERFACE - CINTAS"
PROP = "LINK_CINTA"                     # propriedade dos links-cinta no modelo (U1 preso: só axial)
TOL_FROUXA = 1e-3                       # N: tração menor que isso = cinta frouxa
TEXTOS_ITERACAO = {"titulo": "Cintas (só tração)", "itens": "cinta(s)", "frouxos": "frouxa(s)",
                   "todos": "todas esticadas", "sem": "Sem as cintas frouxas", "teriam": "as cintas"}


def cintas(m) -> list[int]:
    """Links marcados como cinta."""
    return [k for k, lk in m.links.items() if lk.get("cinta")]


def eh_cinta(m, k) -> bool:
    return bool(m.links.get(k, {}).get("cinta"))


def comprimento(m, k) -> float:
    """Distância (mm) entre os dois pontos do link."""
    lk = m.links[k]
    return float(np.linalg.norm(np.asarray(m.juntas[lk["j"]], float) - np.asarray(m.juntas[lk["i"]], float)))


def angulo_vertical(m, k) -> float:
    """Ângulo (graus) da cinta com a vertical (Z): 0 = cinta a prumo."""
    lk = m.links[k]
    d = np.asarray(m.juntas[lk["j"]], float) - np.asarray(m.juntas[lk["i"]], float)
    L = float(np.linalg.norm(d))
    return math.degrees(math.acos(min(1.0, abs(d[2]) / L))) if L > 0 else 0.0


def fator_modo(fixacao: str) -> float:
    if fixacao not in TB.FIXACOES:
        raise ValueError(f"fixação de cinta '{fixacao}' desconhecida (use: {', '.join(TB.FIXACOES)})")
    return TB.FIXACOES[fixacao][1]


def prop_cinta(m) -> str:
    """Propriedade LINK_CINTA (só U1) — a análise da cinta não usa os GDL; é o que o link mostra na árvore."""
    from nucleo.edicao.links_cargas import definir_prop_link
    if PROP not in m.props_link:
        definir_prop_link(m, PROP, [True, None, None, None, None, None])
    return PROP


def definir(m, k: int, fixacao: str = TB.FIXACAO_PADRAO, EA: float | None = None) -> dict:
    """Marca o link k como cinta. EA em N (None = padrão de cinta de poliéster)."""
    from nucleo.sap.modelo_sap import LINK_NULO
    if k not in m.links:
        raise ValueError(f"link {k} não existe")
    fator_modo(fixacao)
    EA = TB.EA_PADRAO if EA is None else float(EA)
    if not EA > 0:
        raise ValueError("a rigidez axial EA da cinta tem de ser maior que zero")
    if comprimento(m, k) < LINK_NULO:
        raise ValueError(f"link {m.nome_link(k)}: a cinta liga dois pontos afastados (nós no mesmo lugar não "
                         "formam cinta)")
    m.links[k]["prop"] = prop_cinta(m)
    m.links[k]["cinta"] = {"fixacao": fixacao, "EA": EA}
    return m.links[k]["cinta"]


def tirar(m, k: int):
    """Volta o link k a link comum (a propriedade fica a LINK_CINTA: só axial)."""
    m.links.get(k, {}).pop("cinta", None)


# ---- malha de cálculo -----------------------------------------------------------------------------------------
def montar(m, mod, mapa: dict, no_de) -> None:
    """Uma barra por cinta com A = EA / E (material 1 da malha) e flexão de um redondo maciço de mesma área (Ø ~2 a
    10 mm: momento desprezível). Sem rótula nas pontas de propósito: ponta presa só pela cinta e por um apoio rotulado
    ficaria com a rotação solta — o PyNite e o OpenSees param com "nó instável". no_de(junta) = nó da malha.
    mapa["cintas"] = {link: [elemento]}."""
    from nucleo.modelo import Barra, Material, Secao
    from nucleo.sap.modelo_sap import LINK_NULO
    mapa["cintas"] = {}
    if not cintas(m):
        return
    if not mod.materiais:
        mod.materiais.append(Material(1, "CINTA", 200000.0, 0.3, 0.0))
    E = mod.materiais[0].E
    for k in sorted(cintas(m)):
        lk = m.links[k]
        if comprimento(m, k) < LINK_NULO:                # nós no mesmo lugar: fica como link comum
            continue
        A = float(lk["cinta"]["EA"]) / E
        d = math.sqrt(4 * A / math.pi)                    # redondo maciço de mesma área: flexão desprezível
        I = math.pi * d ** 4 / 64
        mod.secoes.append(Secao(len(mod.secoes) + 1, f"CINTA {m.nome_link(k)}", A, I, I, 2 * I, 0.0, d ** 3 / 6,
                                d ** 3 / 6, 0.9 * A, 0.9 * A))   # área de corte finita: o Code_Aster recusa AY = 0
        mod.barras.append(Barra(len(mod.barras) + 1, no_de(lk["i"]), no_de(lk["j"]), len(mod.secoes), 1))
        mapa["cintas"][k] = [len(mod.barras)]


def envolver(executar, m, mapa: dict):
    """executar(modelo, combo, analise, motor) com as cintas iteradas (só tração), como os cabos."""
    from nucleo import cabos as CB
    cin = mapa.get("cintas") or {}
    return CB.envolver(executar, cin, {**TEXTOS_ITERACAO, "nome": m.nome_link})


# ---- resultados -----------------------------------------------------------------------------------------------
def tracao(proj, rod, k: int) -> float:
    """Força normal (N, tração > 0) da cinta k na rodada; frouxa = 0."""
    from nucleo.cabos import _axial
    _, mapa = proj.malha(rod.combo)
    els = (mapa.get("cintas") or {}).get(k)
    if not els or rod.final.esforcos is None:
        return 0.0
    return _axial(rod.final, els)


def comprimento_comercial(L_mm: float) -> float:
    """Comprimento de catálogo (m): o do link arredondado para cima a cada 0,5 m (mínimo 1 m)."""
    p = TB.PASSO_COMPRIMENTO
    L = max(float(L_mm) / 1e3, TB.COMPRIMENTO_MINIMO)
    return math.ceil(L / p - 1e-9) * p


def recomendar(T: float, fixacao: str) -> dict:
    """Cinta comercial para a tração característica T (N): WLL.req = T / M; a menor capacidade ≥ WLL.req.
    Acima da maior (10 t): sem cinta (especial = True)."""
    M = fator_modo(fixacao)
    req = max(float(T), 0.0) / M
    for cor, cap, tela in TB.CINTAS:
        wll = cap * TB.G * 1e3
        if req <= wll * (1 + 1e-9):
            return {"M": M, "wll_req": req, "cor": cor, "cap": cap, "wll": wll, "FU": req / wll, "tela": tela,
                    "especial": False}
    cor, cap, tela = TB.CINTAS[-1]
    wll = cap * TB.G * 1e3
    return {"M": M, "wll_req": req, "cor": None, "cap": None, "wll": None, "FU": req / wll, "tela": "#b71c1c",
            "especial": True}


def texto_cinta(r: dict) -> str:
    """'Amarela 3 t' ou o aviso de cinta especial."""
    if r["especial"]:
        return f"acima de {TB.CINTAS[-1][1]:g} t: cinta especial ou mais de uma"
    return f"{r['cor']} {r['cap']:g} t"


GAMA_F = 1.5                            # T_d = γF·T_k quando não há combinação de cálculo (EN 12811-1 10.3.2.1)


def de_calculo(m, combo: str) -> bool:
    """Combinação de cálculo (já majorada): Strength ou ENUnn da EN 12811-1 (aco None, mas γF = 1,5 nos fatores —
    erro de 16/dez: entrava como característica e a T k saía majorada). ENKnn, serviço e as demais = característica."""
    from nucleo.en12811_combos import CALC, eh_combo_en
    return (m.combos.get(combo) or {}).get("aco") == "Strength" or (eh_combo_en(combo) and combo.startswith(CALC))


def _maxima(proj, rods: list, k: int) -> tuple[float, str, list]:
    T, combo, frouxa = 0.0, "–", []
    for r in rods:
        t = tracao(proj, r, k)
        if t <= TOL_FROUXA:
            frouxa.append(r.combo)
        elif t > T:
            T, combo = t, r.combo
    return T, combo, frouxa


def resultados(proj, rodadas: list | None = None) -> list[dict]:
    """Por cinta: tração máx. característica T (N, só das combinações características — ENK, serviço, sem
    Strength/ENU), combinação, L (mm), ângulo, combinações em que ficou frouxa, a cinta recomendada e a tração de
    cálculo T_d (das combinações de cálculo; sem elas, γF·T). Só com combinações de cálculo: T = a maior delas (a
    favor da segurança, "so_resistencia")."""
    m = proj.sap
    ks = sorted(cintas(m))
    if not ks:
        return []
    rods = list(proj.rodadas.values()) if rodadas is None else list(rodadas)
    rods = [r for r in rods if r.analise != "flamb" and r.final.esforcos is not None]
    calc = [r for r in rods if de_calculo(m, r.combo)]
    caract = [r for r in rods if not de_calculo(m, r.combo)]
    out = []
    for k in ks:
        c = m.links[k]["cinta"]
        T, combo, frouxa = _maxima(proj, caract or calc, k)
        Td, combo_d, _ = _maxima(proj, calc, k) if calc else (GAMA_F * T, combo, [])
        L = comprimento(m, k)
        out.append({"link": k, "nome": m.nome_link(k), "fixacao": c["fixacao"], "EA": c["EA"], "L": L,
                    "angulo": angulo_vertical(m, k), "T": T, "combo": combo, "frouxa": frouxa, "T_d": Td,
                    "combo_d": combo_d, "so_resistencia": not caract, "comercial": comprimento_comercial(L),
                    **recomendar(T, c["fixacao"])})
    return out


COLUNAS = ["Link", "Fixação", "M", "L (mm)", "Ângulo c/ vertical (°)", "T k,máx (kN)", "Combinação da máx.",
           "Frouxa (comprimida) em", "WLL req (kN)", "Cinta recomendada", "WLL (kN)", "FU", "Comprimento comercial",
           "Observação"]


def tabela(proj, rodadas: list | None = None):
    """Tabela "Cintas" no formato das Tabelas de resultados (Ctrl+T): (nome, colunas, linhas), kN e mm."""
    lin = []
    for r in resultados(proj, rodadas):
        obs = []
        if r["especial"]:
            obs.append("acima de 10 t: cinta especial ou mais de uma")
        if r["so_resistencia"]:
            obs.append("só há combinação de resistência (majorada): a favor da segurança")
        lin.append([r["nome"], TB.FIXACOES[r["fixacao"]][0], r["M"], r["L"], r["angulo"], r["T"] / 1e3, r["combo"],
                    ", ".join(r["frouxa"]) or "não", r["wll_req"] / 1e3, texto_cinta(r),
                    r["wll"] / 1e3 if r["wll"] else "–", r["FU"], f"{r['comercial']:.1f} m".replace(".", ","),
                    "; ".join(obs) or "–"])
    return ("Cintas", list(COLUNAS), lin)


def linhas_log(proj, rodadas: list | None = None, opc=None) -> list[str]:
    """Resumo para o log: uma linha por cinta (força na unidade escolhida) e a nota do fabricante."""
    from nucleo.grafico import UNIDADES
    un = opc.unidade("forca") if opc is not None else "kN"
    f = UNIDADES["forca"][un]
    out = []
    for r in resultados(proj, rodadas):
        fr = f"; frouxa em {', '.join(r['frouxa'])}" if r["frouxa"] else ""
        out.append(f"Cinta {r['nome']}: T k,máx = {r['T'] / 1e3 * f:.3g} {un} ({r['combo']}), "
                   f"L = {r['L'] / 1e3:.2f} m, {r['angulo']:.0f}° c/ vertical{fr} → WLL req = "
                   f"{r['wll_req'] / 1e3 * f:.3g} {un} (M = {r['M']:g}): {texto_cinta(r)}"
                   + ("" if r["especial"] else f", FU = {r['FU']:.2f}, {r['comercial']:.1f} m".replace(".", ",")))
    if out:
        out.append("Cintas: " + TB.NOTA)
    return out


def rotulo_vista(r: dict, opc=None) -> str:
    """Texto do rótulo da cinta na vista 3D: 'T = 12,3 kN — Amarela 3 t'."""
    from nucleo.grafico import UNIDADES
    un = opc.unidade("forca") if opc is not None else "kN"
    if r["T"] <= TOL_FROUXA:
        return "cinta frouxa"
    v = f"{r['T'] / 1e3 * UNIDADES['forca'][un]:.3g}".replace(".", ",")
    return f"T = {v} {un} — {texto_cinta(r)}"


# ---- gravação (.$2k) e SAP2000 --------------------------------------------------------------------------------
def linhas_s2k(m) -> list[dict]:
    return [{"Link": m.nome_link(k), "Fixacao": m.links[k]["cinta"]["fixacao"], "EA": float(m.links[k]["cinta"]["EA"])}
            for k in sorted(cintas(m))]


def ler_s2k(m, linhas: list[dict] | None):
    """Volta as cintas gravadas: link Hook "CINTA_<link>" do SAP2000 → link-cinta com LINK_CINTA (tira o aviso)."""
    if not linhas:
        return
    def nome(v) -> str:                                 # o leitor devolve "Link=1" como 1.0
        return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v).strip()
    por_nome = {nome(v): k for k, v in m.rotulos.get("links", {}).items()} or {nome(k): k for k in m.links}
    for r in linhas:
        k = por_nome.get(nome(r.get("Link", "")))
        if k is None or k not in m.links:
            continue
        hook = m.links[k].get("prop")
        fix = str(r.get("Fixacao", TB.FIXACAO_PADRAO))
        try:
            definir(m, k, fix if fix in TB.FIXACOES else TB.FIXACAO_PADRAO, float(r.get("EA") or TB.EA_PADRAO))
        except ValueError:
            continue
        if hook and hook.startswith("CINTA_") and not any(lk.get("prop") == hook for lk in m.links.values()):
            m.props_link.pop(hook, None)
            m.avisos = [a for a in getattr(m, "avisos", []) if not a.startswith(f"link {hook} ")]


def prop_hook(m, k) -> str:
    return f"CINTA_{m.nome_link(k)}"


def tabelas_hook(m) -> tuple[list[tuple[str, str]], list[dict]]:
    """Para o SAP2000: (link → propriedade Hook), linhas do 06 - HOOK (U1 só tração, rigidez EA/L, abertura 0)."""
    atrib, linhas = [], []
    for k in sorted(cintas(m)):
        p, kk = prop_hook(m, k), float(m.links[k]["cinta"]["EA"]) / comprimento(m, k)
        atrib.append((k, p))
        linhas.append({"Link": p, "DOF": "U1", "Fixed": False, "NonLinear": True, "TransKE": kk, "TransCE": 0.0,
                       "TransK": kk, "TransOpen": 0.0})
    return atrib, linhas


def aviso_sap(m) -> str | None:
    """Aviso ao gravar: como o SAP2000 trata o Hook."""
    if not cintas(m):
        return None
    return (f"{len(cintas(m))} link(s)-cinta gravado(s) para o SAP2000 como link Hook (só tração, rigidez EA/L): no "
            "SAP2000 o Hook só trabalha à tração em caso de carga NÃO LINEAR; em caso linear vale a rigidez efetiva "
            "(tração e compressão)")
