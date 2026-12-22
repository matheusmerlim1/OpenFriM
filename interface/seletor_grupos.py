"""Grupos do seletor de perfil (interface/seletor_perfil.py), sem Qt: Tipo › Norma/família › tamanhos (catálogo,
perfis paramétricos da treliça e seções do modelo), e o índice nome → (nível 1, nível 2) que posiciona os combos."""
from __future__ import annotations

import re
from fractions import Fraction

from nucleo import trelica_perfis as TP

NO_MODELO = "No modelo"
PARAM = "Paramétrico (pol./mm)"
TUBO, CAIXAO, L, L2, L2U, U, I, T, CHATA, BARRA, COMPOSTO, CONCRETO, OUTROS = (
    "Tubo redondo", "Tubo quadrado/retangular", "Cantoneira (L)", "Dupla cantoneira (2L)",
    "2 cantoneiras soldadas em U (2LU)", "U / C (canal)",
    "I / W / H", "Tê (T)", "Chata / barra retangular", "Barra redonda", "Composto (soldado)",
    "Concreto armado", "Outros")
TIPOS = (TUBO, CAIXAO, L, L2, L2U, U, I, T, CHATA, BARRA, COMPOSTO, CONCRETO, OUTROS)
DA_FORMA = {"Pipe": TUBO, "Box": CAIXAO, "L": L, "C": U, "I": I, "T": T, "R": CHATA, "O": BARRA}       # catálogo
DO_SHAPE = {"Pipe": TUBO, "Box/Tube": CAIXAO, "Angle": L, "Double Angle": L2, "Channel": U, "I/Wide Flange": I,
            "Tee": T, "Rectangular": CHATA, "Circle": BARRA}                                              # SAP2000
DA_FAMILIA = {"TUBO": TUBO, "RHS": CAIXAO, "SHS": CAIXAO, "L": L, "2L": L2, "2LU": L2U, "U": U, "CHATA": CHATA,
              "BARRA": BARRA}
ORDEM_ORG = ("AISC", "Gerdau", "ArcelorMittal", "DIN 1025")
_CACHE: dict = {}


def pol(x: float) -> str:
    """Polegadas no formato dos nomes paramétricos: 1.5 → '1.1/2"', 0.125 → '1/8"', 3 → '3"'."""
    f = Fraction(x).limit_denominator(64)
    inteiro, resto = divmod(f, 1)
    if not resto:
        return f'{int(inteiro)}"'
    fr = f"{resto.numerator}/{resto.denominator}"
    return f'{int(inteiro)}.{fr}"' if inteiro else f'{fr}"'


def parametricos() -> list[str]:
    """Tamanhos paramétricos usuais (polegadas e mm), por família — a lista do seletor; qualquer outro se digita."""
    ts = (1 / 8, 3 / 16, 1 / 4, 5 / 16, 3 / 8, 1 / 2)
    out = []
    for b in (3 / 4, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6):
        for t in ts:
            if t <= b / 4 + 1e-9:
                out += [f"L {pol(b)}x{pol(t)}", f"2L {pol(b)}x{pol(t)}", f"2LU {pol(b)}x{pol(t)}"]
    for d, b in ((2, 1), (3, 1.5), (4, 1.5), (4, 2), (5, 2), (6, 2), (6, 3), (8, 2.5), (8, 3), (10, 3)):
        out += [f"U {pol(d)}x{pol(b)}x{pol(t)}" for t in ts[:4] if t <= b / 4 + 1e-9]
    out += [f"SHS {b}x{t:g}" for b in (20, 25, 30, 40, 50, 60, 70, 80, 100) for t in (2, 3, 4, 5, 6) if t <= b / 8]
    out += [f"RHS {d}x{b}x{t:g}" for d, b in ((40, 20), (50, 30), (60, 40), (80, 40), (100, 50), (120, 60),
                                                 (150, 100)) for t in (2, 3, 4, 5, 6) if t <= b / 8]
    out += [f"TUBO {d}x{t:g}" for d, t in ((21.3, 2.6), (26.7, 2.9), (33.4, 3.4), (42.2, 3.6), (48.3, 3.2),
                                           (48.3, 3.7), (60.3, 3.9), (73, 5.2), (88.9, 5.5), (114.3, 6))]
    out += [f"CHATA {b}x{t}" for b in (25, 32, 38, 50, 63, 75, 100) for t in (3, 5, 6, 8, 10, 12) if t <= b / 3]
    out += [f"BARRA {pol(d)}" for d in (3 / 8, 1 / 2, 5 / 8, 3 / 4, 1)]
    out += [n for n in TP.EXEMPLOS if n not in out]
    return out


def _chave_param(nome: str) -> tuple:
    p = TP.parametrico(nome)
    v = p[1] if p else {}
    return (v.get("d", 0), v.get("bf", 0), v.get("t", 0), v.get("g", 0), nome)


def _chave_familia(fam: str) -> tuple:
    m = re.search(r"\((.+)\)", fam)
    org = m.group(1) if m else fam
    return (ORDEM_ORG.index(org) if org in ORDEM_ORG else len(ORDEM_ORG), "SOLIDWORKS" in org, fam.lower())


def _do_catalogo() -> dict:
    """{tipo: {família: [nomes]}} do catálogo + paramétricos (guardado: o catálogo não muda durante o uso)."""
    from nucleo.modelador import catalogo
    cat = catalogo()
    if _CACHE.get("id") == id(cat) and _CACHE.get("n") == len(cat):
        return _CACHE["g"]
    por: dict = {}
    for nome, c in cat.items():
        tipo = COMPOSTO if c.get("Composto") else DA_FORMA.get(c.get("forma"), OUTROS)
        por.setdefault(tipo, {}).setdefault(c.get("familia", "Catálogo"), []).append(
            ((c.get("d", 0) or 0, c.get("bf", 0) or 0, c.get("A", 0) or 0), nome))
    par: dict = {}
    for n in sorted(parametricos(), key=_chave_param):
        par.setdefault(DA_FAMILIA[TP.parametrico(n)[0]], []).append(n)
    g = {}
    for tipo in TIPOS:
        fams = {PARAM: par[tipo]} if tipo in par else {}
        for fam in sorted(por.get(tipo, {}), key=_chave_familia):
            fams[fam] = [n for _, n in sorted(por[tipo][fam])]
        if fams:
            g[tipo] = fams
    _CACHE.update(id=id(cat), n=len(cat), g=g)
    return g


def grupos_por_tipo(m=None) -> dict:
    """{tipo: {norma/família: [nomes em ordem crescente]}}: "No modelo" (seções do modelo daquele tipo) primeiro,
    depois os paramétricos da treliça e as famílias do catálogo (AISC, Gerdau, ArcelorMittal, DIN, as outras)."""
    base = _do_catalogo()
    mod: dict = {}
    for nome, s in (getattr(m, "secoes", None) or {}).items():
        p = TP.parametrico(str(s.get("Perfil") or ""))         # 2LU é "Channel" no SAP, mas fica no tipo dela
        tipo = (CONCRETO if s.get("Concreto") else COMPOSTO if s.get("Composto") else DA_FAMILIA[p[0]] if p is not None and p[0] == "2LU"
                else DO_SHAPE.get(str(s.get("Shape", "")), OUTROS))
        mod.setdefault(tipo, []).append(((float(s.get("t3", 0) or 0), float(s.get("Area", 0) or 0)), nome))
    g = {}
    for tipo in TIPOS:
        fams = {NO_MODELO: [n for _, n in sorted(mod[tipo])]} if tipo in mod else {}
        fams.update(base.get(tipo, {}))
        if fams:
            g[tipo] = fams
    return g


def indice(grupos: dict) -> dict:
    """Nome → (nível 1, nível 2) — o grupo do catálogo ganha do "No modelo"; também por maiúsculas, pelo nome
    canônico do paramétrico e, para paramétrico digitado fora da lista, pela família (U, L, 2L…)."""
    nomes: dict = {}
    for g, subs in grupos.items():
        for s, ns in subs.items():
            modelo = NO_MODELO in (g, s)
            for n in ns:
                if n not in nomes or (not modelo and NO_MODELO in nomes[n]):
                    nomes[n] = (g, s)
    upper = {n.upper(): n for n in nomes}
    can, fam = {}, {}
    for n, (g, s) in nomes.items():
        p = TP.parametrico(n)
        if p is not None:
            c = TP.canonico(n)
            if c not in can or NO_MODELO in can[c]:
                can[c] = (g, s)
            if NO_MODELO not in (g, s):
                fam.setdefault(p[0], (g, s))
    return {"nome": nomes, "upper": upper, "can": can, "fam": fam}


def localizar(onde: dict, nome: str) -> tuple[str, str, str] | None:
    """(nível 1, nível 2, nome a mostrar) do nome; None se não cabe em nenhum grupo."""
    if not nome or not onde:
        return None
    n = nome if nome in onde["nome"] else onde["upper"].get(nome.upper())
    if n is not None and NO_MODELO not in onde["nome"][n]:
        return (*onde["nome"][n], n)
    p = TP.parametrico(nome)
    pos = (onde["can"].get(TP.canonico(nome)) or onde["fam"].get(p[0])) if p is not None else None
    if pos is None and n is not None:                           # só no modelo (ex. importado do SOLIDWORKS)
        pos, nome = onde["nome"][n], n
    return (*pos, nome) if pos else None
