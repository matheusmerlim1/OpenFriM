"""Flambagem global do KL calculada em segundo plano depois do Analisar (rodada 33 de tempo, 25/dez).

Com a opção "KL pela flambagem global" (nucleo.normas.kl_global) o Verificar norma (F6) rodava a flambagem elástica
de todas as combinações de verificação na hora (galpão de 278 barras, 7 combinações: ~0,9 s dos ~1,0 s do F6). Agora a
janela a calcula logo depois do Analisar, numa linha de fundo, e o F6 encontra as rodadas "flamb" prontas.

Sem corrida com a tela: a conta roda num Projeto SOMBRA com uma cópia do modelo feita na linha da tela (copia_rapida,
~1 ms no galpão) — a linha de fundo não lê nem grava o Projeto da janela. O resultado só entra em proj.rodadas na linha
da tela (aplicar) e só se o modelo não mudou desde a cópia (Projeto.atualizar conta as edições em "_versao"): λ de
modelo velho nunca é usado. As rodadas são as mesmas que lambdas() faria (rodar_varias das mesmas combinações no
solver interno): a verificação sai igual à síncrona."""
from __future__ import annotations

from .copia_rapida import copia
from .normas import opcoes_do_modelo


def versao(proj) -> int:
    """Nº de edições do modelo (Projeto.atualizar soma 1)."""
    return int(proj.__dict__.get("_versao", 0))


def faltam(proj) -> list[str]:
    """Combinações de verificação do aço sem a flambagem guardada, quando o modelo usa o KL pela flambagem global
    (as mesmas que kl_global.lambdas pediria no F6); [] sem a opção."""
    if proj is None or not getattr(proj.sap, "barras", None):
        return []
    if opcoes_do_modelo(proj.sap).get("kl_global") is not True:
        return []
    from .casca_config import em_cascas
    if em_cascas(proj.sap):                  # casca-4: o KL sai da flambagem em BARRAS (kl_global, rápida, no F6)
        return []
    return [c for c in dict.fromkeys(proj.combos_aco()) if (c, "flamb") not in proj.rodadas]


def preparar(proj, combos: list[str]) -> dict:
    """Na linha da tela: cópia do modelo num Projeto sombra + o que aplicar() confere depois."""
    from .projeto import Projeto
    m = proj.sap
    sap = type(m).__new__(type(m))
    vars(sap).update(copia(vars(m)))
    sombra = Projeto(proj.arquivo, proj.pasta_trabalho, sap)
    if proj.__dict__.get("_cache_pasta") is not None:     # memória em disco ligada: lê/grava como o F6 faria
        sombra.__dict__["_cache_pasta"] = proj.__dict__["_cache_pasta"]
    return {"proj": proj, "versao": versao(proj), "combos": list(combos), "sombra": sombra}


def calcular(tarefa: dict) -> dict:
    """Na linha de fundo: {combinação: Rodada} da flambagem no Projeto sombra (a que falhar fica de fora: o F6 a
    roda de novo e mostra o erro, como antes)."""
    sombra = tarefa["sombra"]
    rods = sombra.rodar_varias(tarefa["combos"], "flamb", "interno")
    return {c: r for c, r in zip(tarefa["combos"], rods) if not isinstance(r, Exception)}


def aplicar(proj, tarefa: dict, rods: dict) -> int:
    """Na linha da tela: grava em proj.rodadas as rodadas que ainda faltam se o Projeto é o mesmo e o modelo não
    mudou; devolve quantas entraram (0 = descartado)."""
    if proj is None or proj is not tarefa["proj"] or versao(proj) != tarefa["versao"] or not rods:
        return 0
    from .projeto_rodadas import ordenar
    novas = {(c, "flamb"): r for c, r in rods.items() if (c, "flamb") not in proj.rodadas}
    proj.rodadas.update(novas)
    ordenar(proj)
    return len(novas)
