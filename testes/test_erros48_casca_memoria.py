"""Regressão (erros-48): a malha automática das cascas contava duas vezes a memória que o processo já ocupa — a
estimativa (300 MB de base + 3,6 kB/GDL) é o pico do processo inteiro e o orçamento (RAM livre / resto do Job
Object) já desconta o processo. Na suíte inteira sob o limitador (processo com ~1,8 GB num teto de 2,2 GB) a coluna
de 20 cascas de test_casca3_flambagem era recusada ("~0,3 GB estimados, 0,4 GB livres") e o teste via λ = None."""
from nucleo import casca_config as CC
from nucleo import casca_malha_auto as A
from testes import bateria_sap_casca3 as B


def test_processo_cheio_ainda_cabe_uma_malha_pequena(monkeypatch):
    m, _ = B.modelo("coluna")
    CC.definir_modelo(m, "cascas")
    monkeypatch.setattr(A, "uso_processo_mb", lambda: 1800.0)
    aj = A.ajuste(m, 400.0)                                  # 0,4 GB livres: sobra para ~20 cascas
    assert aj["cabe"] and aj["fator"] == 1.0
    monkeypatch.setattr(A, "uso_processo_mb", lambda: 0.0)   # processo vazio: a base de 300 MB inteira conta
    assert not A.ajuste(m, 300.0)["cabe"]       # casca-4: reservada 300 MB + 9 kB/GDL > 85 % de 300 MB


def test_a_mais_desconta_no_maximo_a_base():
    assert A.mb_a_mais(1000.0, 0.0) == 1000.0
    assert A.mb_a_mais(1000.0, 120.0) == 880.0
    assert A.mb_a_mais(1000.0, 5000.0) == 1000.0 - A.MB_BASE      # o que passa da base não é crédito
    assert A.mb_a_mais(1000.0, -3.0) == 1000.0


def test_uso_do_processo_medido():
    assert 10.0 < A.uso_processo_mb() < 1e6
