"""Modelo de análise Barras/Cascas e configuração das cascas (nucleo/casca_config): padrões, validação, gravar e abrir
o .$2k (tabela VERIFICACAO) e o que cada motor/análise aceita com cascas."""
import pytest

from nucleo import casca_config as CC
from nucleo import modelador as MD


def _modelo():
    m = MD.novo_modelo()
    MD.definir_secao_area(m, "CH", "casca", "A36", 8.0)
    n = [MD.adicionar_no(m, x, y, 0.0) for x, y in ((0, 0), (1000, 0), (1000, 1000), (0, 1000))]
    k = MD.adicionar_area(m, n, "CH")
    return m, k


def test_padrao_e_barras_e_sem_chave_no_arquivo():
    m, k = _modelo()
    assert CC.modelo(m) == "barras" and not CC.em_cascas(m)
    g = CC.geral(m)
    assert g["form"] == "espessa" and g["ref"] == "meio" and g["tol"] == CC.TOL_PADRAO and g["malha"] == 500.0
    CC.definir_modelo(m, "cascas")
    assert CC.em_cascas(m)
    CC.definir_modelo(m, "barras")
    assert CC.K_MODELO not in m.verificacao                 # Barras = arquivo como antes


def test_validacao():
    m, k = _modelo()
    for kw in ({"form": "x"}, {"ref": "lado"}, {"razao": 1.5}, {"tol": 0}, {"malha": -1}):
        with pytest.raises(ValueError):
            CC.definir_geral(m, **kw)
    with pytest.raises(ValueError):
        CC.definir_modelo(m, "solido")
    with pytest.raises(ValueError):
        CC.definir_area(m, k, mat="NAO_EXISTE")
    with pytest.raises(ValueError):
        CC.definir_area(m, k, cor="azul")


def test_efetivo_da_area_e_referencia():
    m, k = _modelo()
    e = CC.efetivo(m, k)
    assert e["t"] == 8.0 and e["mat"] == "A36" and e["exc"] == 0.0
    CC.definir_geral(m, ref="topo")
    assert CC.efetivo(m, k)["exc"] == pytest.approx(-4.0)       # nós no topo: plano médio 4 mm abaixo
    CC.definir_area(m, k, t=10.0, ref="razao", razao=0.25, malha=125.0)
    e = CC.efetivo(m, k)
    assert e["t"] == 10.0 and e["exc"] == pytest.approx(2.5) and e["malha"] == 125.0
    assert CC.tamanho_area(m, k, m.areas[k], 500.0) == 500.0     # em BARRAS: o de sempre
    CC.definir_modelo(m, "cascas")
    assert CC.tamanho_area(m, k, m.areas[k], 500.0) == 125.0
    CC.definir_area(m, k, t=None, ref=None, razao=None, malha=None)
    assert CC.da_area(m, k) == {}


def test_gravar_e_abrir(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, k = _modelo()
    CC.definir_modelo(m, "cascas")
    CC.definir_geral(m, form="fina", ref="fundo", tol=2.5, malha=250.0)
    CC.definir_area(m, k, t=12.0, inv=True, mat="A36")
    m2 = ler_sap(escrever_s2k(m, tmp_path / "c.$2k"))
    assert CC.modelo(m2) == "cascas"
    g = CC.geral(m2)
    assert (g["form"], g["ref"], g["tol"], g["malha"]) == ("fina", "fundo", 2.5, 250.0)
    assert CC.da_area(m2, k) == {"t": 12.0, "inv": True, "mat": "A36"}


def test_motores_e_analises_da_casca():
    inst = {"opensees": "OpenSees", "interno": "Solver interno", "pynite": "PyNite"}
    assert CC.motores("barras", inst) == inst
    assert list(CC.motores("cascas", inst)) == ["interno"]
    todas = {"1a": "a", "2a": "b", "flamb": "c", "inel2": "d"}
    assert list(CC.analises("cascas", todas)) == ["1a", "2a", "flamb"]
    assert CC.analises("barras", todas) == todas
