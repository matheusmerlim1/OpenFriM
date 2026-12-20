"""Memória de cálculo: propriedades geométricas desenvolvidas de cada seção (desenho cotado + contas com a
referência de cada fórmula) e critérios de projeto (norma, fatores com o item, materiais) — 19/dez."""
import math

import pytest

from nucleo.memoria_calculo import criterios as CR
from nucleo.memoria_calculo import secao_memoria as SM
from nucleo.memoria_calculo import secao_props as SP

# valores do SAP2000 (U 3" × 1/8" de chapa, cantos vivos) — as contas têm de bater
U3 = {"SectionName": "U 3 x 1/8", "Material": "A36", "Shape": "Channel", "t3": 76.2, "t2": 38.1, "tf": 3.175,
      "tw": 3.175, "t2b": 38.1, "tfb": 3.175, "Area": 463.70875, "I33": 412911.8716, "I22": 64736.45784,
      "TorsConst": 1494.138036, "S33Top": 10837.58193, "S33Bot": 10837.58193, "Z33": 12706.3758, "Z22": 4255.462339,
      "Cw": 60095005.3, "S22Left": 6051.058043, "S22Right": 2362.503903}


def test_u_bate_com_o_sap2000():
    dv = SP.desenvolver(U3)
    mo = SP.valores_modelo(U3)
    for k in ("Area", "I33", "I22", "S33", "S22", "Z33", "Z22", "TorsConst", "Cw", "r33", "r22"):
        assert dv.valores[k] == pytest.approx(mo[k], rel=1e-4), k


def test_tubo_formulas_fechadas():
    D, t = 101.6, 2.0
    dv = SP.desenvolver({"Shape": "Pipe", "t3": D, "tw": t})
    di = D - 2 * t
    assert dv.valores["Area"] == pytest.approx(math.pi / 4 * (D**2 - di**2))
    assert dv.valores["I33"] == pytest.approx(math.pi / 64 * (D**4 - di**4))
    assert dv.valores["Z33"] == pytest.approx((D**3 - di**3) / 6)
    assert dv.valores["TorsConst"] == pytest.approx(2 * dv.valores["I33"])


def test_perfil_i_simetrico():
    d, b, tf, tw = 250.0, 150.0, 10.0, 6.1
    dv = SP.desenvolver({"Shape": "I/Wide Flange", "t3": d, "t2": b, "tf": tf, "tw": tw})
    h = d - 2 * tf
    I33 = b * d**3 / 12 - (b - tw) * h**3 / 12
    I22 = 2 * tf * b**3 / 12 + h * tw**3 / 12
    assert dv.valores["I33"] == pytest.approx(I33)
    assert dv.valores["I22"] == pytest.approx(I22)
    assert dv.valores["Z33"] == pytest.approx(b * tf * (d - tf) + tw * h**2 / 4)
    assert dv.valores["Cw"] == pytest.approx(I22 * (d - tf) ** 2 / 4)


def test_caixao_tem_miolo_negativo_e_bredt():
    dv = SP.desenvolver({"Shape": "Box/Tube", "t3": 100.0, "t2": 60.0, "tf": 4.0, "tw": 4.0})
    assert dv.valores["Area"] == pytest.approx(100 * 60 - 92 * 52)
    assert dv.valores["I33"] == pytest.approx((60 * 100**3 - 52 * 92**3) / 12)
    assert dv.valores["TorsConst"] == pytest.approx(2 * 4 * 4 * 56**2 * 96**2 / (56 * 4 + 96 * 4))


def test_cantoneira_eixos_principais():
    dv = SP.desenvolver({"Shape": "Angle", "t3": 38.1, "t2": 38.1, "tf": 3.175, "tw": 3.175})
    v = dv.valores
    assert v["I33"] == pytest.approx(v["I22"])                     # abas iguais
    assert v["Iw"] + v["Iz"] == pytest.approx(v["I33"] + v["I22"])
    assert v["Iz"] < v["I33"] < v["Iw"]
    assert v["Cw"] == 0.0


def test_forma_sem_desenvolvimento():
    assert SP.desenvolver({"Shape": "General"}) is None


def test_cada_passo_de_texto_tem_referencia():
    """Toda explicação de fórmula cita a origem entre colchetes (pedido do usuário: 'mostrar as normas de onde vem')."""
    for s in (U3, {"Shape": "Pipe", "t3": 50.0, "tw": 3.0}, {"Shape": "Angle", "t3": 50.0, "t2": 50.0, "tf": 5, "tw": 5},
              {"Shape": "I/Wide Flange", "t3": 200.0, "t2": 100.0, "tf": 8.0, "tw": 5.0},
              {"Shape": "Box/Tube", "t3": 100.0, "t2": 60.0, "tf": 4.0, "tw": 4.0}):
        textos = [t for k, t in SP.desenvolver(s).passos if k == "txt" and not t.startswith(("(", "Eixo", "Diâmetro"))]
        assert textos and all("[" in t for t in textos), [t for t in textos if "[" not in t]


def test_equacoes_viram_omml():
    from nucleo.equacao_word import omml
    for k, t in SP.desenvolver(U3).passos:
        if k == "eq":
            assert "<m:" in omml(t)


def test_figura_png(tmp_path):
    for nm, s in (("U 3", U3), ("2LU", U3), ("Tubo", {"Shape": "Pipe", "t3": 101.6, "tw": 2.0}),
                  ("L", {"Shape": "Angle", "t3": 38.1, "t2": 38.1, "tf": 3.175, "tw": 3.175})):
        arq = SM.figura(nm, s, SP.desenvolver(s), tmp_path / f"{nm}.png")
        assert arq.stat().st_size > 5000


class _M:
    secoes = {"U 3 x 1/8": U3, "X": {"Shape": "General", "Area": 1.0}}
    materiais = {"A36": {"E": 200000.0, "nu": 0.3, "Fy": 250.0, "Fu": 400.0}}


def test_escrever_no_word(tmp_path):
    from nucleo.memoria_calculo.documento import _Doc, _Numero
    doc, num = _Doc("t", "MC-1"), _Numero()
    num.sec("SEÇÕES")
    SM.escrever(doc, num, _M, ["U 3 x 1/8", "X"])
    CR.escrever(doc, num, _M, "AISC 360-16", "ASD", {"criterios": "Coeficiente dinâmico ψ = 1,15"}, ["1ª ordem"], ["A36"])
    arq = tmp_path / "m.docx"
    doc.d.save(arq)
    import zipfile
    xml = zipfile.ZipFile(arq).read("word/document.xml").decode("utf-8")
    assert "Steiner" not in xml and "Design Guide 9" not in xml     # 20/dez: sem explicação nem [ref] nas seções
    for txt in ("Propriedades geométricas desenvolvidas", "calculado × modelo",
                "Ωc = 1,67", "B3.2", "ASCE/SEI 7-16", "ψ = 1,15", "Capítulo C"):
        assert txt in xml, txt
    assert xml.count("<m:oMath") > 15
    assert "word/media/" in str(zipfile.ZipFile(arq).namelist())


def test_referencias_incluem_bibliografia_das_secoes():
    refs = CR.referencias("NBR 8800:2008", {"NBR 8800:2008": {"titulo": "ABNT NBR 8800:2008"}},
                          {"normas_extra": "ABNT NBR 8400 – Cálculo de equipamento para levantamento"})
    assert refs[0] == "ABNT NBR 8800:2008" and CR.NBR8681 in refs
    assert any("NBR 8400" in r for r in refs)
    assert all(r in refs for r in SP.REFERENCIAS)


def test_memoria_secao_sem_texto_explicativo():
    """20/dez: na memória a seção mostra só nome da grandeza, fórmula, conta e resultado — sem explicação nem [ref]."""
    class Doc:
        def __init__(self):
            self.pars = []

        def titulo(self, *a, **k):
            pass

        def figura(self, *a, **k):
            pass

        def tabela(self, *a, **k):
            pass

        def eq(self, *a, **k):
            pass

        def par(self, t, **k):
            self.pars.append(t)

    class Num:
        def sub(self, t):
            return t

    m = type("M", (), {"secoes": {"U 3 x 1/8": U3}})()
    doc = Doc()
    SM.escrever(doc, Num(), m, ["U 3 x 1/8"])
    assert doc.pars and all("[" not in p and len(p) < 60 for p in doc.pars), doc.pars
    assert SM.rotulo("Raios de giração, r = √(I/A) [AISC 360-16, E3]:") == "Raios de giração"
    assert SM.rotulo("(e₀ medido a partir da linha média da alma, para fora da U.)") == ""


def test_criterios_em_tabela_com_fatores_da_14762(tmp_path):
    """20/dez: critérios só em tabelas; com NBR 8800 + NBR 14762 entram os γ das duas."""
    from nucleo.memoria_calculo.documento import _Doc, _Numero
    doc, num = _Doc("t", "MC-1"), _Numero()
    num.sec("METODOLOGIA")
    n0 = len(doc.d.paragraphs)
    CR.escrever(doc, num, _M, "NBR 8800 + NBR 14762", "", {"criterios": "ψ = 1,15"}, ["1ª ordem"], ["A36"])
    arq = tmp_path / "c.docx"
    doc.d.save(arq)
    import zipfile
    xml = zipfile.ZipFile(arq).read("word/document.xml").decode("utf-8")
    for txt in ("γa1 = 1,10", "NBR 14762 — Compressão", "γ = 1,20", "ψ = 1,15", "NBR 8681"):
        assert txt in xml, txt
    corpo = [p.text for p in doc.d.paragraphs[n0:] if len(p.text) > 80]
    assert not corpo, corpo                                         # nada de parágrafo longo fora das tabelas
