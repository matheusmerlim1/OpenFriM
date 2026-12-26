"""Assinatura do que a ANÁLISE lê do modelo (rodada 41 de tempo, 26/dez): trocar só a norma não refaz as análises.

Projeto.atualizar (toda edição na janela) descartava malhas e rodadas — também quando a edição foi só na aba Norma
(norma, método, Cm, 1/3, KL global, Lz, parâmetros P_…), nas preferências do aço ou na marca "Verificar aço" de uma
combinação, que só a verificação lê. No galpão de 2 538 barras (7 combinações de verificação) o F6 seguinte refazia a
1ª ordem (~1,6 s) e a flambagem do KL global (~4,9 s) para chegar às MESMAS rodadas. Agora a assinatura (hash dos
campos do modelo sem esses) é guardada quando a 1ª malha é montada; atualizar com resultados, a parte da norma
mudada e a assinatura igual mantém malhas e rodadas (os mesmos objetos: resultados iguais bit a bit aos de
refazer). Qualquer outra mudança (geometria, seções, cargas, casos das combinações, chaves de m.verificacao que a
malha lê — FeixeConjunto, LigarSoDentro, NaoLigar, IcCriterios…) muda a assinatura e descarta tudo, como antes.
A chave das rodadas do cache em disco (nucleo.cache_disco.chave_rodada) usa a mesma assinatura: o Relatório com outra
norma lê as rodadas guardadas."""
from __future__ import annotations

from .hash_estavel import NaoHashavel, hash_conteudo

SO_NORMA = ("Norma", "Metodo", "Cm", "Combos13", "KLGlobal", "Lz")   # m.verificacao lidas só pela verificação
PREFIXO_NORMA = "P_"                                                  # parâmetros da norma (aba Norma)
FORA = ("preferencias_aco",)                                          # campos do ModeloSAP só da verificação
CHAVE = "_assinatura_analise"                                         # em Projeto.__dict__


def campos(m) -> dict:
    """Campos do modelo que entram na assinatura: os do hash do modelo (cache_disco.campos_modelo) sem FORA, sem as
    chaves de m.verificacao só da norma, sem a marca "aco" das combinações e sem as chaves internas do esboço."""
    from .cache_disco import campos_modelo
    est = campos_modelo(m, fora=FORA)
    v = est.get("verificacao")
    if isinstance(v, dict):
        est["verificacao"] = {k: x for k, x in v.items()
                              if k not in SO_NORMA and not str(k).startswith(PREFIXO_NORMA)}
    e = est.get("esboco")
    if isinstance(e, dict):                         # "_migrar" sai na 1ª leitura do esboço (a 1ª malha)
        est["esboco"] = {k: x for k, x in e.items() if not str(k).startswith("_")}
    c = est.get("combos")
    if isinstance(c, dict):
        est["combos"] = {k: ({a: b for a, b in d.items() if a != "aco"} if isinstance(d, dict) else d)
                         for k, d in c.items()}
    return est


def assinatura(m) -> str | None:
    """Hash dos campos da análise (None = algo no modelo não tem hash estável: quem usa descarta, como antes)."""
    try:
        return hash_conteudo(campos(m))
    except NaoHashavel:
        return None


def parte_norma(m) -> tuple:
    """O que a assinatura deixa de fora (cópia): preferências do aço, chaves da norma, marcas "aco"."""
    import copy
    v = getattr(m, "verificacao", None) or {}
    return (copy.deepcopy(getattr(m, "preferencias_aco", None)),
            {k: copy.deepcopy(x) for k, x in v.items() if k in SO_NORMA or str(k).startswith(PREFIXO_NORMA)},
            {k: (d.get("aco") if isinstance(d, dict) else None) for k, d in (getattr(m, "combos", None) or {}).items()})


def marcar(proj) -> None:
    """Guarda (assinatura, parte_norma) do modelo se ainda não houver (Projeto._entrada, ao montar a 1ª malha)."""
    if CHAVE not in proj.__dict__:
        proj.__dict__[CHAVE] = (assinatura(proj.sap), parte_norma(proj.sap))


def mesma(proj) -> bool:
    """Só o que a verificação lê mudou desde marcar()? Se a parte da norma está igual, a edição foi em outra coisa
    (False sem calcular o hash: editar a geometria não fica mais lento); se mudou, o hash do resto decide."""
    antes = proj.__dict__.get(CHAVE)
    parte = parte_norma(proj.sap)
    if antes is None or antes[0] is None or parte == antes[1]:
        return False
    if assinatura(proj.sap) != antes[0]:
        return False
    proj.__dict__[CHAVE] = (antes[0], parte)          # a próxima troca de norma compara com esta
    return True
