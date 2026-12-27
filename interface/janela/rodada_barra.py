"""Rodada usada no painel Barra selecionada (pedido de 23/dez: "cliquei na barra selecionada da direita mas não
mostrou os carregamentos, momento e tudo mais"): a da combinação escolhida em cima; sem ela (ex.: vista Razão (norma),
envoltória, ou combinação só verificada), a combinação que governa a razão da barra; senão a primeira com esforços."""
from __future__ import annotations


def _com_esforcos(rod) -> bool:
    return rod is not None and getattr(rod.final, "esforcos", None) is not None


def rodada_da_barra(j, frame: int):
    """(rodada, passo) para a tabela de esforços da barra; (None, -1) se não há análise."""
    rod = j.rodada()
    if _com_esforcos(rod):
        return rod, j.sl_passo.value()
    rodadas = getattr(j.proj, "rodadas", {}) or {}
    combo = (getattr(j, "aisc", {}) or {}).get(frame, {}).get("combo")
    from nucleo.normas.envoltoria_aco import do_passo   # passo "ENV Max/Min": a 1ª combinação envolvida (erros-24)
    env = do_passo(j.proj.sap, combo) if combo and getattr(j.proj, "sap", None) is not None else None
    nomes = env[2] if env else [combo]
    cands = [r for c in nomes for (c2, _a), r in rodadas.items() if c2 == c] + list(rodadas.values())
    rod = next((r for r in cands if _com_esforcos(r)), None)
    return (rod, -1) if rod is not None else (None, -1)
