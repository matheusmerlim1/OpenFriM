"""Rodadas do Projeto que não cabem em projeto.py: várias combinações de uma vez (em paralelo quando cabe na RAM) e a
flambagem do solver interno no formato da do OpenSees."""
from __future__ import annotations

import numpy as np

from . import paralelo as PA
from .modelo import Modelo, Resultados
from .solver import flambagem_elastica, resolver_1a_ordem


def flambagem_interna(mod: Modelo) -> Resultados:
    """Flambagem do solver interno no mesmo formato da do OpenSees: fator_carga = λ1, .modos = [(λ, φ(n_nos, 6))]."""
    lam, vec = flambagem_elastica(mod)
    if not len(lam):
        raise RuntimeError("nenhum modo de flambagem: nenhuma barra comprimida nesta combinação")
    modos = []
    for k, v in enumerate(lam):
        d = vec[:, k].reshape(len(mod.nos), 6)
        modos.append((float(v), d / (np.abs(d[:, :3]).max() or 1.0)))
    res = resolver_1a_ordem(mod)
    res.tipo, res.fator_carga, res.modos = "flambagem-elastica", modos[0][0], modos
    return res


def em_paralelo(motor: str, analise: str) -> bool:
    """Vale rodar combinações em threads? Motores externos (processo próprio) e a 2ª ordem/flambagem do interno
    (fatoração fora do GIL). A 1ª ordem do interno reaproveita a fatoração em sequência; o PyNite é Python puro."""
    return motor in ("opensees", "code_aster") or (motor == "interno" and analise != "1a")


def rodar_varias(proj, combos: list[str], analise: str, motor: str = "opensees", progresso=None) -> list:
    """proj.rodar de cada combinação → [Rodada ou exceção] na ordem de `combos` (a que falha não para as outras).
    As malhas são montadas antes, em sequência (Python puro, lê o modelo); as rodadas vão em até
    paralelo.trabalhadores threads (1/6 da RAM livre). progresso(k, total, combo) a cada uma terminada."""
    combos = list(combos)
    if not combos:
        return []
    n = 1
    seguros = {proj._seguro(c) for c in combos}          # arquivos de trabalho por nome: sem colisão entre threads
    if em_paralelo(motor, analise) and len(combos) > 1 and len(seguros) == len(combos):
        malhas = {}
        for c in combos:
            try:
                malhas[c] = proj.malha(c)[0]
            except Exception:  # noqa: BLE001 — o erro volta pela rodada dessa combinação
                pass
        gdl = max((6 * len(m.nos) for m in malhas.values()), default=0)
        n = PA.trabalhadores(len(combos), PA.mb_por_rodada(gdl, motor))
    return PA.mapear(lambda c: proj.rodar(c, analise, motor), combos, n, progresso)


def esforcos_guardados(proj, rod, passo: int, tabela) -> list[dict]:
    """tabela(sap, mapa, passo, combo) guardada na rodada: a verificação do aço, as abraçadeiras e as tabelas pedem a
    mesma tabela de cada combinação (16/dez); vale enquanto a malha e o passo forem os mesmos objetos. Devolve uma
    cópia das linhas (quem chama pode mexer nelas)."""
    _, mapa = proj.malha(rod.combo)
    res = rod.passos[passo]
    guard = rod.__dict__.setdefault("_esforcos", {})
    g = guard.get(passo)
    if g is None or g[0] is not mapa or g[1] is not res:
        g = guard[passo] = (mapa, res, tabela(proj.sap, mapa, res, rod.combo))
    return [dict(r) for r in g[2]]
