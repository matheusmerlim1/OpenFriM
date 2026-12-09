"""Aba 6 Referência (09/dez): cada norma com a matemática, os fatores de carga e o passo a passo das contas da barra
mais solicitada do modelo aberto."""
import pytest

from nucleo.normas import NORMAS
from nucleo.referencia import eq_html, html_topico, topicos
from testes.test_simulacoes import app, j  # noqa: F401


def test_equacao_em_html():
    assert eq_html("N.cRd = chi*Q*A.g*f.y/gamma.a1") == \
        "N<sub>cRd</sub> = χ·Q·A<sub>g</sub>·f<sub>y</sub>/γ<sub>a1</sub>"
    assert eq_html("F.cr = 0.658^(F.y/F.e)*F.y") == \
        "F<sub>cr</sub> = 0,658<sup>(F<sub>y</sub>/F<sub>e</sub>)</sup>·F<sub>y</sub>"
    assert eq_html("M.p = 2.5'kN*'m") == "M<sub>p</sub> = 2,5 kN·m"


def test_todos_os_topicos_sem_modelo():
    assert topicos()[:2] == ["Como o programa calcula", "Combinações e fatores de carga"]
    assert set(NORMAS) <= set(topicos())
    for t in topicos():
        h = html_topico(t)
        assert "<h1>" in h and "Traceback" not in h
    nbr = html_topico("NBR 8800:2008")
    assert "0.84" in nbr.replace(",", ".") or "0,84" in nbr                       # γq·ψ0 do vento = 1,4 × 0,6
    assert "1,25·PP" in nbr                                                      # exemplo de combinação gerada
    assert "1,67" in html_topico("AISC 360-16") and "0,90" in html_topico("AISC 360-16")   # Ω e φ
    assert "1,15" in html_topico("DNV-OS-C101 (LRFD)")                           # γm ULS
    assert "magenta" in html_topico("Como o programa calcula")                   # fator 0 a 1 explicado


def test_passo_a_passo_da_barra_mais_solicitada(j):
    j.novo("viga")
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    norma = next(iter({r["norma"] for r in j.aisc.values()}))
    f = max(j.aisc, key=lambda k: j.aisc[k]["razao"])
    h = html_topico(norma, j.proj, j.aisc)
    assert f"Barra {f}" in h and "ATENDE" in h                                   # o detalhe da memória, em HTML
    assert "Combinações do modelo" in h
    # outra norma, não verificada: pede o F6 em vez de inventar
    outra = next(n for n in NORMAS if n != norma)
    assert "Verifique pela norma" in html_topico(outra, j.proj, j.aisc)


def test_aba_6_abre_a_janela_no_topico(j, tmp_path):
    bots = j.cm.paginas["6 Referência"].botoes
    assert {"Como o programa calcula", "Fatores de carga"} | set(NORMAS) <= set(bots)
    j.novo("viga")
    bots["NBR 8800:2008"].defaultAction().trigger() if hasattr(bots["NBR 8800:2008"], "defaultAction") else \
        j.abrir_referencia("NBR 8800:2008")
    w = j.janela_ref
    assert w.lista.currentItem().text() == "NBR 8800:2008" and "NBR 8800" in w.texto.toPlainText()
    j.abrir_referencia("Como o programa calcula")
    assert j.janela_ref is w and "Fator 0 a 1" in w.texto.toPlainText()
    arq = w.salvar(str(tmp_path / "ref.html"))
    assert "Fator 0 a 1" in open(arq, encoding="utf-8").read()
    w.close()
