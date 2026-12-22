"""Campos da Treliça/Torre que dependem uns dos outros (17/dez) e a prévia com os perfis de verdade.

- orientação só para perfil aberto (U, cantoneira, 2L, tê, chata, I) e ponto no nó só para U/cantoneira/2L;
- travamento em planta (e o perfil dele) só com 4+ banzos e planta ≠ nenhum; "a cada N" só no modo "passo";
- faces com diagonal e largura (b0/b1) só com 3+ banzos; montante/diagonal só com 2+.
A prévia em linhas continua; com perfil não redondo (ou excentricidade) aparecem também os sólidos dos perfis já
girados e no ponto de inserção (nucleo.trelica_orientar.previa)."""
from __future__ import annotations

from nucleo import trelica3d as T3
from nucleo import trelica_orientar as TO
from nucleo import trelica_perfis as TP

NOME_SOLIDOS = "trelica_perfis"


def _ativar(cs: dict, chave: str, sim: bool):
    if chave in cs:
        cs[chave].setEnabled(bool(sim))


def habilitar(m, cs: dict, v: dict) -> None:
    """Liga/desliga os campos conforme os valores atuais do painel."""
    if not any(f"p_{p}" in cs for p in TO.PAPEIS):
        return
    n = int(v.get("tubos", 4) or 4) if "tubos" in cs else 4         # torre: o contorno tem 3+ cantos
    planta = v.get("planta", "nenhum")
    ativos = {"banzo": True, "montante": n >= 2, "diagonal": n >= 2, "planta": n >= 4 and planta != "nenhum"}
    for p, ativo in ativos.items():
        if f"p_{p}" not in cs:
            continue
        sh = TP.forma(m, str(v.get(f"p_{p}", ""))) if ativo else ""
        _ativar(cs, f"p_{p}", ativo)
        _ativar(cs, f"g_{p}", ativo and sh in TP.ABERTAS)
        _ativar(cs, f"i_{p}", ativo and sh in TP.COM_VERTICE)
        _ativar(cs, f"e_{p}", ativo)
        _ativar(cs, f"l2_{p}", ativo)
        _ativar(cs, f"l3_{p}", ativo)
    _ativar(cs, "planta", n >= 4)
    _ativar(cs, "planta_n", n >= 4 and planta == "passo")
    _ativar(cs, "faces_d", n >= 3)
    _ativar(cs, "ref_h", n == 2)
    if "tubos" in cs:
        for k in ("b0", "b1"):
            _ativar(cs, k, n >= 3)
        for k in ("h0", "h1", "padrao", "painel", "rot"):
            _ativar(cs, k, n >= 2)


def desenhar_perfis(ctrl, pl, segs: list) -> None:
    """Sólidos dos perfis na prévia (nada se todos são tubos sem excentricidade)."""
    pl.remove_actor(NOME_SOLIDOS)
    pl.remove_actor(NOME_SOLIDOS + "_arestas")
    if not segs:
        return
    from interface.perfil_ui import desenhar_solido, malha_perfis
    t = {**T3.PADRAO, **ctrl._valores()}
    itens = TO.previa(ctrl.m, t, segs)
    if itens:
        desenhar_solido(pl, malha_perfis(itens), "#80cbc4", arestas="#004d40", largura=1.0, nome=NOME_SOLIDOS)
