"""Botão perfis ↔ linhas com resultado à mostra e feixe de tubos no resultado — pedido de 19/dez: "ao clicar na linha
ou no perfil a análise tem que mudar e mostrar o perfil ou a linha; e no caso do perfil tem que mostrar se tem mais de
um tubo ou não na análise". O botão da barra de cima (Estrutura: perfis/linhas) não mudava a vista do resultado."""
from __future__ import annotations

import numpy as np
import pytest
import pyvista as pv

from nucleo.andaime import secao_tubo
from testes.test_simulacoes import analisar, app, j  # noqa: F401


def _atores(j):
    return set(j.vista.renderer.actors)


def _feixe(j, n=3):
    """Viga pronta com todas as barras num feixe de n tubos Ø48,3 × 3,2."""
    j.novo("viga")
    m = j.proj.sap
    sec = secao_tubo(m, 48.3, 3.2, n)
    for b in m.barras.values():
        b["secao"] = sec
    j.proj.atualizar()
    j._modelo_mudou()
    return sec


def _regioes(malha) -> int:
    return pv.wrap(malha).connectivity().point_data["RegionId"].max() + 1


def test_botao_de_cima_alterna_o_resultado_e_fica_sincronizado(j):  # noqa: F811
    j.novo("viga")
    j.ck_perfis.setChecked(True)
    j.ck_perfis_res.setChecked(True)
    analisar(j, [next(iter(j.proj.sap.combos))])
    j.ac_diagrama.setChecked(False)
    j.mostrar_resultado("Deformada")
    j.desenhar()
    assert j.ac_perfis.text() == "Resultados: perfis" and j.ac_perfis.isChecked()
    assert "perfil_resultado" in _atores(j)
    j.ac_perfis.trigger()                                        # barra de cima, com a deformada na tela
    assert not j.ck_perfis_res.isChecked() and j.ck_perfis.isChecked()       # a estrutura não muda
    assert j.ac_perfis.text() == "Resultados: linhas" and j.ac_perfis_res.text() == "Resultados: linhas"
    assert not j.ac_perfis.isChecked() and not j.ac_perfis_res.isChecked()
    assert "perfil_resultado" not in _atores(j)                  # a vista mudou para as linhas
    assert j.cfg.value("vista/perfis_res") == "0"
    j.ac_perfis_res.trigger()                                    # o da aba Resultados: o de cima acompanha
    assert j.ac_perfis.isChecked() and j.ac_perfis.text() == "Resultados: perfis"
    assert "perfil_resultado" in _atores(j)
    j.mostrar_resultado("Modelo (seções)")                       # sem resultado na tela: volta a ser a estrutura
    assert j.ac_perfis.text() == "Estrutura: perfis"
    j.ac_perfis.trigger()
    assert not j.ck_perfis.isChecked() and j.ck_perfis_res.isChecked()
    assert j.ac_perfis.text() == "Estrutura: linhas"


def _regioes_resultado(j, n):
    """Partes separadas do sólido do resultado (deformada) com o feixe de n tubos."""
    _feixe(j, n)
    analisar(j, [next(iter(j.proj.sap.combos))])
    combo = j.cb_combo.currentText()
    g = j.proj.geometria(combo)
    return _regioes(j.solidos_deformados(combo, g["pontos"], np.arange(len(g["elementos"]), dtype=float)))


@pytest.mark.parametrize("vista", ["Deformada", "Esforço M3", "Tensão de von Mises"])
def test_feixe_com_os_n_tubos_no_resultado_em_perfis(j, vista):  # noqa: F811
    um = _regioes_resultado(j, 1)
    assert _regioes_resultado(j, 3) == 3 * um                    # 3 tubos separados (não 1 tubo grosso)
    j.ac_diagrama.setChecked(False)
    j.ck_perfis_res.setChecked(True)
    j.mostrar_resultado(vista)
    j.desenhar()
    assert "perfil_resultado" in _atores(j)


def test_razao_nos_perfis_com_os_n_tubos_e_nas_linhas(j):  # noqa: F811
    """Razão (norma): antes ficava sempre nas linhas (o botão não mudava nada); agora segue perfis ↔ linhas."""
    _feixe(j, 3)
    analisar(j, [next(iter(j.proj.sap.combos))])
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    j.ac_diagrama.setChecked(False)
    j.ck_perfis_res.setChecked(True)
    j.mostrar_resultado("Razão (norma)")
    j.desenhar()
    assert j.ac_perfis.text() == "Resultados: perfis"
    ator = j.vista.renderer.actors["perfil_resultado"]
    malha = ator.GetMapper().GetInput()
    assert "cor" in malha.point_data and _regioes(malha) % 3 == 0       # 3 tubos por trecho, cor da faixa
    j.ac_perfis.trigger()
    assert "perfil_resultado" not in _atores(j) and "feixe_contorno" in _atores(j)


def test_feixe_marcado_nas_linhas_e_no_numero_da_barra(j):  # noqa: F811
    _feixe(j, 3)
    j.ck_perfis.setChecked(False)
    j.mostrar_resultado("Modelo (seções)")
    rot = []
    orig = j._rotulos
    j._rotulos = lambda pl, p, t, **kw: (rot.extend(t), orig(pl, p, t, **kw))[1]
    j.ck_rotulos.setChecked(True)
    j.desenhar()
    assert "feixe_contorno" in _atores(j)
    assert any(t.endswith(" ×3") for t in rot)
    analisar(j, [next(iter(j.proj.sap.combos))])
    j.ac_diagrama.setChecked(False)
    j.ck_perfis_res.setChecked(False)
    j.mostrar_resultado("Deformada")
    j.desenhar()
    assert "feixe_contorno" in _atores(j)
    j.ck_perfis_res.setChecked(True)                             # nos perfis: os próprios tubos mostram o feixe
    assert "feixe_contorno" not in _atores(j)


def test_tubo_unico_sem_marca_de_feixe(j):  # noqa: F811
    _feixe(j, 1)
    j.ck_perfis.setChecked(False)
    j.mostrar_resultado("Modelo (seções)")
    j.desenhar()
    assert "feixe_contorno" not in _atores(j)
