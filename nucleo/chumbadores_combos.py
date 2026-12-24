"""Combinações do quadro de chumbadores (24/dez, pedido "o quadro de chumbadores com TODAS as combinações de projeto,
independentemente das incluídas no corpo da memória"): a memória escolhe algumas combinações para as figuras e as
tabelas; o chumbador (e o grupo no ressalto comum) é verificado com todas as combinações de projeto do modelo
(Projeto.combos_aco) na mesma análise, mais as incluídas. As que ainda não foram rodadas rodam aqui (só as
reações entram na memória: nenhuma figura a mais)."""
from __future__ import annotations


def rodadas(proj, rods, rodar: bool = True) -> list:
    """Rodadas para os chumbadores: as de `rods` (incluídas na memória) + as de todas as combinações de projeto na
    mesma análise e motor da 1ª incluída estática; rodar=True roda as que faltam (as que falham ficam de fora)."""
    from nucleo.projeto_rodadas import em_ordem
    rods = [r for r in rods]
    est = [r for r in rods if r.analise != "flamb" and r.final.reacoes is not None]
    if not est:
        return rods
    analise, motor = est[0].analise, est[0].motor
    try:
        projeto = list(proj.combos_aco())
    except (AttributeError, KeyError, ValueError):
        projeto = []
    feitas = {c for (c, a), r in proj.rodadas.items() if a == analise and r.final.reacoes is not None}
    faltam = [c for c in projeto if c not in feitas]
    if faltam and rodar:
        proj.rodar_varias(faltam, analise, motor)                  # exceções voltam na lista: ficam de fora
    quer = set(projeto) | {r.combo for r in est}
    return [r for (c, a), r in em_ordem(proj) if a == analise and c in quer and r.final.reacoes is not None]
