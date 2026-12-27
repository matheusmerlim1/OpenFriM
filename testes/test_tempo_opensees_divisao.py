"""Rodada 50 de tempo/organização: nucleo/opensees.py (384 linhas) dividido — eixos_z, eixos_lote e cortante_pdelta
foram para nucleo/opensees_eixos, o mesmo código na mesma ordem, e os nomes continuam em opensees. Eixos e
cortantes saem IGUAIS byte a byte aos do arquivo de antes da divisão (tirado do git e carregado à parte)."""
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from nucleo import opensees as O, opensees_eixos as OE
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "0914bb5"                      # último commit com os eixos dentro de nucleo/opensees.py


def _antes():
    try:
        txt = subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:nucleo/opensees.py"],
                             capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")
    spec = importlib.util.spec_from_loader("nucleo.opensees_antes_r50", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "nucleo"
    sys.modules[spec.name] = mod
    try:
        exec(compile(txt, "opensees_antes_r50", "exec"), mod.__dict__)
    finally:
        sys.modules.pop(spec.name, None)
    return mod


def _malhas():
    out = []
    for m in (MG.andaime_grande(3, 1, 2, 2), MG.portico_misto()):
        out.append(montar_mastan(m, next(iter(m.combos)))[0])
    return out


def test_eixos_iguais_aos_de_antes():
    antes = _antes()
    rng = np.random.default_rng(50)
    xi, xj = rng.normal(0, 1e3, (40, 3)), rng.normal(0, 1e3, (40, 3))
    xj[:5, :2] = xi[:5, :2]                                           # verticais
    beta = np.where(rng.random(40) < 0.5, 0.0, rng.normal(0, 1, 40))
    assert O.eixos_z(xi, xj, beta).tobytes() == antes.eixos_z(xi, xj, beta).tobytes()
    for mod in _malhas():
        for a, b in zip(O.eixos_lote(mod), antes.eixos_lote(mod)):
            assert a.tobytes() == b.tobytes()


def test_cortante_pdelta_igual_ao_de_antes():
    antes = _antes()
    rng = np.random.default_rng(51)
    for mod in _malhas():
        nn, nb = len(mod.nos), len(mod.barras)
        base = [SimpleNamespace(desloc=rng.normal(0, 5, (nn, 6)), esforcos=rng.normal(0, 1e4, (nb, 12)))
                for _ in range(2)]
        copia = [SimpleNamespace(desloc=r.desloc.copy(), esforcos=r.esforcos.copy()) for r in base]
        O.cortante_pdelta(base, mod)
        antes.cortante_pdelta(copia, mod)
        assert all(a.esforcos.tobytes() == b.esforcos.tobytes() for a, b in zip(base, copia))


def test_nomes_continuam_em_opensees():
    assert O.eixos_z is OE.eixos_z and O.eixos_lote is OE.eixos_lote and O.cortante_pdelta is OE.cortante_pdelta
    linhas = (RAIZ / "nucleo" / "opensees.py").read_text(encoding="utf-8").count("\n")
    assert linhas < 360
