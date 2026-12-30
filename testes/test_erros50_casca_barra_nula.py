"""Erros r50 (2): barra de comprimento zero (dois nós no mesmo ponto) no modelo de análise Cascas. Antes a análise
caía com "cannot convert float NaN to integer" (eixos NaN na malha da casca); em Barras ela rodava. Agora a barra
nula fica como barra (não vira casca) e a rodada traz o aviso claro."""
import os
import shutil

import numpy as np

from nucleo import casca_config as CC
from nucleo import casca_conversao as CV
from nucleo import modelador as MD
from nucleo.projeto import Projeto

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


def _projeto(tmp_path):
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    p = Projeto.abrir(arq, tmp_path / "trab")
    m = p.sap
    b = m.barras[sorted(m.barras)[0]]
    nn = max(m.juntas) + 1
    m.juntas[nn] = np.array(m.juntas[b["i"]], float).copy()
    f = MD.adicionar_barra(m, b["i"], nn, b["secao"])
    CC.definir_modelo(m, "cascas")
    p.atualizar()
    return p, f


def test_barra_nula_fica_barra_com_aviso(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    p, f = _projeto(tmp_path)
    mc = CV.converter(p.sap)
    assert f in mc.barras and f not in mc.casca_mapa
    assert any("comprimento nulo" in a for a in mc.avisos_casca)
    c = next(iter(p.sap.combos))
    rod = p.rodar(c, "1a", "interno")                     # antes: ValueError NaN to integer
    assert any("comprimento nulo" in a for a in rod.avisos), rod.avisos


def test_aviso_traduzido():
    from nucleo import idioma as I
    s = "Cascas: barras de comprimento nulo ficam como barra (não viram casca): 4"
    try:
        for cod in ("en", "es"):
            I.definir(cod)
            r = I.t(s)
            assert r != s and r.endswith(": 4") and "nulo" not in r, r
    finally:
        I.definir("pt")
