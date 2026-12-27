"""Rodada 51 de tempo/organização: nucleo/sap/malha_leve.py (370 linhas) dividido — as cargas distribuídas em lote
(_medias, _estrutura, _bloco, _estrutura_arrays, estrutura_cg, estrutura_casos, _juntar, _bloco_est) foram para
nucleo/sap/malha_leve_estrutura. Cada função é o MESMO texto do arquivo de antes da divisão (tirado do git) e os nomes
continuam importáveis de nucleo.sap.malha_leve como os mesmos objetos."""
import inspect
import subprocess
from pathlib import Path

import pytest

from nucleo.sap import malha_leve as ML, malha_leve_estrutura as MLE

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "e91d13b"                      # último commit com as cargas em lote dentro de malha_leve.py
NOMES = ("_medias", "_estrutura", "_bloco", "_estrutura_arrays", "estrutura_cg", "estrutura_casos", "_juntar",
         "_bloco_est")


def _antes() -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:nucleo/sap/malha_leve.py"],
                              capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


@pytest.mark.parametrize("nome", NOMES)
def test_funcao_igual_a_de_antes(nome):
    txt = _antes()
    novo = inspect.getsource(getattr(MLE, nome)).replace("\r\n", "\n").rstrip()
    assert novo in txt, nome


def test_reexportados():
    for nome in NOMES:
        assert getattr(ML, nome) is getattr(MLE, nome), nome
    antes = _antes()
    for nome in ("preparo", "compacto"):              # o resto continua em malha_leve.py
        assert getattr(ML, nome).__module__ == ML.__name__ and f"def {nome}(" in antes
