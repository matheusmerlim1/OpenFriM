"""Rodada 51 de tempo/organização: nucleo/sap/mastan.py (370 linhas) dividido — _nos_adiados, para_mastan, _cortes e
_guardado (e a chave EM_LOTE) foram para nucleo/sap/mastan_trechos, o mesmo código, e os nomes continuam em
nucleo.sap.mastan. A malha de cálculo sai IGUAL (pickle byte a byte) à do arquivo de antes da divisão (tirado do git
e carregado à parte)."""
import importlib.util
import pickle
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from nucleo.sap import mastan as MA, mastan_trechos as MT
from testes import modelos_grandes as MG

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "e91d13b"                      # último commit com os trechos dentro de nucleo/sap/mastan.py


def _antes():
    try:
        txt = subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:nucleo/sap/mastan.py"],
                             capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")
    spec = importlib.util.spec_from_loader("nucleo.sap.mastan_antes_r51", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "nucleo.sap"
    sys.modules[spec.name] = mod
    try:
        exec(compile(txt, "mastan_antes_r51", "exec"), mod.__dict__)
    finally:
        sys.modules.pop(spec.name, None)
    return mod


def _modelos():
    return [MG.andaime_grande(3, 1, 2, 2), MG.andaime_grande(2, 1, 2, 2, cabos=True, rotulas=True),
            MG.portico_misto()]


def test_nomes_continuam_em_mastan():
    for nome in ("_nos_adiados", "para_mastan", "_cortes", "_guardado", "EM_LOTE"):
        assert getattr(MA, nome) is getattr(MT, nome)


def test_malha_igual_a_de_antes():
    antes = _antes()
    for m in _modelos():
        for combo in list(m.combos)[:2]:
            for kw in ({}, {"trecho_max": 300.0}):
                novo = MA.montar_mastan(m, combo, **kw)
                velho = antes.montar_mastan(m, combo, **kw)
                assert pickle.dumps(novo[0], protocol=5) == pickle.dumps(velho[0], protocol=5)
                assert pickle.dumps(novo[1], protocol=5) == pickle.dumps(velho[1], protocol=5)


def test_para_mastan_e_cortes_iguais():
    antes = _antes()
    rng = np.random.default_rng(51)
    for p in [*rng.normal(0, 1e3, (20, 3)), np.array([0.0, -0.0, 0.0]), (1.0, 2.0, -3.0)]:
        assert repr(MA.para_mastan(p)) == repr(antes.para_mastan(p))
    b = {"rel_i": None, "rel_j": None}
    for L in (100.0, 1234.5, 4000.0):
        cb = {1: [(None, [(0.0, L / 3, 1.0, 1.0)])]}
        for args in ((b, 1, L, 500.0, {}, {}, {}, {}), (b, 1, L, 500.0, cb, {1: [(L / 2, None)]}, {}, {})):
            assert MA._cortes(*args) == antes._cortes(*args)
