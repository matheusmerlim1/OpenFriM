"""Tempo r45: a busca do estribo de partida da biblioteca de concreto (nucleo.concreto.biblioteca._estribo) montava a
seção (deepcopy da armadura) e o contexto do detalhamento a cada espaçamento testado (~25 mil vezes por fck). Agora o
contexto sai 1× por Ø de estribo e só o espaçamento muda dentro dele — o arranjo escolhido tem de ser o mesmo da busca
de antes (aqui refeita como referência) e avisos_ctx igual a avisos."""
from __future__ import annotations

import pytest

from nucleo.concreto import armadura as AR, biblioteca as B, detalhamento as DT, secoes as SC


def _estribo_antes(c, forma, b, h, m):
    """A busca de antes do tempo r45: seção e contexto novos a cada (Ø, s)."""
    melhor = None
    for d in AR.BITOLAS_ESTRIBO:
        c["estribo"]["d"] = d
        for s in range(300, 40, -10):
            c["estribo"]["s"] = float(s)
            avs = DT.avisos(SC.montar("x", forma, b, h, "C", c), m, B.NORMA_DET)
            if not [a for a in avs if not (a.get("nivel") == "aviso" and a.get("item") in B.SO_DO_TAMANHO)]:
                if melhor is None or s > melhor[1]:
                    melhor = (d, s)
                break
        if melhor is not None and melhor[1] >= B.S_BOM:
            break
    if melhor is None:
        return False
    c["estribo"]["d"], c["estribo"]["s"] = melhor[0], float(melhor[1])
    return True


def _arranjo_antes(nome_, fck):
    el, forma, b, h, _ = B.ITENS[nome_]
    m = B._modelo_falso(fck)
    for cand in B._candidatos(el, forma, b, h):
        c = AR.padrao(el)
        c["pilar" if el == "pilar" else "camadas"] = cand
        if _estribo_antes(c, forma, b, h, m):
            return c
    raise ValueError(nome_)


@pytest.mark.parametrize("nome_,fck", [("P14X30", 20.0), ("P20X20", 25.0), ("PD40", 30.0), ("V12X30", 25.0),
                                       ("V20X60", 40.0), ("P40X60", 50.0)])
def test_mesmo_arranjo_da_busca_de_antes(nome_, fck):
    assert repr(B._arranjo(nome_, fck)) == repr(_arranjo_antes(nome_, fck))


def test_avisos_ctx_igual_a_avisos():
    from nucleo.concreto.normas import norma
    m = B._modelo_falso(25.0)
    for nome_ in ("P20X20", "PD30", "V15X40"):
        el, forma, b, h, _ = B.ITENS[nome_]
        c = AR.padrao(el)
        for s in (60.0, 150.0, 300.0):
            c["estribo"]["s"] = s
            sec = SC.montar("x", forma, b, h, "C", c)
            assert DT.avisos(sec, m, B.NORMA_DET) == DT.avisos_ctx(DT.contexto(sec, m), norma(B.NORMA_DET))
