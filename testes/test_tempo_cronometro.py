"""testes/cronometro (r48): a comparação de tempo intercalada com mínimo e novas tentativas passa quando a forma
nova é mais rápida mesmo com uma pausa no meio de uma medida, e continua falhando quando não é."""
import time

import pytest

from testes import cronometro as C


def test_pausa_numa_medida_nao_derruba():
    pausas = [0.05]                                    # 1ª chamada da rápida "pega" uma pausa do sistema

    def rapida():
        if pausas:
            time.sleep(pausas.pop())

    C.mais_rapida(rapida, lambda: time.sleep(0.01))


def test_mais_lenta_continua_falhando():
    tentativas = []

    def lenta():
        tentativas.append(1)
        time.sleep(0.01)
    with pytest.raises(AssertionError):
        C.mais_rapida(lambda: time.sleep(0.003), lenta, fator=0.1, rodadas=2, tentativas=3)
    assert len(tentativas) == 6                       # refeita do zero em cada tentativa


def test_folga_e_fator():
    ok, tr, tl = C.comparar(lambda: None, lambda: None, fator=1.0, folga=0.01)
    assert ok and tr >= 0 and tl >= 0
