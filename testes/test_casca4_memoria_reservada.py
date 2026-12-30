"""Casca-4 (15): a malha automática das cascas decide pela memória RESERVADA do SuperLU (achado do tempo-65): sob o
teto do limitador (Job Object) o que conta é o que o SuperLU reserva, que não acompanha a física. A estimativa
física (300 MB + 3,6 kB/GDL com 55 % do orçamento) dizia que o modelo de 28 tubos de 2 mm (211 mil GDL) cabia num
teto de 1,94 GB — e a 1ª ordem parou em SemMemoria. Tetos medidos (1ª ordem, malha automática sem ajuste, casca-4
29/dez): o caso que falhou nunca pode "caber"; o que rodou não pode ser recusado com mais de 1,6× o teto medido."""
import pytest

from nucleo import casca_malha_auto as A

FALHOU = [(210876, 1940.0), (242964, 1420.0), (941550, 4070.0)]       # (GDL, teto MB) → SemMemoria/MemoryError
RODOU = [(210876, 2090.0), (242964, 1940.0), (236328, 2630.0)]


def _cabe(gdl, teto):
    return A.mb_a_mais(A.mb_reservado(gdl), 0.0) <= A.FOLGA_RES * teto


@pytest.mark.parametrize("gdl, teto", FALHOU)
def test_o_que_falhou_nao_cabe(gdl, teto):
    assert not _cabe(gdl, teto)


@pytest.mark.parametrize("gdl, teto", RODOU)
def test_o_que_rodou_nao_fica_muito_longe(gdl, teto):
    assert _cabe(gdl, 1.6 * teto)


def test_a_estimativa_fisica_antiga_errava():
    """Regressão: com a de antes, o caso de 211 mil GDL em 1,94 GB "cabia"."""
    gdl, teto = FALHOU[0]
    assert A.mb_a_mais(A.mb_estimado(gdl), 0.0) <= A.FOLGA * teto


def test_ajuste_informa_as_duas(monkeypatch):
    from testes.test_casca_malha_auto import _galpao
    monkeypatch.setattr(A, "uso_processo_mb", lambda: 0.0)
    aj = A.ajuste(_galpao(), 1e9)
    assert aj["mb"] == pytest.approx(A.mb_reservado(aj["gdl"])) and aj["mb_fisica"] == A.mb_estimado(aj["gdl"])
    assert aj["mb"] > aj["mb_fisica"] and aj["fator"] == 1.0
