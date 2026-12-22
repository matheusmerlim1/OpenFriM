"""Regressões de QA da tradução (22/dez): textos das ferramentas novas (sapata, cargas pré-estabelecidas, lajes,
análise otimizada) que apareciam em português com o programa em inglês/espanhol."""
import pytest

from nucleo import idioma as I

TEXTOS = ["pelo espaçamento", "Valor zero: ajuste o valor da carga.", "sapata menor que o pilar",
          "Dados da sapata inválidos: A e B da sapata têm de ser maiores que zero",
          "Barras em A — bitola", "Barras em B — espaçamento", "Obra X - análise otimizada.docx",
          "Sapata no apoio 3: Sapata 1600 × 1600 × 500 mm — razão 0,85 (solo, C1) ok",
          "Seção de concreto P30X50: aço da armadura CA-50 não definido (Material concreto, aba 8)",
          "Direção 1 — superior sem armadura e Md = 4,15 kN·m/m nessa face: ponha barras nessa camada"]


@pytest.mark.parametrize("cod", ["en", "es"])
def test_textos_novos_traduzidos(cod):
    tr = I._ler(cod)
    for s in TEXTOS:
        assert tr.t(s) != s, (cod, s)
    assert "{" not in tr.t("Planta — 1 600 × 1 600 mm")


@pytest.mark.parametrize("cod", ["en", "es"])
def test_painel_de_avisos_do_concreto_traduz_o_texto_montado(cod, monkeypatch):
    """Bug: '✔ Detalhamento atende às regras da norma.' (prefixo + texto num rótulo só) ficava em português."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.concreto_avisos import PainelAvisos
    tr = I._ler(cod)
    monkeypatch.setattr(I, "t", tr.t)
    p = PainelAvisos()
    p.definir([])
    assert "Detalhamento" not in p.rotulos[0].text() and p.rotulos[0].text().startswith("✔ ")
