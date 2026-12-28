"""Tempo r60 (1): comprimentos destravados (nucleo.normas.destravado.fatores) com o travamento dos nós em lote
(nucleo.normas.destravado_lote) e uma norma por barra — os mesmos (kx, ky, kz), na mesma ordem, e as mesmas barras
"pelo objeto" da conta barra a barra de antes (arquivo tirado do git), inclusive com peça exatamente no limite
SENO_MIN (inclinação 1:3, refeita com o produto de antes)."""
import importlib.util
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.normas import destravado as D
from testes import modelos_grandes as MG
from testes.modelos_galpao import galpao

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "b26e532c"                     # último commit com a conta barra a barra


def _antes():
    try:
        txt = subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:nucleo/normas/destravado.py"],
                             capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")
    spec = importlib.util.spec_from_loader("nucleo.normas.destravado_antes_r60", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "nucleo.normas"
    sys.modules[spec.name] = mod
    try:
        exec(compile(txt, "destravado_antes_r60", "exec"), mod.__dict__)
    finally:
        sys.modules.pop(spec.name, None)
    return mod


def _limite():
    """Pilar contínuo de 3 pedaços com escoras de 1 na horizontal para 3 na vertical (componente horizontal
    exatamente 1/√10 = SENO_MIN) e 0,97 / 1,03 para 3."""
    m = M.novo_modelo()
    m.secoes["T"] = M.secao_parametrica("T", "Pipe", "A36", 48.3, tw=3.68)
    m.secoes["E"] = M.secao_parametrica("E", "Pipe", "A36", 33.4, tw=3.38)
    col = [M.adicionar_no(m, 0, 0, 1000 * k) for k in range(4)]
    for k in range(3):
        M.adicionar_barra(m, col[k], col[k + 1], "T")
    M.definir_apoio(m, col[0], M.APOIOS["Rótula (fixo)"])
    for k, run in ((1, 1000.0), (2, 970.0), (3, 1030.0)):
        p = M.adicionar_no(m, run, 0, 1000 * k + 3000)
        M.definir_apoio(m, p, M.APOIOS["Rótula (fixo)"])
        M.adicionar_barra(m, p, col[k], "E")
        q = M.adicionar_no(m, 0, run, 1000 * k + 3000)
        M.definir_apoio(m, q, M.APOIOS["Rótula (fixo)"])
        M.adicionar_barra(m, q, col[k], "E")
    return m


MODELOS = {"andaime": lambda: MG.andaime_grande(6, 2, 4, 1), "solto": lambda: MG.andaime_solto(3, 1, 2, 1),
           "misto": MG.portico_misto, "galpao": lambda: galpao(2, 4, n_combos=1, n_strength=1), "limite": _limite}


@pytest.mark.parametrize("nome", list(MODELOS))
def test_iguais_aos_de_antes(nome):
    A = _antes()
    m = MODELOS[nome]()
    pa, pb = set(), set()
    a, b = A.fatores(m, pa), D.fatores(m, pb)
    assert list(a) == list(b) and pa == pb
    assert all(np.array(a[f]).tobytes() == np.array(b[f]).tobytes() for f in a)
    assert A.fatores(m) == D.fatores(m)


def test_limite_exato_refeito_um_a_um(monkeypatch):
    from nucleo.normas import destravado_lote as DL
    m = _limite()
    ref = _antes().fatores(m)
    monkeypatch.setattr(DL, "PERTO", 0.0)              # sem refazer: o lote decidiria sozinho
    sem = D.fatores(m)
    monkeypatch.setattr(DL, "PERTO", 1e-9)
    assert D.fatores(m) == ref
    assert len(sem) == len(ref)
    n = []
    orig = DL.np.flatnonzero
    monkeypatch.setattr(DL.np, "flatnonzero", lambda x: (n.append(len(orig(x))), orig(x))[1])
    D.fatores(m)
    assert n[0] > 0                                    # houve produto perto do limite, refeito um a um


def test_sem_eixos_e_vazio():
    class S:
        barras, juntas = {}, {}
    assert D.fatores(S()) == {}
    m = M.novo_modelo()
    assert D.fatores(m) == _antes().fatores(m) == {}


def test_mais_rapido_no_andaime():
    A = _antes()
    m = MG.andaime_grande(12, 4, 6, 1)

    def tempo(fn):
        best = 9e9
        for _ in range(3):
            t = time.perf_counter()
            fn(m)
            best = min(best, time.perf_counter() - t)
        return best
    assert tempo(D.fatores) < 0.8 * tempo(A.fatores)
