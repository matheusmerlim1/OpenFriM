"""Rodada 55 de organização: três arquivos de teste perto de 400 linhas divididos em dois —
test_interface_sw_membro_fixacao (389) → + test_interface_sw_membro_analise, test_andaime_ui (389) →
+ test_andaime_ui_edicao, test_esboco_ui (382) → + test_esboco_ui_atalhos. Cada função (teste, auxiliar, fixture) é
o MESMO código do commit 8fc011a (árvore sintática igual; quatro linhas longas re-quebradas), nada sumiu nem ficou
repetido, e cada arquivo tem docstring e cabe no limite."""
import ast
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "8fc011a"
CASOS = [("testes/test_interface_sw_membro_fixacao.py", "testes/test_interface_sw_membro_analise.py"),
         ("testes/test_andaime_ui.py", "testes/test_andaime_ui_edicao.py"),
         ("testes/test_esboco_ui.py", "testes/test_esboco_ui_atalhos.py")]


def _antes(caminho: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:{caminho}"],
                              capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


def _funcoes(txt: str) -> dict:
    """{nome: árvore sintática} das funções do módulo; a docstring com os espaços normalizados (uma linha longa
    re-quebrada no limite de 120 colunas não muda o texto)."""
    out = {}
    for n in ast.parse(txt).body:
        if isinstance(n, ast.FunctionDef):
            doc = n.body[0] if n.body and isinstance(n.body[0], ast.Expr) else None
            if doc is not None and isinstance(doc.value, ast.Constant) and isinstance(doc.value.value, str):
                doc.value.value = " ".join(doc.value.value.split())
            out[n.name] = ast.dump(n)
    return out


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


@pytest.mark.parametrize("arq", [a for caso in CASOS for a in caso])
def test_tamanho_e_docstring(arq):
    txt = (RAIZ / arq).read_text(encoding="utf-8")
    assert len(txt.splitlines()) <= 300 and max(len(x) for x in txt.splitlines()) <= 120
    assert ast.get_docstring(ast.parse(txt))
