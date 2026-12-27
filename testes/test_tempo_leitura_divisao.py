"""Rodada 49 de tempo/organização: nucleo/sap/leitura.py (392 linhas) dividido — o fim do modelo_de_tabelas (casos e
combinações; tabelas próprias do programa e dos módulos) foi para nucleo/sap/leitura_casos, o mesmo código na mesma
ordem. Os modelos dos usuários simulados (andaime, galpão, pórtico) e o 2L antigo saem IGUAIS aos da leitura de antes
da divisão (o arquivo de antes, tirado do git, carregado como módulo à parte)."""
import dataclasses
import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "afaf2b8"                    # último commit com o modelo_de_tabelas inteiro em nucleo/sap/leitura.py
ARQS = [RAIZ / "testes" / "usuarios" / "modelos" / f"{n}.$2k" for n in ("andaime", "galpao", "portico")] + \
    [RAIZ / "testes" / "erro_2l_antiga.$2k"]


def _leitura_antes():
    try:
        txt = subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:nucleo/sap/leitura.py"], capture_output=True,
                             check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para a leitura de antes")
    spec = importlib.util.spec_from_loader("leitura_antes_r49", loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(txt, "leitura_antes_r49", "exec"), mod.__dict__)
    sys.modules.pop("leitura_antes_r49", None)
    return mod


def _plano(x):
    """Valor comparável: numpy → lista, objetos → dicionário dos campos."""
    if isinstance(x, np.ndarray):
        return ("nd", x.dtype.str, x.shape, x.tolist())
    if isinstance(x, dict):
        return {str(k): _plano(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plano(v) for v in x]
    if isinstance(x, (set, frozenset)):
        return sorted(repr(v) for v in x)
    if dataclasses.is_dataclass(x):
        return (type(x).__name__, _plano(dataclasses.asdict(x)))
    if hasattr(x, "__dict__") and not callable(x):
        return (type(x).__name__, _plano(vars(x)))
    return x


def test_arquivos_com_folga():
    for arq in ("leitura.py", "leitura_casos.py"):
        assert len((RAIZ / "nucleo" / "sap" / arq).read_text(encoding="utf-8").splitlines()) < 330, arq


@pytest.mark.parametrize("arq", ARQS, ids=lambda p: p.stem)
def test_mesmo_modelo_que_antes(arq):
    from nucleo.sap.leitura import ler_sap
    antes = _leitura_antes()
    a, b = antes.ler_sap(arq), ler_sap(arq)
    assert set(vars(a)) == set(vars(b))
    for k in vars(a):
        assert _plano(getattr(a, k)) == _plano(getattr(b, k)), k
