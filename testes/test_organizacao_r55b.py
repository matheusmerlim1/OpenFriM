"""Rodada 55 de organização (2ª parte): mais dois arquivos de teste perto de 400 linhas divididos em dois —
test_simulacoes (380) → + test_simulacoes_casos e test_sap2000 (377) → + test_sap2000_leitura. Cada função (teste,
auxiliar, fixture) é o MESMO código do commit 5b0db5a0 (árvore sintática igual), nada sumiu nem ficou repetido, cada
arquivo tem docstring e cabe no limite; linha acima de 120 colunas só a que já havia (tabelas de texto do SAP2000)."""
import ast
import subprocess

import pytest

from testes.test_organizacao_r55 import RAIZ, _funcoes

ANTES = "5b0db5a0"
CASOS = [("testes/test_simulacoes.py", "testes/test_simulacoes_casos.py"),
         ("testes/test_sap2000.py", "testes/test_sap2000_leitura.py")]


def _antes(caminho: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:{caminho}"],
                              capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


@pytest.mark.parametrize("arq, novo", CASOS)
def test_funcoes_movidas_iguais_e_nada_sumiu(arq, novo):
    antes = _funcoes(_antes(arq))
    fica = _funcoes((RAIZ / arq).read_text(encoding="utf-8"))
    foi = _funcoes((RAIZ / novo).read_text(encoding="utf-8"))
    testes_foi = {n for n in foi if n.startswith("test_")}
    assert testes_foi and not testes_foi & set(fica)              # nenhum teste nos dois (rodaria 2×)
    assert set(fica) | set(foi) == set(antes)
    for nome, d in {**fica, **foi}.items():
        assert d == antes[nome], nome


@pytest.mark.parametrize("arq, novo", CASOS)
def test_tamanho_docstring_e_linhas(arq, novo):
    longas_antes = {x for x in _antes(arq).splitlines() if len(x) > 120}
    for a in (arq, novo):
        txt = (RAIZ / a).read_text(encoding="utf-8")
        assert len(txt.splitlines()) <= 300 and ast.get_docstring(ast.parse(txt))
        assert {x for x in txt.splitlines() if len(x) > 120} <= longas_antes
