"""Rodada 20 de tempo (23/dez): Ne do composto/formado a frio (composto_elastico.ne, a cúbica pelo numpy) guardado
pelas entradas — as barras de uma treliça repetem seção e comprimento. Mesmo resultado bit a bit da conta feita de
novo; cada chamada recebe os seus detalhes (mexer num não muda o guardado)."""
from nucleo.normas import composto_elastico as CE
from nucleo.normas.aisc360_16 import Secao
from nucleo.normas.nbr14762 import secao_frio
from nucleo.trelica_perfis import secao_parametrica


def test_ne_guardado_igual_a_conta_e_detalhes_independentes():
    CE._NE.clear()
    for nome in ('U 3"x1.1/2"x1/8"', 'U 4"x2"x1/8"', 'L 2"x2"x1/8"'):
        sec = secao_frio(Secao.do_sap(secao_parametrica(nome, "A36")))
        x0, y0 = sec.composto["x0"], sec.composto["y0"]
        for L in (500.0, 1000.0, 1414.2135623730951):
            novo = CE._ne(sec, 200000.0, 77000.0, L, L, L, x0, y0)
            a = CE.ne(sec, 200000.0, 77000.0, L, L, L, x0, y0)
            b = CE.ne(sec, 200000.0, 77000.0, L, L, L, x0, y0)
            assert a == novo == b
            a[2]["Ne1"] = -1.0
            a[2]["nomes"].append("x")
            assert CE.ne(sec, 200000.0, 77000.0, L, L, L, x0, y0) == novo
    assert len(CE._NE) == 9
