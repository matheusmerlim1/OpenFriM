"""Organização r19: cópias iguais unidas (AST normalizado), mesmos textos e mesmas seções de antes.

- texto da resultante ΣFx/ΣFy/ΣFz e o número com vírgula: estavam na árvore do estudo (interface/estudo_pm/textos) e
  na página web (nucleo/web._resultante/_fmt) → um só em nucleo/memoria_calculo/calculos;
- "pôr a seção no modelo" do tubo/feixe do andaime (andaime.secao_tubo) e do feixe em ação conjunta
  (feixe_conjunto.secao) → nucleo/edicao/secoes.registrar_secao."""
import copy

import numpy as np
import pytest


def _fmt_antes(v, c=2):
    return f"{v:.{c}f}".rstrip("0").rstrip(".").replace(".", ",") if abs(v) >= 10 ** -c / 2 else "0"


def _resultante_antes(F):
    t = [f"Σ{e} = {_fmt_antes(v)}" for e, v in zip(("Fx", "Fy", "Fz"), F) if abs(v) > 1e-6]
    return ("; ".join(t) + " kN") if t else "resultante nula"


VALORES = [0.0, 0.004, 0.005, -0.005, 1.0, -12.345, 1e-7, 3.999, 1234.5678, -0.0049, 2.5e-3, 10.0]


def test_um_so_texto_da_resultante_igual_ao_de_antes():
    from nucleo import web
    from nucleo.memoria_calculo import calculos as C
    assert not hasattr(web, "_resultante") and not hasattr(web, "_fmt")
    assert web.texto_resultante is C.texto_resultante
    for v in VALORES:
        for c in (0, 1, 2, 3):
            assert C.fmt(v, c) == _fmt_antes(v, c)
    rng = np.random.default_rng(19)
    casos = [np.zeros(3), np.array([0.0, 0.0, -5.0]), np.array([1e-7, -1e-7, 0.0])] + \
        [rng.normal(0, 10, 3) for _ in range(50)] + [np.array([a, b, c]) for a, b, c in zip(VALORES, VALORES[1:],
                                                                                           VALORES[2:])]
    for F in casos:
        assert C.texto_resultante(F) == _resultante_antes(F)


def test_interface_usa_o_mesmo_texto():
    pytest.importorskip("PySide6")
    from interface import estudo
    from interface.estudo_pm import arvore, textos
    from nucleo.memoria_calculo import calculos as C
    assert textos.fmt is C.fmt and estudo.fmt is C.fmt
    assert estudo.texto_resultante is C.texto_resultante and arvore.texto_resultante is C.texto_resultante


def _registrar_antes(m, s, material):
    from nucleo.modelador import garantir_material
    garantir_material(m, s["Material"])
    nome = s["SectionName"] + (f"-{material}" if material else "")
    if nome not in m.secoes:
        s["SectionName"] = nome
        m.secoes[nome] = s
    return nome


@pytest.mark.parametrize("material", [None, "A572Gr50"])
def test_registrar_secao_igual_ao_de_antes(material):
    from nucleo import andaime as A
    from nucleo import feixe_conjunto as FC
    from nucleo import modelador as M
    from nucleo.modelador import material_padrao
    for fazer, antes in (
            (lambda m: A.secao_tubo(m, 48.3, 3.2, 2, material),
             lambda m: _registrar_antes(m, A.dados_tubo(48.3, 3.2, 2, material or material_padrao(m)), material)),
            (lambda m: FC.secao(m, 48.3, 3.2, [(0.0, 0.0), (0.0, 60.0)], material),
             lambda m: _registrar_antes(m, FC.propriedades(48.3, 3.2, [(0.0, 0.0), (0.0, 60.0)],
                                                           material or material_padrao(m)), material))):
        m1 = M.novo_modelo()
        m2 = copy.deepcopy(m1)
        n1, n2 = fazer(m1), antes(m2)
        assert n1 == n2 and m1.secoes == m2.secoes and m1.materiais == m2.materiais
        assert fazer(m1) == n1 and len(m1.secoes) == len(m2.secoes)          # segunda vez: não duplica
