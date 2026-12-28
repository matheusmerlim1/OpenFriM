"""Rodada 56 de organização: nucleo/solver_montagem.py (383 linhas) → + nucleo/solver_penalidades (_penalidades e
_somar_camadas, as mesmas funções do commit 2cd55b6e — árvore sintática igual); solver_montagem._penalidades é o
mesmo objeto (testes e areas.py citam por ali); os dois cabem no limite e têm docstring."""
import ast
import subprocess

import pytest

from testes.test_organizacao_r55 import RAIZ, _funcoes

ANTES = "2cd55b6e"


def _antes(caminho: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:{caminho}"],
                              capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


def test_funcoes_movidas_iguais_e_nada_sumiu():
    antes = _funcoes(_antes("nucleo/solver_montagem.py"))
    fica = _funcoes((RAIZ / "nucleo/solver_montagem.py").read_text(encoding="utf-8"))
    foi = _funcoes((RAIZ / "nucleo/solver_penalidades.py").read_text(encoding="utf-8"))
    assert set(foi) == {"_penalidades", "_somar_camadas"} and not set(fica) & set(foi)
    assert set(fica) | set(foi) == set(antes)
    for nome, d in {**fica, **foi}.items():               # resolver_1a: guardar=None das cascas (tempo r56);
        assert d == antes[nome] or nome in ("resolver_1a", "_montar_esparsa"), nome   # K solta cedo (tempo r57)


def test_mesmo_objeto_tamanho_e_docstring():
    from nucleo import solver_montagem as SM, solver_penalidades as SP
    assert SM._penalidades is SP._penalidades
    for arq in ("nucleo/solver_montagem.py", "nucleo/solver_penalidades.py"):
        txt = (RAIZ / arq).read_text(encoding="utf-8")
        assert len(txt.splitlines()) <= 360 and max(len(x) for x in txt.splitlines()) <= 120
        assert ast.get_docstring(ast.parse(txt))
