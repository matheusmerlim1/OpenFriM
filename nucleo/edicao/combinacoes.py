"""Combinações de cargas: definir, fórmula e casos gerados."""
from __future__ import annotations
import re
from nucleo.edicao.constantes import TIPOS_COMBO


def definir_combinacao(m, nome: str, casos, tipo: str = "Linear Add", aco: bool = True,
                       antigo: str | None = None, majorada: bool | None = None) -> str:
    """Cria ou edita a combinação (como Define › Load Combinations do SAP2000). casos = [(padrão ou combinação,
    fator)]; antigo = nome anterior (renomear: as combinações que a usam passam a usar o nome novo); majorada =
    marca "combinação já majorada (ELU)" (None = mantém a que tinha; nucleo.combos_majoradas). Devolve o nome."""
    from nucleo.conversor_sap import expandir
    nome = (nome or "").strip()
    if not nome:
        raise ValueError("dê um nome à combinação")
    if any(c in nome for c in ' "'):
        raise ValueError("o nome da combinação não pode ter espaço nem aspas (SAP2000)")
    if nome in m.padroes:
        raise ValueError(f"já existe um padrão de carga chamado '{nome}'")
    if nome != antigo and nome in m.combos:
        raise ValueError(f"já existe a combinação '{nome}'")
    if tipo not in TIPOS_COMBO:
        raise ValueError(f"tipo de combinação inválido: {tipo}")
    casos = [(str(p), float(f)) for p, f in casos if float(f) != 0.0]
    if not casos:
        raise ValueError("escolha ao menos uma carga com fator diferente de zero")
    for p, _ in casos:
        if p not in m.padroes and p not in m.combos and p not in m.casos:
            raise ValueError(f"'{p}' não é padrão de carga nem combinação")
        if p in (nome, antigo):
            raise ValueError("a combinação não pode conter ela mesma")
    velho = m.combos.pop(antigo, None) if antigo else None
    novo = {"tipo": tipo, "aco": "Strength" if aco else None, "casos": casos}
    if majorada is None and velho is not None:
        majorada = velho.get("majorada")
    if majorada is not None:
        novo["majorada"] = bool(majorada)
    m.combos[nome] = novo
    try:
        if tipo == "Linear Add":
            expandir(m, nome)                         # circular (A contém B que contém A)?
    except ValueError as e:
        if "circular" in str(e):                      # outros motivos (caso não linear dentro): fica só gravada
            del m.combos[nome]
            if antigo:
                m.combos[antigo] = velho
            raise ValueError(str(e)) from None
    if antigo and antigo != nome:
        for c in m.combos.values():
            c["casos"] = [(nome if p == antigo else p, f) for p, f in c["casos"]]
    return nome


def formula_combinacao(casos) -> str:
    """'1,2·DEAD + 1,6·LIVE − 0,5·VENTO'."""
    out = []
    for k, (p, f) in enumerate(casos):
        s = f"{abs(f):g}".replace(".", ",")
        sinal = ("− " if f < 0 else "+ ") if k else ("−" if f < 0 else "")
        out.append(f"{sinal}{s}·{p}")
    return " ".join(out) or "—"


MAX_CASOS = 256


PADRAO_CASO = re.compile(r"^L\d+$")


def combinacoes_das_cargas(fatores: dict, sempre=()) -> list[list[tuple[str, float]]]:
    """Todas as combinações das cargas: as de `sempre` (peso próprio, permanentes) entram em todas; as outras entram
    em todos os arranjos possíveis (uma, duas… todas juntas), com o fator de cada uma. Ordem: menos cargas primeiro."""
    from itertools import combinations
    ordem = [p for p in fatores if fatores[p] != 0]
    fixas = [p for p in ordem if p in set(sempre)]
    var = [p for p in ordem if p not in set(sempre)]
    if 2 ** len(var) > MAX_CASOS:
        raise ValueError(f"{len(var)} cargas variáveis dariam {2 ** len(var) - 1} casos — marque mais cargas como "
                         f"'sempre' ou desmarque algumas (máximo {MAX_CASOS})")
    out = []
    for n in range(0 if fixas else 1, len(var) + 1):
        for grupo in combinations(var, n):
            sel = set(fixas) | set(grupo)
            out.append([(p, float(fatores[p])) for p in ordem if p in sel])
    return out


def gerar_casos(m, fatores: dict, sempre=(), substituir: bool = True, aco: bool = True) -> list[str]:
    """Cria L1, L2, L3… = combinações das cargas (combinacoes_das_cargas). substituir: apaga antes os L<n> que
    nenhuma outra combinação usa. Combinação igual a uma que já existe não é repetida. Devolve os nomes criados."""
    for p in fatores:
        if p not in m.padroes:
            raise ValueError(f"'{p}' não é padrão de carga")
    lista = combinacoes_das_cargas(fatores, sempre)
    if not lista:
        raise ValueError("escolha ao menos uma carga com fator diferente de zero")
    if substituir:
        usados = {p for c in m.combos.values() for p, _ in c["casos"]}
        for nome in [c for c in m.combos if PADRAO_CASO.match(c) and c not in usados]:
            del m.combos[nome]
    existentes = {tuple(sorted(c["casos"])) for c in m.combos.values()}
    nomes, k = [], 1
    for casos in lista:
        if tuple(sorted(casos)) in existentes:
            continue
        while f"L{k}" in m.combos or f"L{k}" in m.padroes:
            k += 1
        nomes.append(definir_combinacao(m, f"L{k}", casos, aco=aco))
        existentes.add(tuple(sorted(casos)))
    return nomes
