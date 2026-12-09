"""Testes unitários de leitor_s2k (texto .$2k → tabelas), saida_sap (convenção MASTAN → SAP) e memoria.br."""
import numpy as np
import pytest

from nucleo.leitor_s2k import _valor, ler_tabelas
from nucleo.saida_sap import envoltoria_barras, mastan_para_sap6


# ---------------------------------------------------------------- leitor_s2k

def test_valor_numero_virgula_texto_e_aspas():
    assert _valor("12.5") == 12.5
    assert _valor("12,5") == 12.5                 # Windows pt-BR
    assert _valor('"W 200x46,1"') == "W 200x46,1"  # entre aspas fica texto, mesmo parecendo número
    assert _valor("Yes") == "Yes"
    assert _valor("-1E-3") == -0.001


def test_ler_tabelas_continuacao_aspas_e_linhas_vazias(tmp_path):
    arq = tmp_path / "m.$2k"
    arq.write_text(
        'File x.$2k was saved on m/d/yy at h:mm:ss\n'
        '\n'
        'TABLE:  "JOINT COORDINATES"\n'
        '   Joint=1   CoordSys=GLOBAL   XorR=0   Y=0   Z=0\n'
        '   Joint=2   CoordSys=GLOBAL   XorR=1500,5 _\n'
        '        Y=0   Z=3000\n'
        '\n'
        'TABLE:  "FRAME SECTION ASSIGNMENTS"\n'
        '   Frame=1   AnalSect="W 200 x 46,1"   MatProp=Default\n'
        'TABLE:  "JOINT COORDINATES"\n'
        '   Joint=3   CoordSys=GLOBAL   XorR=0   Y=0   Z=1\n'
        'END TABLE DATA\n', encoding="utf-8")
    T = ler_tabelas(arq)
    assert [r["Joint"] for r in T["JOINT COORDINATES"]] == [1.0, 2.0, 3.0]   # tabela repetida acumula
    assert T["JOINT COORDINATES"][1]["XorR"] == 1500.5
    assert T["JOINT COORDINATES"][1]["Z"] == 3000.0                        # veio da linha de continuação
    assert T["FRAME SECTION ASSIGNMENTS"][0]["AnalSect"] == "W 200 x 46,1"


def test_ler_tabelas_ignora_texto_antes_da_primeira_tabela(tmp_path):
    arq = tmp_path / "m.$2k"
    arq.write_text('Campo=1\nTABLE:  "A"\n X=2\n', encoding="utf-8")
    assert ler_tabelas(arq) == {"A": [{"X": 2.0}]}


# ---------------------------------------------------------------- saida_sap

def test_mastan_para_sap6_troca_eixos():
    """MASTAN (X, Y, Z) = SAP (X, Z, −Y)."""
    v = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    assert mastan_para_sap6(v).tolist() == [1.0, -3.0, 2.0, 4.0, -6.0, 5.0]


def test_envoltoria_guarda_maximo_absoluto_com_sinal():
    lin = [dict(Frame=1, OutputCase="C", P=-5.0, V2=1.0, V3=0.0, T=0.0, M2=0.0, M3=2.0),
           dict(Frame=1, OutputCase="C", P=3.0, V2=-4.0, V3=0.0, T=0.0, M2=0.0, M3=-1.0),
           dict(Frame=2, OutputCase="C", P=1.0, V2=0.0, V3=0.0, T=0.0, M2=0.0, M3=0.0)]
    env = envoltoria_barras(lin)
    assert env[(1, "C")]["P"] == -5.0 and env[(1, "C")]["V2"] == -4.0 and env[(1, "C")]["M3"] == 2.0
    assert env[(2, "C")]["P"] == 1.0


# ---------------------------------------------------------------- memoria

def test_br_formato_brasileiro():
    docx = pytest.importorskip("docx")  # noqa: F841  (memoria importa python-docx)
    from nucleo.memoria import br
    assert br(1234567.891) == "1.234.567,89"
    assert br(0.5, 3) == "0,500"
    assert br(-12.0, 0) == "-12"
    assert br(None) == "–"
