"""Organização r15: cópias iguais unidas — número com vírgula (nucleo.texto_br.num, eram nove _b/_n/_br) e o χ da
compressão do perfil composto (o mesmo _chi da NBR 8800). Mesmo texto e mesmos números de antes."""
import importlib

import numpy as np
import pytest

from nucleo import texto_br

MODULOS = {"diagnostico_andaime": "_b", "diagnostico_apoios": "_b", "diagnostico_envoltoria": "_b",
           "diagnostico_texto": "_n", "icamento_barras": "_n", "icamento_criterios": "_n", "icamento_tabelas": "_n",
           "referencia_en12811": "_br", "referencia": "_br"}


def _antes(v, casas=2):
    return f"{float(v):.{casas}f}".replace(".", ",")


@pytest.mark.parametrize("v", [0, 1, -1.005, 2.675, 1e6, np.float64(3.14159), np.int64(7), "2.5", float("inf")])
@pytest.mark.parametrize("casas", [0, 1, 2, 3])
def test_num_igual_ao_de_antes(v, casas):
    assert texto_br.num(v, casas) == _antes(v, casas)
    assert texto_br.num(v) == _antes(v)


@pytest.mark.parametrize("mod,nome", MODULOS.items())
def test_modulos_usam_a_funcao_comum(mod, nome):
    assert getattr(importlib.import_module(f"nucleo.{mod}"), nome) is texto_br.num


def test_chi_do_composto_e_o_da_nbr8800():
    from nucleo.normas import composto, nbr8800
    assert composto._chi is nbr8800._chi
    for l0 in np.linspace(0.0, 3.0, 61):
        assert composto._chi(l0) == (0.658 ** (l0 ** 2) if l0 <= 1.5 else 0.877 / l0 ** 2)


def test_plano_dividido_mesmos_metodos_no_controle():
    """interface/esboco/plano.py (397 linhas) dividido: esboço 3D e câmera em plano_camera.PlanoCameraMixin, base
    do PlanoMixin — o ControleEsboco continua com todos os métodos, cada um num lugar só."""
    pytest.importorskip("pyvista")
    from interface.esboco.controle import ControleEsboco
    from interface.esboco.plano import PlanoMixin
    from interface.esboco.plano_camera import PlanoCameraMixin
    assert issubclass(PlanoMixin, PlanoCameraMixin) and issubclass(ControleEsboco, PlanoMixin)
    movidos = ("_ativar_3d", "_ancorar", "tab_3d", "_txt_base", "normal_a", "camera_normal", "_extensao")
    for n in movidos:
        assert n in vars(PlanoCameraMixin) and n not in vars(PlanoMixin)
        assert getattr(ControleEsboco, n) is vars(PlanoCameraMixin)[n]
    for n in ("marco", "desfazer", "entrar", "sair", "usar", "novo_plano", "_plano_escolhido"):
        assert n in vars(PlanoMixin)
