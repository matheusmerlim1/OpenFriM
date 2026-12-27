"""Rodada 50 de tempo/organização: nucleo/normas/asd89.py (380 linhas) dividido — o lote (preparar_lote,
razoes_lote) foi para nucleo/normas/asd89_lote, o mesmo código na mesma ordem, e os nomes continuam em asd89. As
linhas do lote e as razões saem IGUAIS (repr / bytes) às do arquivo de antes da divisão (tirado do git e carregado
como módulo à parte)."""
import importlib.util
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.normas import NORMAS, asd89 as S, asd89_lote as L
from nucleo.normas.aisc360_16 import Secao

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "8bb1765"                      # último commit com o lote dentro de nucleo/normas/asd89.py
E, NU, FY = 200000.0, 0.3, 345.0
XS, M3, M2 = [0.0, 875.0, 1750.0, 2625.0, 3500.0], [-12e6, 3e6, 9e6, 2e6, -7e6], [1e6, -2e6, 0.5e6, 3e6, -1e6]


def _antes():
    try:
        txt = subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:nucleo/normas/asd89.py"],
                             capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")
    spec = importlib.util.spec_from_loader("nucleo.normas.asd89_antes_r50", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "nucleo.normas"
    sys.modules[spec.name] = mod
    try:
        exec(compile(txt, "asd89_antes_r50", "exec"), mod.__dict__)
    finally:
        sys.modules.pop(spec.name, None)
    return mod


def _secoes():
    base = [Secao.do_sap(M.secao_catalogo(p, "A36")) for p in ("W250X32.7", "C150X12.2", "Pipe100STD")]
    w = base[0]
    return base + [replace(w, xl_cb=0.5), replace(w, cb_fixo=1.3, cm_fixo=(0.6, 0.0)),
                   replace(w, cap_fixo=(100.0, 150.0, 120.0, 90.0)), replace(base[2], conjunto=True)]


def _linhas(mod, sec, kw):
    r = mod.preparar_lote(sec, E, NU, FY, 3500.0, **kw)
    if r is None:
        return None
    fixa, por_combo = r
    return repr((fixa, por_combo("C1", XS, M3, M2), por_combo("C2", XS, M3, M2)))


@pytest.mark.parametrize("kw", [dict(), dict(combos_13=("C2",)), dict(api=True, cm=0.85),
                                dict(cm=0.6, combos_13=("C1",)), dict(api=True, combos_13=("C2",))])
def test_linhas_do_lote_iguais_as_de_antes(kw):
    antes = _antes()
    for sec in _secoes():
        assert _linhas(S, sec, kw) == _linhas(antes, sec, kw), (sec.forma, kw)


def test_razoes_iguais_as_de_antes():
    antes = _antes()
    rng = np.random.default_rng(50)
    n = 64
    P, Mh, M2, M3 = (rng.normal(0, s, n) for s in (2e5, 3e7, 1e7, 3e7))
    for sec in _secoes():
        for kw in (dict(), dict(api=True)):
            _, por_combo = S.preparar_lote(sec, E, NU, FY, 3500.0, **kw)
            C = np.repeat(np.asarray(por_combo("C1", XS, M3.tolist()[:5], M2.tolist()[:5]), float)[:, None], n,
                          axis=1)                                   # uma coluna por estação, como no lote
            assert S.razoes_lote(C, P, Mh, M2, M3).tobytes() == antes.razoes_lote(C, P, Mh, M2, M3).tobytes()


def test_nomes_continuam_em_asd89():
    assert S.preparar_lote is L.preparar_lote and S.razoes_lote is L.razoes_lote
    assert NORMAS["AISC ASD 1989"]
    linhas = (RAIZ / "nucleo" / "normas" / "asd89.py").read_text(encoding="utf-8").count("\n")
    assert linhas < 360                                               # folga para a próxima mudança
