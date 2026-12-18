"""Molas das liberações (FRAME RELEASE ASSIGNMENTS 2 - PARTIAL FIXITY) no .$2k — regressão de 18/dez: o arquivo
gravado pelo programa não guardava as molas de extremidade das barras e a leitura as trocava por rótula."""
import pytest

from nucleo.conversor_sap import ler_sap
from nucleo.modelador import (adicionar_barra, adicionar_no, definir_rotulas, escrever_s2k, novo_modelo,
                              secao_para)


def _modelo_sap():
    m = novo_modelo()
    a, b = adicionar_no(m, 0, 0, 0), adicionar_no(m, 3000, 0, 0)
    f = adicionar_barra(m, a, b, secao_para(m, "W150X29.8"))
    definir_rotulas(m, f, ("M3I", "M2I"), ("M3J",), molas={"M3I": 2.5e9, "M2I": 7.0e8, "M3J": 1.0e9})
    return m, f


def test_s2k_ida_e_volta_guarda_as_molas(tmp_path):
    m, f = _modelo_sap()
    arq = escrever_s2k(m, tmp_path / "molas.$2k")
    txt = arq.read_text(encoding="utf-8", errors="replace")
    assert "FRAME RELEASE ASSIGNMENTS 2 - PARTIAL FIXITY" in txt
    m2 = ler_sap(arq)
    f2 = next(iter(m2.barras))
    b = m2.barras[f2]
    assert set(b["rel_i"]) == {"M3I", "M2I"} and b["rel_j"] == ("M3J",)
    assert b["mola"] == pytest.approx({"M3I": 2.5e9, "M2I": 7.0e8, "M3J": 1.0e9})
    escrever_s2k(m2, tmp_path / "de_novo.$2k")                      # ida e volta de novo: nada muda
    assert ler_sap(tmp_path / "de_novo.$2k").barras[f2]["mola"] == pytest.approx(b["mola"])


def test_s2k_em_outra_unidade(tmp_path):
    """kN, m: rigidez de giro em kN·m/rad → N·mm/rad (× 10⁶)."""
    from nucleo.sap.leitura import _molas_parciais
    assert _molas_parciais({"M3I": 250, "V2I": 4}, ("M3I", "V2I"), 1000.0, 1000.0) == \
        pytest.approx({"M3I": 2.5e8, "V2I": 4.0})


def test_tirar_a_rotula_tira_a_mola():
    m, f = _modelo_sap()
    definir_rotulas(m, f, ("M3I",), ())
    assert m.barras[f]["mola"] == {"M3I": 2.5e9}
    definir_rotulas(m, f, (), ())
    assert "mola" not in m.barras[f]
