"""Balão animado também nos campos da Mão francesa, Plataforma e ferramentas de soldagem (pedido de 22/dez: "coloca
o balão na mão francesa, plataforma e soldagem tb"): todo rótulo tem texto, está ligado e tem tradução."""
import pytest

from interface.dica_campo_anim import TIPOS
from interface.dicas_campos_ferramentas import DICAS_FERRAMENTAS
from interface.dicas_campos_textos import dica
from testes.test_chapas import app, j  # noqa: F401
from testes.test_dica_campos import _rotulos


@pytest.mark.parametrize("modo", ["mao", "plataforma", "tampa", "solda", "furo", "chanfro", "corte", "reforco"])
def test_todo_rotulo_tem_dica_e_esta_ligado(j, modo):  # noqa: F811
    j.esb.iniciar_solda(modo)
    rs = _rotulos(j.esb.pfs)
    assert rs, modo
    for lb, campo in rs:
        assert dica(lb.text()) is not None, (modo, lb.text())
        assert getattr(lb, "_ofm_dica", None) is lb and getattr(campo, "_ofm_dica", None) is lb, lb.text()


@pytest.mark.parametrize("cod", ["en", "es"])
def test_textos_novos_tem_traducao_e_animacao(cod):
    from nucleo import idioma as I
    tr = I._ler(cod)
    for rot, (anim, txt) in DICAS_FERRAMENTAS.items():
        assert anim in TIPOS, rot
        assert tr.t(txt) != txt, (cod, rot)
