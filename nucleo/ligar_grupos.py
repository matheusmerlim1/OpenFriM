"""Grupos de tubos que NÃO se ligam entre si (pedido de 16/dez, andaime real): o braço novo (um componente do
SOLIDWORKS) só encosta nos tubos da torre (outro componente), sem abraçadeira — o braço é preso por grampo de viga
(beam clamp) na mesa de uma viga de aço existente. nucleo.ligar_tubos.ligar liga todo par de tubos encostados; com
isto, por grupo do modelo (m.grupos, os grupos do SAP2000 — ex.: um por componente):

- "só dentro do grupo": os tubos do grupo só se ligam a tubos do mesmo grupo (m.verificacao["LigarSoDentro"] =
  "G1;G2");
- "não ligar com": pares de grupos que não se ligam (m.verificacao["NaoLigar"] = "G1|G2;G3|G4").

Sem nada marcado (padrão), tudo se liga como antes. A configuração vai para o .$2k na tabela própria de verificação.

apoios_grampo: onde um tubo do grupo cruza a mesa de uma barra de aço que não é tubo (perfil I, U, cantoneira…),
um nó no tubo com apoio ROTULADO (U1 U2 U3 presos, giros livres) — o grampo de viga."""
from __future__ import annotations

import numpy as np

CHAVE_DENTRO, CHAVE_NAO = "LigarSoDentro", "NaoLigar"
FOLGA = 10.0                     # mm além de (Ø do tubo + altura do perfil)/2 para contar como apoiado na mesa


def _lista(m, chave: str) -> list[str]:
    return [x for x in str((getattr(m, "verificacao", None) or {}).get(chave, "") or "").split(";") if x.strip()]


def so_dentro(m) -> set[str]:
    return set(_lista(m, CHAVE_DENTRO))


def nao_ligar(m) -> set[frozenset]:
    return {frozenset(p.split("|")) for p in _lista(m, CHAVE_NAO) if p.count("|") == 1}


def definir_so_dentro(m, grupo: str, sim: bool = True) -> None:
    """Liga/desliga "ligação só dentro do grupo" para o grupo (precisa existir em m.grupos)."""
    if grupo not in m.grupos:
        raise ValueError(f"grupo '{grupo}' não existe")
    g = (so_dentro(m) | {grupo}) if sim else (so_dentro(m) - {grupo})
    m.verificacao[CHAVE_DENTRO] = ";".join(sorted(g))


def definir_nao_ligar(m, g1: str, g2: str, sim: bool = True) -> None:
    """Marca (ou desmarca) que os tubos do grupo g1 não se ligam aos do g2."""
    for g in (g1, g2):
        if g not in m.grupos:
            raise ValueError(f"grupo '{g}' não existe")
    if g1 == g2 or any(x in g for g in (g1, g2) for x in "|;"):
        raise ValueError("escolha dois grupos diferentes (nomes sem | nem ;)")
    pares = nao_ligar(m)
    pares = (pares | {frozenset((g1, g2))}) if sim else (pares - {frozenset((g1, g2))})
    m.verificacao[CHAVE_NAO] = ";".join(sorted("|".join(sorted(p)) for p in pares))


def filtro(m, barras_dos_tubos: list) -> callable:
    """ok(k1, k2) → o par de tubos (índices em barras_dos_tubos = [barras de cada tubo]) pode ganhar abraçadeira."""
    dentro, nao = so_dentro(m), nao_ligar(m)
    if not dentro and not nao:
        return lambda k1, k2: True
    de = {}
    for g, fs in m.grupos.items():
        for f in fs:
            de.setdefault(f, set()).add(g)
    gs = [set().union(*(de.get(f, set()) for f in fs)) if fs else set() for fs in barras_dos_tubos]

    def ok(k1, k2):
        a, b = gs[k1], gs[k2]
        if any((g in a) != (g in b) for g in dentro):
            return False
        return not any(frozenset((x, y)) in nao for x in a for y in b if x != y)
    return ok


def _aco(m, f) -> bool:
    s = m.secoes.get(m.barras[f]["secao"], {})
    from nucleo.ligar_tubos import eh_ligacao
    return str(s.get("Shape", "")) not in ("Pipe", "Circle", "") and not eh_ligacao(m, f) and not m.barras[f].get("cabo")


def apoios_grampo(m, grupo: str, folga: float = FOLGA, tol: float = 1.0) -> list[int]:
    """Nós com apoio rotulado (grampo de viga) onde os tubos do grupo cruzam a mesa de uma barra de aço (perfil que não
    é tubo, fora do grupo): eixos a até (Ø + altura do perfil)/2 + folga, no trecho dos dois. Devolve os nós."""
    from nucleo import abracadeiras as AB
    from nucleo.edicao.links_cargas import definir_apoio
    from nucleo.ligar_tubos import _mais_proximos, _no_no_tubo
    if grupo not in m.grupos:
        raise ValueError(f"grupo '{grupo}' não existe")
    meu = set(m.grupos[grupo])
    tubos = [((a, b), g) for (a, b, _), g in AB._tubos_soltos(m, set(m.barras) - meu)]
    vigas = [f for f in m.barras if f not in meu and _aco(m, f)]
    nos = []
    for (a, b), g in tubos:
        L1 = float(np.linalg.norm(b - a))
        u1 = (b - a) / L1
        D = float(m.secoes[m.barras[g[0]]["secao"]].get("t3", 48.3) or 48.3)
        vivas = list(g)                                  # lista viva: _no_no_tubo parte as barras do tubo
        for f in vigas:
            pi, pj = (np.asarray(m.juntas[m.barras[f][q]], float) for q in ("i", "j"))
            L2 = float(np.linalg.norm(pj - pi))
            h = float(m.secoes[m.barras[f]["secao"]].get("t3", 0) or 0)
            r = _mais_proximos(a, u1, L1, pi, (pj - pi) / L2, L2, 0.0)
            if r is None or r[2] > (D + h) / 2 + folga:
                continue
            n = _no_no_tubo(m, vivas, a, u1, r[0], tol)
            definir_apoio(m, n, (True, True, True, False, False, False))
            nos.append(n)
    return sorted(set(nos))
