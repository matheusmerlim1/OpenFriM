"""Rodada 51 de tempo/organização: interface/janela/simbolos.py (370 linhas) dividido — _desenhar_cargas (setas das
cargas) e as constantes da seta da memória foram para interface/janela/simbolos_cargas (SimbolosCargasMixin, de quem
SimbolosMixin herda). O método é o MESMO texto do arquivo de antes da divisão (tirado do git) e a Janela o acha como
antes; os nomes continuam importáveis de interface.janela.simbolos."""
import inspect
import subprocess
from pathlib import Path

import pytest

from interface.janela import simbolos as SB, simbolos_cargas as SC

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "e91d13b"                      # último commit com as setas das cargas dentro de simbolos.py


def _antes() -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:interface/janela/simbolos.py"],
                              capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


def test_metodo_igual_ao_de_antes():
    txt = _antes()
    velho = txt[txt.index("    def _desenhar_cargas("):]
    novo = inspect.getsource(SC.SimbolosCargasMixin._desenhar_cargas).replace("\r\n", "\n")
    assert novo.rstrip() == velho.rstrip()


def test_nomes_e_heranca():
    assert SB.COR_SETA_FIG == "#d50000" and SB.COMP_SETA_FIG == 0.09
    assert SB.COR_SETA_FIG is SC.COR_SETA_FIG and SB.COMP_SETA_FIG is SC.COMP_SETA_FIG
    assert issubclass(SB.SimbolosMixin, SC.SimbolosCargasMixin)
    from interface.app import Janela
    assert Janela._desenhar_cargas is SC.SimbolosCargasMixin._desenhar_cargas
    antes = _antes()
    for nome in ("_apoios", "_setas", "_numeros", "_desenhar_links"):     # o resto continua em simbolos.py
        assert getattr(Janela, nome).__module__ == SB.__name__ and f"def {nome}(" in antes
