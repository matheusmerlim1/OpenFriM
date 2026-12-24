"""Rodada 16: OpenBLAS com até 8 threads (nucleo/blas_threads) — posto antes do 1º numpy nos dois pontos de entrada,
sem passar o limite ao Code_Aster e respeitando o valor do usuário."""
import ast
import os
import subprocess
import sys
from pathlib import Path

from nucleo import blas_threads as BT

RAIZ = Path(__file__).resolve().parents[1]


def test_limite_so_acima_de_8_nucleos_e_sem_mexer_no_do_usuario():
    amb = {}
    assert BT.limitar(20, amb) == "8" and amb == {BT.VARIAVEL: "8"}
    amb = {}
    assert BT.limitar(8, amb) is None and amb == {}                     # até 8 núcleos: como estava
    amb = {BT.VARIAVEL: "3"}
    assert BT.limitar(64, amb) is None and amb == {BT.VARIAVEL: "3"}    # o do usuário vale


def test_programa_filho_sem_o_limite(monkeypatch):
    monkeypatch.setattr(BT, "_posto", [])
    monkeypatch.delenv(BT.VARIAVEL, raising=False)
    assert BT.ambiente_filho() is None                                   # nada posto: herda tudo
    monkeypatch.setattr(os, "cpu_count", lambda: 20)
    assert BT.limitar() == "8" and os.environ[BT.VARIAVEL] == "8"
    filho = BT.ambiente_filho()
    assert BT.VARIAVEL not in filho and filho["PATH"] == os.environ["PATH"]
    monkeypatch.setenv(BT.VARIAVEL, "2")                                 # mudado depois (usuário): herda
    assert BT.ambiente_filho() is None


def _antes_do_numpy(arq: Path, funcao: str | None = None) -> None:
    """A chamada blas_threads.limitar() vem antes de qualquer import (o numpy vem pelo pyvista/nucleo)."""
    corpo = ast.parse(arq.read_text(encoding="utf-8")).body
    if funcao:
        corpo = next(n for n in corpo if isinstance(n, ast.If)).body
    ordem = []
    for n in corpo:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            ordem += [a.name if isinstance(n, ast.Import) else f"{n.module}.{a.name}" for a in n.names]
        elif isinstance(n, ast.Expr) and ast.unparse(n.value) == "blas_threads.limitar()":
            ordem.append("limitar()")
    k = ordem.index("limitar()")
    assert ordem[k - 1] == "nucleo.blas_threads"
    assert all(m.split(".")[0] in ("__future__", "sys", "traceback", "pathlib", "multiprocessing")   # freeze_support
               for m in ordem[:k - 1]), ordem


def test_pontos_de_entrada_limitam_antes_do_numpy():
    _antes_do_numpy(RAIZ / "interface" / "app.py")
    _antes_do_numpy(RAIZ / "opensees_interface.py", "__main__")


def test_numpy_carregado_depois_fica_com_8_threads():
    cod = ("import os; os.cpu_count = lambda: 20\n"
           "from nucleo import blas_threads; blas_threads.limitar()\n"
           "import numpy, sys; print(os.environ.get('OPENBLAS_NUM_THREADS'), 'numpy' in sys.modules)")
    amb = {k: v for k, v in os.environ.items() if k != BT.VARIAVEL}
    amb["PYTHONPATH"] = str(RAIZ)
    out = subprocess.run([sys.executable, "-P", "-c", cod], capture_output=True, text=True, env=amb, timeout=120)
    assert out.stdout.split() == ["8", "True"], out.stderr
