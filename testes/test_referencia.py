"""Aba 8 Referência (09/dez): cada norma com a matemática, os fatores de carga e o passo a passo das contas da barra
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
    assert eq_html("beta.1 = 0.003") == "β<sub>1</sub> = 0,003"                 # NBR 8800 FLT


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
    # outra norma, não verificada: só o exemplo das resistências (sem interação) e o pedido do F6
    outra = next(n for n in NORMAS if n != norma)
    h2 = html_topico(outra, j.proj, j.aisc)
    assert "exemplo com a barra" in h2 and "Verifique (F6)" in h2 and "ATENDE" not in h2


def test_aba_6_abre_a_janela_no_topico(j, tmp_path):
    bots = j.cm.paginas["8 Referência"].botoes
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


@pytest.mark.parametrize("modelo", ["viga", "portico", "escada", "marinheiro", "piperack"])
def test_passo_a_passo_da_flambagem_bate_com_a_verificacao(j, modelo):
    """Pedido (09/dez): flambagem passo a passo. As contas escritas têm de dar os MESMOS valores que a verificação
    usou (Pc, Mcx, Mcy; Fa, Fbx nas tensões admissíveis), em todas as normas."""
    from nucleo import passo_a_passo as PP
    from nucleo.referencia import DocHtml
    j.novo(modelo)
    for n, e in NORMAS.items():
        r = j.proj.verificar_aisc("1a", motor="interno", norma=n, metodo=e["metodos"][0])
        assert r
        for f, rr in r.items():
            doc = DocHtml()
            out = PP.flambagem(doc, j.proj, f, rr)
            d = rr["detalhes"]
            if "fa" in d:
                assert out["Fa"] == pytest.approx(d["Fa"]) and out["Fbx"] == pytest.approx(d["Fbx"])
                assert out["Fby"] == pytest.approx(d["Fby"])
            else:
                Pc = out["Pc_c"] if d["Pr"] < 0 else out["Pc_t"]
                assert Pc == pytest.approx(abs(d["Pc"])), (n, f)
                assert out["Mcx"] == pytest.approx(d["Mcx"]) and out["Mcy"] == pytest.approx(d["Mcy"]), (n, f)
            assert "<p class=\"eq\">" in doc.html("x")


def test_referencia_com_aplicacao_formulas_de_flambagem_e_exemplo(j):
    from nucleo.referencia import APLICACAO
    assert set(APLICACAO) == set(NORMAS)
    h = html_topico("NBR 8800:2008")
    assert "Quando se aplica" in h and "EDIFÍCIOS" in h and "Flambagem — as fórmulas" in h and "χ" in h
    assert "plataformas" in html_topico("API RP 2A-WSD").lower()
    j.novo("portico")                                   # sem verificar: exemplo numérico com a barra mais longa
    h = html_topico("AISC 360-16", j.proj, {})
    assert "exemplo com a barra" in h and "F<sub>cr</sub> = 0,658" in h and "L<sub>p</sub> = 1,76" in h


def test_passo_a_passo_da_barra_na_analise(j, tmp_path, monkeypatch):
    """O passo a passo também na análise: botão na Barra selecionada e duplo clique na aba Resultados."""
    monkeypatch.setattr("interface.app.QMessageBox.information", lambda *a, **k: None)
    j.novo("viga")
    assert j.passo_a_passo(1) is None                   # sem verificação: avisa
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    f = max(j.aisc, key=lambda k: j.aisc[k]["razao"])
    j.selecionar(f)
    assert j.bt_passo.isEnabled()
    j.bt_passo.click()
    w = j.janela_barra
    txt = w.texto.toPlainText()
    assert f"Barra {f}" in txt and "Propriedades da seção" in txt and "Flambagem e resistências" in txt
    assert "Razão D/C" in txt and "Comprimentos e fatores" in txt
    j.res_painel.barra_detalhe.emit(f)                  # duplo clique na tabela de barras
    assert j.janela_barra is w and w.barra == f
    assert "Razão D/C" in open(w.salvar(str(tmp_path / "b.html")), encoding="utf-8").read()
    w.close()


def test_en12811_na_referencia(j):
    """Pedido (16/dez): EN 12811-1 nas normas de avaliação — tópico próprio e botão na aba 8, com os números usados
    (γF, γM, Tabela C.1 e expressão (10) com a errata do CEN, equação (9), flechas de 6.3)."""
    from nucleo.normas import en12811 as EN
    assert EN.NOME in topicos() and EN.NOME not in NORMAS                 # não é norma de barras (aba Norma)
    h = html_topico(EN.NOME)
    for s in ("UNE-EN 12811-1:2005", "1,5", "1,1", "errata", "M<sub>B</sub>/(2·M<sub>Bd</sub>)", "cos(π/2",
              "Vpl,d", "35 mm", "vão/100", "AISC 360 E3", "48,3", "1,40", "0,80"):
        assert s in h, s
    assert "2,4·M" not in h.replace("trazia 2,4", "")
    assert "Ø 48,3 × 3,2 (exemplo" in h                                   # sem modelo: tubo de exemplo
    bots = j.cm.paginas["3 Treliça e pau de carga"].botoes     # norma de andaime: aba 3 (23/dez)
    assert EN.NOME in bots and EN.NOME not in j.cm.paginas["8 Referência"].botoes
    w = j.abrir_referencia(EN.NOME)
    assert w.lista.currentItem().text() == EN.NOME and "equação (9)" in w.texto.toPlainText()
    w.close()
