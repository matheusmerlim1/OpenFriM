"""Rodada 50 de tempo/organização: nucleo/normas/aisc360_16.py (399 linhas) dividido — o lote (preparar_lote,
razoes_lote, razoes_lote_22, SEM_TORCAO) foi para nucleo/normas/aisc360_lote, o mesmo código na mesma ordem, e os
nomes continuam em aisc360_16. As linhas do lote e as razões saem IGUAIS (repr) às do arquivo de antes da divisão
(tirado do git e carregado como módulo à parte)."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.normas import NORMAS, aisc360_16 as A, aisc360_lote as L
from nucleo.normas.aisc360_16 import Secao
from testes.bateria_sap_box import tubo2

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "8781121"                      # memoria-tabelas-figuras com o lote dentro de nucleo/normas/aisc360_16.py
E, NU, FY = 200000.0, 0.3, 345.0


def _antes():
    try:
        txt = subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:nucleo/normas/aisc360_16.py"],
                             capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")
    spec = importlib.util.spec_from_loader("nucleo.normas.aisc360_antes_r50", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "nucleo.normas"                      # os imports relativos do arquivo (from . import aisc_h1)
    sys.modules[spec.name] = mod                           # as dataclasses do arquivo procuram o módulo
    try:
        exec(compile(txt, "aisc360_antes_r50", "exec"), mod.__dict__)
    finally:
        sys.modules.pop(spec.name, None)
    return mod


def _secoes():
    out = [Secao.do_sap(M.secao_catalogo(p, "A36")) for p in ("W250X32.7", "C150X12.2", "Pipe100STD", "HSS168.3X6.4")]
    return out + [Secao.do_sap(tubo2("R", 200.0, 120.0, 8.0, 6.0))]


def _linhas(mod, sec, kw):
    r = mod.preparar_lote(sec, E, NU, FY, 3500.0, **kw)
    if r is None:
        return None
    fixa, por_combo = r
    xs, m3 = [0.0, 875.0, 1750.0, 2625.0, 3500.0], [-12e6, 3e6, 9e6, 2e6, -7e6]
    return repr((fixa, por_combo("C1", xs, m3) if por_combo else None))


@pytest.mark.parametrize("kw", [dict(metodo="ASD"), dict(metodo="LRFD"), dict(metodo="ASD", edicao=22),
                                dict(metodo="LRFD", gama_m=1.15)])
def test_linhas_do_lote_iguais_as_de_antes(kw):
    antes = _antes()
    for sec in _secoes():
        assert _linhas(A, sec, kw) == _linhas(antes, sec, kw), (sec.forma, kw)


def test_razoes_iguais_as_de_antes():
    antes = _antes()
    rng = np.random.default_rng(50)
    n = 64
    P, Mh, M2, M3, V2, V3, T = (rng.normal(0, s, n) for s in (2e5, 3e7, 1e7, 3e7, 5e4, 5e4, 4e6))
    for sec in _secoes():
        for ed, f_novo, f_antes in ((16, A.razoes_lote, antes.razoes_lote),
                                    (22, A.razoes_lote_22, antes.razoes_lote_22)):
            fixa, por_combo = A.preparar_lote(sec, E, NU, FY, 3500.0, edicao=ed)
            lin = fixa if fixa is not None else por_combo("C1", [0.0, 3500.0], [1e6, -2e6])
            C = np.repeat(np.asarray(lin, float)[:, None], n, axis=1)  # uma coluna por estação, como no lote
            novo = f_novo(C, P, Mh, M2, M3, V2, V3, T)
            assert novo.tobytes() == f_antes(C, P, Mh, M2, M3, V2, V3, T).tobytes(), (sec.forma, ed)


def test_nomes_continuam_em_aisc360_16():
    assert A.preparar_lote is L.preparar_lote and A.razoes_lote is L.razoes_lote
    assert A.razoes_lote_22 is L.razoes_lote_22 and A.SEM_TORCAO is L.SEM_TORCAO
    assert A.razoes_lote.torcao and A.razoes_lote_22.torcao
    linhas = (RAIZ / "nucleo" / "normas" / "aisc360_16.py").read_text(encoding="utf-8").count("\n")
    assert linhas < 360 and NORMAS                                   # folga para a próxima mudança
