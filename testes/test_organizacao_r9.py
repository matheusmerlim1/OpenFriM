"""Rodada 9 de organização (23/dez): módulos perto de 400 linhas divididos e funções repetidas numa só. Os nomes que
saíram continuam acessíveis pelo módulo de antes (o mesmo objeto) e as cópias repetidas viraram uma função só."""
import importlib

import pytest

MOVIDOS = {
    "nucleo.opensees": ("nucleo.opensees_resultados",
                        ("_tem_passo", "_ler", "_flambagem", "fator_limite", "salvar", "carregar")),
    "nucleo.perfis_sw": ("nucleo.perfis_sw_geometria",
                         ("PASSO_ARCO", "TOL", "_arco", "_circulo", "area_assinada", "dentro", "aneis_de_segmentos",
                          "_integrais", "_cortar", "_metade", "modulo_plastico", "corda", "propriedades")),
    "nucleo.edicao.exportar_sap": ("nucleo.edicao.exportar_sap_tabelas",
                                   ("_v", "_linha", "_dir_area", "tabelas_area", "tabelas_link")),
    "nucleo.modelador": ("nucleo.edicao.exportar_sap_tabelas", ("_v", "_linha", "_dir_area", "tabelas_area")),
    "nucleo.sw_com": ("nucleo.sw_corte", ("corte", "corte_corpos")),
    "nucleo.referencia": ("nucleo.referencia_html", ("DocHtml", "eq_html")),
}


@pytest.mark.parametrize("antigo", sorted(MOVIDOS))
def test_nomes_movidos_seguem_no_modulo_de_antes(antigo):
    novo, nomes = MOVIDOS[antigo]
    a, n = importlib.import_module(antigo), importlib.import_module(novo)
    for nome in nomes:
        assert getattr(a, nome) is getattr(n, nome), (antigo, nome)


def test_funcoes_repetidas_numa_so():
    from interface import dica_campo_anim, dica_campo_pincel, dica_cena, dica_generica, dica_roteiro
    from nucleo.normas import aisc360_16, aisc_cantoneira, aisc_dupla_cantoneira
    assert dica_campo_anim.fase is dica_campo_pincel.fase and dica_campo_anim.degrau is dica_campo_pincel.degrau
    assert dica_generica._suave is dica_cena._suave is dica_roteiro._suave
    assert aisc_cantoneira._fcr is aisc_dupla_cantoneira._fcr is aisc360_16._fcr_flexao
    assert aisc360_16._fcr_flexao(250.0, 1000.0) == pytest.approx(250.0 * 0.658 ** 0.25)
    assert aisc360_16._fcr_flexao(250.0, 100.0) == pytest.approx(87.7)
