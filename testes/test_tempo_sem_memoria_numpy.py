"""Tempo r66 (achado do casca-4): com o estimador da malha contornado, a falta de memória fora do SuperLU (montagem
das cascas, vetores do numpy) chegava ao usuário como "_ArrayMemoryError: Unable to allocate …"; agora vira
SemMemoria, com o texto claro de sempre (feche outros programas, malhas maiores, análise em barras)."""
import numpy as np
import pytest

from nucleo import projeto_motores as PM
from nucleo.superlu_dono import SemMemoria
from testes.test_tempo_rodar_sem_completo import _projeto


def test_array_memory_error_vira_sem_memoria(tmp_path, monkeypatch):
    proj, combos = _projeto(tmp_path, "p")

    def falta(*_a, **_k):
        np.empty(1 << 58, np.uint8)                    # numpy._core._exceptions._ArrayMemoryError
    monkeypatch.setattr(PM, "resolver_2a_ordem", falta)
    with pytest.raises(SemMemoria) as e:
        proj.rodar(combos[0], "2a", "interno")
    assert "equações" in str(e.value) and isinstance(e.value.__cause__, MemoryError)
    assert "Unable to allocate" not in str(e.value)
    n = 6 * len(proj.malha_geo(combos[0]).nos)
    assert f"({n} " in str(e.value)


def test_outros_erros_sobem_como_antes(tmp_path, monkeypatch):
    proj, combos = _projeto(tmp_path, "q")
    monkeypatch.setattr(PM, "resolver_2a_ordem", lambda *_a, **_k: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        proj.rodar(combos[0], "2a", "interno")
