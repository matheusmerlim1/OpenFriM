"""Erros 45 (4): o núcleo limita as threads do OpenBLAS (nucleo/__init__ → nucleo.blas_threads) também sem a
interface — conferência do galpão no limitador de memória travava (ver test_erros45_memoria_lote)."""
import os
import subprocess
import sys
from pathlib import Path


def test_nucleo_limita_o_openblas_sem_a_interface():
    """Script que usa só o núcleo (conferência, bateria): antes o OpenBLAS do numpy e o do scipy abriam uma thread
    por núcleo (~32 MB reservados cada) — +650 MB na 1ª fatoração do galpão com 20 núcleos."""
    raiz = str(Path(__file__).resolve().parents[1])
    amb = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
    amb["PYTHONPATH"] = raiz
    r = subprocess.run([sys.executable, "-P", "-c", "import os, nucleo; print(os.environ.get('OPENBLAS_NUM_THREADS'))"],
                       cwd=raiz, env=amb, capture_output=True, text=True, timeout=60)
    n = os.cpu_count() or 1
    assert r.stdout.strip() == ("8" if n > 8 else "None"), r.stderr
