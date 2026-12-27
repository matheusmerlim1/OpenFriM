"""Rodada 53 de organização: arquivos de 362–363 linhas divididos. Cada função movida é o MESMO texto do arquivo de
antes da divisão (tirado do git, commit b6cf61a), os nomes continuam importáveis do módulo de antes como os mesmos
objetos e nada do módulo de antes sumiu."""
import ast
import inspect
import subprocess
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "b6cf61a"                       # último commit com os arquivos inteiros


def _antes(caminho: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:{caminho}"],
                              capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


def _fonte(obj) -> str:
    return inspect.getsource(obj).replace("\r\n", "\n").rstrip()


def _nomes_def(txt: str) -> set[str]:
    nomes = set()
    for n in ast.parse(txt).body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            nomes.add(n.name)
        elif isinstance(n, ast.Assign):
            nomes |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return nomes


DIVISOES = {
    ("nucleo/aparar_perfil.py", "nucleo.aparar_perfil", "nucleo.aparar_perfil_busca"):
        ("ref", "_colinear", "candidatas", "_dist_reta", "achar", "encontro_retas"),
    ("nucleo/perfil_composto.py", "nucleo.perfil_composto", "nucleo.perfil_composto_contato"):
        ("_clip_convexo", "_triangulos", "_area_comum", "area_sobreposta", "_dist_pts_segs", "distancia",
         "_grupos_ligados"),
}


@pytest.mark.parametrize("caminho,velho,novo", list(DIVISOES))
def test_mesmo_texto_reexportado_e_nada_some(caminho, velho, novo):
    import importlib
    V, N = importlib.import_module(velho), importlib.import_module(novo)
    txt = _antes(caminho)
    movidos = DIVISOES[(caminho, velho, novo)]
    proprios = {n for n, v in vars(N).items() if inspect.isfunction(v) and v.__module__ == novo}
    assert proprios == set(movidos)
    for nome in movidos:
        assert _fonte(getattr(N, nome)) in txt, nome
        assert getattr(V, nome) is getattr(N, nome), nome
    for nome in _nomes_def(txt):
        assert hasattr(V, nome), nome


def test_aparar_tol_e_mesmos_resultados():
    from nucleo import aparar_perfil as AP, aparar_perfil_busca as B
    assert AP.TOL == B.TOL == 1.0 and AP.TOL is B.TOL
    A, u = np.array([0.0, 0, 0]), np.array([1.0, 0, 0])
    C, v = np.array([5.0, -3, 2]), np.array([0.0, 1, 0])
    P, Q = AP.encontro_retas(A, u, C, v)
    assert np.allclose(P, [5, 0, 0]) and np.allclose(Q, [5, 0, 2]) and AP.encontro_retas(A, u, C, u) is None


def test_perfil_composto_contato_mesmos_resultados():
    from nucleo import perfil_composto as PC
    q = np.array([[0.0, 0], [10, 0], [10, 10], [0, 10]])
    assert PC.area_sobreposta([q], [q + [5, 5]]) == pytest.approx(25.0)
    assert PC.distancia([q], [q + [13, 0]]) == pytest.approx(3.0)
    assert PC._grupos_ligados(3, lambda i, j: {i, j} == {0, 2}) in ([[0, 2], [1]], [[1], [0, 2]])
