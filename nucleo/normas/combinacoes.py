"""Combinações de carga geradas a partir do tipo (DesignType do SAP2000) de cada padrão, por norma.

Valores tirados do texto das normas no acervo do Projeto Uva (dados/textos):
- ABNT NBR 8800:2008, 4.7.7.2.1 (combinações últimas normais), Tabela 1 (γg, γq) e Tabela 2 (ψ0);
- DNV-OS-C101, Sec.2 1.3.3.2 Tabela 1 (γf das combinações a e b do ULS);
- API RP 2A-WSD, 5.2.2 Tabela 5.1 (condições 1 a 4, cargas sem fator) e 6.1.2 (acréscimo de 1/3 com ambiental de projeto);
- AISC ASD 1989, A5.2 (acréscimo de 1/3 com vento ou sismo).
AISC 360 (B2) manda usar as combinações do código de obras ou da ASCE/SEI 7, que não está no acervo → sem gerador.

Categorias: G permanente (Dead, Super Dead), Q variável (Live, Other…), E ambiental (Wind, Wave, Quake…),
T temperatura. Cada padrão E é uma ALTERNATIVA (direções de vento/onda não se somam): entra um por combinação.
"""
from __future__ import annotations

from dataclasses import dataclass, field

CATEGORIA = {
    "dead": "G", "super dead": "G", "prestress": "G",
    "live": "Q", "reduce live": "Q", "roof live": "Q", "snow": "Q", "other": "Q", "notional": "Q", "move": "Q",
    "braking": "Q", "construction": "Q", "pattern live": "Q", "ice": "Q", "rain": "Q", "dead manufacturer": "G",
    "wind": "E", "wave": "E", "quake": "E", "wind on live load": "E",
    "temperature": "T", "temperature gradient": "T",
}
TIPOS_SAP = ["Dead", "Super Dead", "Live", "Reduce Live", "Roof Live", "Snow", "Wind", "Wave", "Quake", "Temperature",
             "Other"]


def categoria(tipo: str, peso_proprio: float = 0.0) -> str:
    t = (tipo or "").strip().lower()
    if not t:
        return "G" if peso_proprio else "Q"
    return CATEGORIA.get(t, "Q")


@dataclass
class Combinacao:
    nome: str
    casos: list                       # [(padrão, fator)]
    mais_um_terco: bool = False       # tensões admissíveis × 4/3 (ASD 89 A5.2 / API 6.1.2)
    descricao: str = ""
    majorada: bool | None = None      # já é de cálculo (ELU)? (concreto/sapata não aplicam γf = 1,4 de novo)


@dataclass
class Geracao:
    combos: list = field(default_factory=list)
    avisos: list = field(default_factory=list)


def _grupos(padroes: dict) -> dict:
    """{nome: Padrao} → {'G': [(nome, tipo)], 'Q': [...], 'E': [...], 'T': [...]}"""
    g = {"G": [], "Q": [], "E": [], "T": []}
    for nm, p in padroes.items():
        tipo = getattr(p, "tipo", "") or ("Dead" if getattr(p, "peso_proprio", 0.0) else "")   # sem tipo + peso próprio
        g[categoria(tipo)].append((nm, tipo))
    return g


def _limpa(casos):
    out = {}
    for p, f in casos:
        if abs(f) > 1e-12:
            out[p] = round(out.get(p, 0.0) + f, 6)
    return tuple(sorted(out.items()))


def _numerar(prefixo: str, lista: list[Combinacao], majorada: bool | None = None) -> list[Combinacao]:
    vistos, out = set(), []
    for c in lista:
        if c.majorada is None:
            c.majorada = majorada
        k = (_limpa(c.casos), c.mais_um_terco)
        if not k[0] or k in vistos:
            continue
        vistos.add(k)
        c.casos = list(k[0])
        out.append(c)
    for i, c in enumerate(out, 1):
        c.nome = f"{prefixo}{i:02d}"
    return out


# ---------------------------------------------------------------- NBR 8800:2008

NBR_GAMA_G = {"dead": 1.25, "super dead": 1.50}       # Tab. 1, normais: peso próprio de estruturas metálicas;
#                                                       peso próprio de elementos construtivos em geral e equipamentos
NBR_GAMA_G_OUTROS = 1.50
NBR_GAMA_G_FAVORAVEL = 1.00                           # Tab. 1, valores entre parênteses
NBR_Q = {"wind": (1.40, 0.6), "temperature": (1.20, 0.6)}   # Tab. 1 (γq) e Tab. 2 (ψ0)
NBR_Q_USO = 1.50                                      # Tab. 1: demais ações variáveis, incluindo uso e ocupação
NBR_PSI0_USO = {"0,5 — sem predominância de pesos/equipamentos fixos": 0.5,
                "0,7 — com predominância de pesos/equipamentos fixos": 0.7,
                "0,8 — bibliotecas, depósitos, oficinas, coberturas": 0.8}   # Tab. 2


def nbr8800(padroes: dict, psi0_uso: float = 0.7, prefixo: str = "NBR") -> Geracao:
    """4.7.7.2.1: Fd = Σ γg FG + γq1 FQ1 + Σ γqj ψ0j FQj — cada variável é a principal uma vez; com vento, também
    as permanentes favoráveis (γg = 1,00)."""
    g = _grupos(padroes)
    ger = Geracao()
    if g["E"] and any(t.lower() in ("wave", "quake") for _, t in g["E"]):
        ger.avisos.append("NBR 8800: onda/sismo tratados como variáveis com γq 1,50, ψ0 0,7 (a norma não os cobre "
                          "nas combinações normais — revise).")

    def gq(tipo):
        return NBR_Q.get(tipo.lower(), (NBR_Q_USO, psi0_uso))

    lista = []
    for vento in [None] + g["E"]:
        variaveis = g["Q"] + g["T"] + ([vento] if vento else [])
        for fav in ((False, True) if vento else (False,)):
            perm = [(p, NBR_GAMA_G_FAVORAVEL if fav else NBR_GAMA_G.get(t.lower(), NBR_GAMA_G_OUTROS)) for p, t in g["G"]]
            if not variaveis:
                lista.append(Combinacao("", perm, descricao="só permanentes"))
                continue
            for princ in variaveis:
                casos = list(perm)
                for p, t in variaveis:
                    y, psi = gq(t)
                    casos.append((p, y if (p, t) == princ else y * psi))
                desc = f"principal {princ[0]}" + (", permanentes favoráveis" if fav else "")
                lista.append(Combinacao("", casos, descricao=desc))
    ger.combos = _numerar(prefixo, lista, majorada=True)
    return ger


# ---------------------------------------------------------------- DNV-OS-C101

DNV_A = {"G": 1.2, "Q": 1.2, "E": 0.7, "T": 1.0}     # Tab. 1 a)  (G e Q 1,3 se as cargas não forem bem definidas — nota 1)
DNV_B = {"G": 1.0, "Q": 1.0, "E": 1.2, "T": 1.0}     # Tab. 1 b)  (E 1,15 em unidade desabitada/evacuada — nota 3)


def dnv_c101(padroes: dict, gama_gq_a: float = 1.2, gama_e_b: float = 1.2, prefixo: str = "DNV") -> Geracao:
    """ULS a) 1,2G + 1,2Q + 0,7E + 1,0D; b) 1,0G + 1,0Q + γE·E + 1,0D. Nota 2: em a) usar 1,0 para G e Q se isso der
    efeito maior → gera também a) com G, Q = 1,0. Q também nulo nas combinações com E (sobrecarga mínima)."""
    g = _grupos(padroes)
    ger = Geracao()
    lista = []
    alts = [None] + g["E"]
    for amb in alts:
        for gq, nome_a in ((gama_gq_a, "a)"), (1.0, "a) nota 2")):
            if nome_a == "a) nota 2" and amb is None:
                continue
            for com_q in ((True, False) if amb else (True,)):
                casos = [(p, gq) for p, _ in g["G"]] + [(p, gq if com_q else 0.0) for p, _ in g["Q"]]
                casos += [(p, DNV_A["T"]) for p, _ in g["T"]]
                if amb:
                    casos.append((amb[0], DNV_A["E"]))
                lista.append(Combinacao("", casos, descricao=f"ULS {nome_a}" + ("" if com_q else ", Q = 0")))
        if amb:
            for com_q in (True, False):
                casos = [(p, DNV_B["G"]) for p, _ in g["G"]] + [(p, DNV_B["Q"] if com_q else 0.0) for p, _ in g["Q"]]
                casos += [(p, DNV_B["T"]) for p, _ in g["T"]] + [(amb[0], gama_e_b)]
                lista.append(Combinacao("", casos, descricao="ULS b)" + ("" if com_q else ", Q = 0")))
    if not g["E"]:
        ger.avisos.append("DNV-OS-C101: sem padrão ambiental (Wind/Wave) — só a combinação a).")
    ger.combos = _numerar(prefixo, lista, majorada=True)
    return ger


# ---------------------------------------------------------------- tensões admissíveis (API RP 2A-WSD, AISC ASD 89)

def tensoes_admissiveis(padroes: dict, prefixo: str = "WSD", norma: str = "API RP 2A-WSD") -> Geracao:
    """Cargas sem fator. API Tab. 5.1: ambiental com sobrecarga máxima (1, 3) e mínima (2, 4); 1/3 nas combinações
    com ambiental de projeto (6.1.2) — o programa não distingue ambiental de operação da de projeto: todas as
    combinações com E saem com 1/3 (desmarque as de operação). AISC ASD 89 A5.2: 1/3 com vento ou sismo."""
    g = _grupos(padroes)
    ger = Geracao()
    perm = [(p, 1.0) for p, _ in g["G"]]
    var = [(p, 1.0) for p, _ in g["Q"] + g["T"]]
    lista = [Combinacao("", perm + var, descricao="permanente + sobrecarga máxima, sem ambiental")]
    for amb in g["E"]:
        lista.append(Combinacao("", perm + var + [(amb[0], 1.0)], True, "ambiental + sobrecarga máxima"))
        if var:
            lista.append(Combinacao("", perm + [(amb[0], 1.0)], True, "ambiental + sobrecarga mínima (nula)"))
    if g["E"]:
        ger.avisos.append(f"{norma}: o acréscimo de 1/3 foi marcado em todas as combinações com carga ambiental; "
                          "desmarque as de condição de OPERAÇÃO (só a ambiental de PROJETO tem o acréscimo).")
    ger.combos = _numerar(prefixo, lista, majorada=False)
    return ger


def sem_gerador(norma: str):
    def f(padroes: dict, **_):
        return Geracao(avisos=[f"{norma}: as combinações são as do código de obras aplicável ou da ASCE/SEI 7 (AISC "
                               "360 B2), que não está no acervo — monte-as na aba Combinações."])
    f.sem_gerador = True
    return f


def tipos_faltando(padroes: dict) -> list[str]:
    """Padrões sem DesignType (a categoria foi deduzida: peso próprio → G, senão Q)."""
    return [nm for nm, p in padroes.items() if not (getattr(p, "tipo", "") or "").strip()]


# ---------------------------------------------------------------- sugestão: como cada padrão entra (texto)

NOME_CATEGORIA = {"G": "permanente", "Q": "variável", "E": "ambiental (vento/onda/sismo — uma por combinação)",
                  "T": "temperatura"}


def _f(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def explicar(norma: str, padroes: dict, **parametros) -> list[str]:
    """Uma linha por padrão: tipo → categoria e fatores que a norma dá a ele; mais a regra da norma (item)."""
    g = _grupos(padroes)
    linhas = []
    n = norma.upper()
    for cat in ("G", "Q", "T", "E"):
        for nm, tipo in g[cat]:
            t = (tipo or "").lower()
            base = f"{nm} ({tipo or 'sem tipo'}) → {NOME_CATEGORIA[cat]}"
            if n.startswith("NBR"):
                if cat == "G":
                    y = NBR_GAMA_G.get(t, NBR_GAMA_G_OUTROS)
                    det = (f"γg = {_f(y)} (Tab. 1; {_f(NBR_GAMA_G_FAVORAVEL)} quando favorável, nas combinações "
                           "com vento)")
                else:
                    y, psi = NBR_Q.get(t, (NBR_Q_USO, parametros.get("psi0_uso", 0.7)))
                    det = f"γq = {_f(y)} (Tab. 1); ψ0 = {_f(psi)} (Tab. 2) quando não é a principal → {_f(round(y * psi, 4))}"
            elif n.startswith("DNV"):
                a = parametros.get("gama_gq_a", DNV_A["G"])
                b = parametros.get("gama_e_b", DNV_B["E"])
                fa = {"G": a, "Q": a, "E": DNV_A["E"], "T": DNV_A["T"]}[cat]
                fb = {"G": DNV_B["G"], "Q": DNV_B["Q"], "E": b, "T": DNV_B["T"]}[cat]
                det = f"γf = {_f(fa)} na a) e {_f(fb)} na b) (Sec.2 Tab. 1)"
            else:
                det = "fator 1,0 (cargas sem majoração)" + (" — com +1/3 nas tensões admissíveis" if cat == "E" else "")
            linhas.append(f"{base}: {det}")
    if n.startswith("NBR"):
        linhas.append("Regra (NBR 8800, 4.7.7.2.1): Fd = Σ γg·FG + γq1·FQ1 + Σ γqj·ψ0j·FQj — cada variável é a "
                      "principal uma vez; com vento, repete com as permanentes favoráveis (γg = 1,00).")
    elif n.startswith("DNV"):
        linhas.append("Regra (DNV-OS-C101, Sec.2 1.3.3.2): ULS a) G, Q altos e ambiental reduzida; ULS b) ambiental "
                      "dominante. Nota 2: a) também com G, Q = 1,0; com ambiental, também Q = 0.")
    elif n.startswith("API"):
        linhas.append("Regra (API RP 2A-WSD, 5.2.2 Tab. 5.1): permanente + sobrecarga, com e sem cada ambiental "
                      "(sobrecarga máxima e mínima); +1/3 só com ambiental de PROJETO (6.1.2).")
    elif "ASD" in n:
        linhas.append("Regra (AISC ASD 1989, A5.2): cargas de serviço; +1/3 nas tensões admissíveis com vento ou sismo.")
    return linhas
