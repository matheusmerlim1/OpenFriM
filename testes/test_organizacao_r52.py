"""Rodada 52 de tempo/organização: arquivos de 365–370 linhas divididos. Cada função/método movido é o MESMO texto do
arquivo de antes da divisão (tirado do git, commit 9e2fe58), os nomes continuam importáveis do módulo de antes como os
mesmos objetos e o comportamento é o mesmo (o módulo de antes é carregado do git e comparado)."""
import ast
import inspect
import subprocess
import sys
import types
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "9e2fe58"                       # último commit com os arquivos inteiros


def _antes(caminho: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:{caminho}"],
                              capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


def _modulo_antes(caminho: str, nome: str):
    """O módulo de antes, executado de novo a partir do texto do git (sem registrar no lugar do atual)."""
    m = types.ModuleType(nome + "_antes_r52")
    m.__file__ = str(RAIZ / caminho)
    sys.modules[m.__name__] = m
    try:
        exec(compile(_antes(caminho), m.__file__, "exec"), m.__dict__)
    finally:
        sys.modules.pop(m.__name__, None)
    return m


def _fonte(obj) -> str:
    return inspect.getsource(obj).replace("\r\n", "\n").rstrip()


def _nomes_def(txt: str, classe: str | None = None) -> set[str]:
    """Nomes de nível de módulo (ou métodos da classe) definidos no texto."""
    arv = ast.parse(txt)
    corpo = arv.body
    if classe:
        corpo = next(n for n in arv.body if isinstance(n, ast.ClassDef) and n.name == classe).body
    nomes = set()
    for n in corpo:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            nomes.add(n.name)
        elif isinstance(n, ast.Assign):
            nomes |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return nomes


# ---------------------------------------------------------------- chumbador_esquema (370) → + chumbador_esquema_base
CH = "interface/chumbador_esquema.py"
CH_BASE = ("_medir_padrao", "_n", "diametro", "_Vista", "_Esquema")


@pytest.mark.parametrize("nome", CH_BASE)
def test_chumbador_base_mesmo_texto(nome):
    from interface import chumbador_esquema_base as B
    assert _fonte(getattr(B, nome)) in _antes(CH), nome


def test_chumbador_reexporta_e_nada_some():
    from interface import chumbador_esquema as ES, chumbador_esquema_base as B
    for nome in CH_BASE:
        assert getattr(ES, nome) is getattr(B, nome), nome
    for nome in _nomes_def(_antes(CH)):
        assert hasattr(ES, nome), nome
    from interface import sapata_esquema as SA                     # usa _Esquema, _Vista e _n de chumbador_esquema
    assert SA._Esquema is B._Esquema and SA._Vista is B._Vista and SA._n is B._n


def test_chumbador_mesmo_desenho():
    from interface import chumbador_esquema as ES
    from nucleo import chumbadores_dados as D
    velho = _modulo_antes(CH, "chumbador_esquema")
    casos = ({}, {"borda": 150, "ha": 300, "graute": True, "linhas": 3, "tipo": "pre"},
             {"borda": 5000, "ha": 9000, "sx": 600, "sy": 80, "colunas": 4}, {"linhas": 1, "colunas": 3, "sx": 150},
             {"ligacao": "ressalto", "tipo": "pre", "laje": 150, "n": 6},
             {"ligacao": "ressalto", "tipo": "pre", "laje": 0, "bx": 600, "by": 400},
             {"material": "CA-50", "d": "V16", "ponta": "gancho", "tipo": "pre", "borda": 300})
    for kw in casos:
        v = dict(D.PADRAO, **kw)
        for W, H, medir in ((400, 380, None), (260, 500, lambda t: (6.5 * len(t), 12.0))):
            assert ES.esquema(v, W, H, medir) == velho.esquema(v, W, H, medir), kw
        assert ES.diametro(v) == velho.diametro(v)
