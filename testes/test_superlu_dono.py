"""Rodada 11 de tempo (23/dez): fatoração SuperLU feita numa thread e solta noutra não devolvia a memória (SciPy 1.17;
andaime grande: 33 GB reservados depois do F5 + verificação, e a memória de cálculo caía). nucleo/superlu_dono faz e
solta cada fatoração na mesma thread dona: mesmos números do splu, memória de volta, erro do splu sobe igual."""
import gc
import sys
import threading

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import splu as splu_scipy

from nucleo import solver_rapido as SR
from nucleo import superlu_dono as SD

OPC = dict(permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})


def _laplaciano(n):
    eye = sp.identity(n)
    t = sp.diags([-1, 2.5, -1], [-1, 0, 1], (n, n))
    return (sp.kron(sp.kron(t, eye), eye) + sp.kron(sp.kron(eye, t), eye) + sp.kron(sp.kron(eye, eye), t)).tocsc()


def _reservada_mb() -> float:
    import ctypes
    import ctypes.wintypes as w

    class PMC(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD)] + [(f"x{i}", ctypes.c_size_t) for i in range(8)]
    c = PMC()
    c.cb = ctypes.sizeof(PMC)
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(c), c.cb)
    return c.x6 / 2 ** 20                         # PagefileUsage = memória reservada (commit) do processo


def test_mesmos_numeros_e_solve_de_outra_thread():
    A = _laplaciano(12)
    b = np.random.default_rng(1).standard_normal(A.shape[0])
    x0 = splu_scipy(A, **OPC).solve(b)
    caixa = []
    t = threading.Thread(target=lambda: caixa.append(SD.splu(A, **OPC)))
    t.start()
    t.join()
    lu = caixa.pop()
    assert lu.solve(b).tobytes() == x0.tobytes()
    assert lu.shape == A.shape and lu.perm_c.tobytes() == splu_scipy(A, **OPC).perm_c.tobytes()
    assert SR.lu_simetrica(A)(b).tobytes() == x0.tobytes()


def test_erro_do_splu_sobe():
    A = sp.csc_matrix((3, 3))
    with pytest.raises(RuntimeError):
        SD.splu(A)
    with pytest.raises(np.linalg.LinAlgError):
        SR.lu_simetrica(A)


@pytest.mark.skipif(sys.platform != "win32", reason="memória reservada medida pela API do Windows")
def test_fatoracao_de_outra_thread_devolve_a_memoria():
    A = _laplaciano(32)        # tempo r45: 34³ × 3 rodadas (~9 s) → 32³ × 2 (~5 s); splu direto ainda prende ~470 MB

    def rodadas(fatorar):
        gc.collect()
        antes = _reservada_mb()
        for _ in range(2):
            caixa = []
            t = threading.Thread(target=lambda: caixa.append(fatorar(A, **OPC)))
            t.start()
            t.join()
            caixa.clear()                             # solta na thread principal
            gc.collect()
            SD.esperar()
        return _reservada_mb() - antes
    vaza = rodadas(splu_scipy)                       # o problema: splu direto não devolve
    assert vaza > 300, vaza                          # (se o SciPy corrigir, este teste avisa)
    assert rodadas(SD.splu) < 0.25 * vaza


def test_programa_termina_limpo():
    """As threads donas param no fim (antes: 'Exception ignored … TypeError' na saída e código 120)."""
    import subprocess
    from pathlib import Path
    cod = ("import sys; sys.path.insert(0, '.')\nimport scipy.sparse as sp, numpy as np\n"
           "from nucleo.superlu_dono import splu\n"
           "lu = splu(sp.identity(5, format='csc'))\n"
           "print(lu.solve(np.ones(5)).sum())\n")
    r = subprocess.run([sys.executable, "-P", "-c", cod], cwd=Path(__file__).resolve().parent.parent,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and r.stdout.strip() == "5.0" and "Exception" not in r.stderr, r.stderr
