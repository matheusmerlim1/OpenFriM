"""Rodada 32 de tempo: o paralelismo (flambagem em processos, rodadas em threads, K livres guardadas) conta o teto do
Job Object quando o processo roda dentro de um (o limitador de 1/6 da RAM) — antes só a RAM livre do sistema: dentro
do limitador o pytest principal já ocupava ~1,9 GB do teto de 3 GB e a flambagem abria 7 processos (MemoryError);
agora vale o menor entre 1/6 da RAM livre e o que resta no job."""
import subprocess
import sys
import textwrap

import pytest

from nucleo import flambagem_processos as FPR
from nucleo import paralelo as PA

RAIZ = __file__.rsplit("testes", 1)[0]


def test_orcamento_e_o_menor_entre_ram_e_job(monkeypatch):
    monkeypatch.setattr(PA, "ram_livre_mb", lambda: 6000.0)
    monkeypatch.setattr(PA, "job_livre_mb", lambda: None)
    assert PA.orcamento_mb() == 1000.0                                  # fora de job: 1/6 da RAM livre
    monkeypatch.setattr(PA, "job_livre_mb", lambda: 400.0)
    assert PA.orcamento_mb() == 400.0                                   # job com pouco espaço: o job
    monkeypatch.setattr(PA, "job_livre_mb", lambda: 5000.0)
    assert PA.orcamento_mb() == 1000.0                                  # job folgado: a RAM


def test_processos_e_trabalhadores_respeitam_o_job(monkeypatch):
    monkeypatch.delenv("OPENFRIM_SEM_PARALELO", raising=False)
    monkeypatch.delenv("OPENFRIM_FLAMB_SERIAL", raising=False)
    monkeypatch.setattr(PA.os, "cpu_count", lambda: 20)
    monkeypatch.setattr(PA, "ram_livre_mb", lambda: 30000.0)            # 1/6 = 5 GB
    g = 27684
    mb = FPR.mb_por_lugar(g)
    monkeypatch.setattr(PA, "job_livre_mb", lambda: None)
    assert FPR.processos(7, g, nucleos=20) == 7
    monkeypatch.setattr(PA, "job_livre_mb", lambda: 1085.0)             # medido dentro do limitador
    assert FPR.processos(7, g, nucleos=20) == int(1085.0 // mb) == 1    # erros-45: com a thread do principal
    assert PA.trabalhadores(10, 300.0) == 3
    assert FPR.processos(7, g, ram_mb=6 * mb * 3.5, nucleos=20) == 3    # ram_mb explícito (testes): só ele


@pytest.mark.skipif(sys.platform != "win32", reason="Job Object só no Windows")
def test_job_livre_le_o_teto_do_job_real():
    """Num processo filho que entra num job com teto de 512 MB, job_livre_mb fica abaixo de 512 (menos o uso do
    próprio processo) e orcamento_mb não passa dele; fora de job (o filho antes de entrar): None."""
    codigo = textwrap.dedent("""
        import ctypes, ctypes.wintypes as w, sys
        sys.path.insert(0, sys.argv[1])
        from nucleo import paralelo as PA
        antes = PA.job_livre_mb()
        class B(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", w.DWORD), ("f", ctypes.c_size_t),
                        ("g", w.DWORD), ("h", w.DWORD)]
        class E(ctypes.Structure):
            _fields_ = [("B", B), ("io", ctypes.c_uint64 * 6), ("p", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("q", ctypes.c_size_t), ("r", ctypes.c_size_t)]
        k = ctypes.windll.kernel32
        k.CreateJobObjectW.restype = ctypes.c_void_p
        k.GetCurrentProcess.restype = ctypes.c_void_p
        job = k.CreateJobObjectW(None, None)
        info = E()
        info.B.LimitFlags = 0x200
        info.JobMemoryLimit = 512 * 2 ** 20
        assert k.SetInformationJobObject(ctypes.c_void_p(job), 9, ctypes.byref(info), ctypes.sizeof(info))
        assert k.AssignProcessToJobObject(ctypes.c_void_p(job), ctypes.c_void_p(k.GetCurrentProcess()))
        print(antes is None or antes > 0, PA.job_livre_mb(), PA.orcamento_mb())
    """)
    out = subprocess.run([sys.executable, "-P", "-c", codigo, RAIZ], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    ok, job, orc = out.stdout.split()
    assert ok == "True"
    assert 0 < float(job) < 512 and float(orc) <= float(job)
