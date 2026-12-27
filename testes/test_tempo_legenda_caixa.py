"""Rodada 48 de tempo: caixa do grupo da escala de cores copiada do molde (pptx_legenda_molde.caixa_grupo) lida
direto do XML — era o g.recalculate_extents() do python-pptx (~2 ms por escala pelas propriedades; 0,34 s nas 160
escalas do relatório do andaime). O XML tem de ser o MESMO do recalculate_extents: com os valores trocados de
altura (caixa maior ou menor), com o grupo sem xfrm/chOff (vai ao do python-pptx) e com filho que não é p:sp."""
from __future__ import annotations

import copy
import random

import pytest
from lxml import etree
from pptx.util import Inches

from nucleo import pptx_analises as PA
from nucleo import pptx_legenda_molde as LM
from testes.cronometro import mais_rapida
from testes.test_tempo_legenda_molde import LEGS, _slides


def _grupo(k: int = 0):
    from pptx import Presentation
    ap = Presentation()
    s = ap.slides.add_slide(ap.slide_layouts[5])
    g = s.shapes.add_group_shape()
    PA._legenda_formas(g.shapes, LEGS[k], Inches(10.95), Inches(1.5), Inches(4.3))
    return g._element


def _iguais(g) -> bool:
    """Cópias da árvore do slide (o recalculate_extents sobe ao pai): caixa_grupo × python-pptx."""
    arv = g.getparent()
    i = arv.index(g)
    a, b = copy.deepcopy(arv), copy.deepcopy(arv)
    LM.caixa_grupo(a[i])
    b[i].recalculate_extents()
    return etree.tostring(a) == etree.tostring(b)


def test_mesmo_xml_do_python_pptx_com_alturas_trocadas():
    rnd = random.Random(48)
    for k in (0, 3, 6, 8):
        g = _grupo(k)
        assert _iguais(g)
        offs = g.findall(".//p:spPr/a:xfrm/a:off", LM._NS)
        for _ in range(20):
            for o in rnd.sample(offs, 3):
                o.set("y", str(rnd.randint(-10 ** 6, 10 ** 7)))
                o.set("x", str(rnd.randint(0, 10 ** 7)))
            assert _iguais(g)


def test_grupo_sem_caixa_e_filho_diferente_vao_ao_python_pptx():
    g = _grupo()
    ch = g.find("p:grpSpPr/a:xfrm/a:chOff", LM._NS)
    ch.getparent().remove(ch)
    assert _iguais(g)
    g = _grupo()
    xf = g.find("p:grpSpPr/a:xfrm", LM._NS)
    xf.getparent().remove(xf)
    assert _iguais(g)
    g = _grupo()
    sp = next(e for e in g if e.tag.endswith("}sp"))
    sp.find("p:spPr/a:xfrm", LM._NS).getparent().remove(sp.find("p:spPr/a:xfrm", LM._NS))
    for f in (LM.caixa_grupo, lambda x: x.recalculate_extents()):     # filho sem xfrm: o mesmo erro do python-pptx
        with pytest.raises(TypeError):
            f(copy.deepcopy(g.getparent())[g.getparent().index(g)])


def test_slides_iguais_a_montagem_forma_a_forma():
    assert _slides(LEGS, True) == _slides(LEGS, False)


def test_mais_rapida_que_a_do_python_pptx():
    g = _grupo()
    arv, i = g.getparent(), g.getparent().index(g)

    def com(f):
        def rodar():
            for c in [copy.deepcopy(arv) for _ in range(40)]:
                f(c[i])
        return rodar
    mais_rapida(com(LM.caixa_grupo), com(lambda x: x.recalculate_extents()), fator=0.8)
