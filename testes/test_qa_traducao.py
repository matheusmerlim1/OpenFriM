"""Regressões de QA da tradução (22/dez): textos das ferramentas novas (sapata, cargas pré-estabelecidas, lajes,
análise otimizada) que apareciam em português com o programa em inglês/espanhol."""
import pytest

from nucleo import idioma as I

TEXTOS = ["pelo espaçamento", "Valor zero: ajuste o valor da carga.", "sapata menor que o pilar",
          "Dados da sapata inválidos: A e B da sapata têm de ser maiores que zero",
          "Barras em A — bitola", "Barras em B — espaçamento", "Obra X - análise otimizada.docx",
          "Sapata no apoio 3: Sapata 1600 × 1600 × 500 mm — razão 0,85 (solo, C1) ok",
          "Seção de concreto P30X50: aço da armadura CA-50 não definido (Material concreto, aba 4)",
          "Direção 1 — superior sem armadura e Md = 4,15 kN·m/m nessa face: ponha barras nessa camada",
          "Seção de concreto", "Sapatas — 3", "sapata no nó 4",
          "Sapata do nó 4 excluída (o apoio continua; Ctrl+Z desfaz).",
          "já existe o material 'A36' (não é concreto): dê outro nome",
          "Sapata 1500 × 1500 × 500 mm (chanfrada, h0 300), molas kv — Ø10 c/15 (A) / Ø10 c/15 (B)",
          "pynite: o modelo tem sapata com molas (apoio elástico) — rodado no solver interno"]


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


@pytest.mark.parametrize("cod", ["en", "es"])
@pytest.mark.parametrize("molas", [False, True])
def test_memoria_da_sapata_sai_traduzida(cod, molas, tmp_path):
    """Bug: a memória em inglês/espanhol saía com a seção de sapatas toda em português (parágrafos, tabela
    'Sapata adotada', nota da seção) — e duas frases eram montadas por concatenação, que o tradutor não casa."""
    from pathlib import Path
    from nucleo import modelador as M
    from nucleo import sapatas as SP
    from nucleo.memoria_calculo import secao_sapata as SS
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W")
    M.definir_apoio(m, a, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    M.carga_nodal(m, "DEAD", b, (10e3, 0, -300e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    SP.definir(m, a, {"A": 1600, "B": 1600, "h": 500, "molas": molas, "kv": 30000})
    m.arquivo = str(tmp_path / "p.$2k")
    p = Projeto(Path(m.arquivo), tmp_path / "trab", m)
    rod = p.rodar("C1", "1a", "interno")

    class Doc:
        def __init__(self):
            self.txt = []

        def par(self, t="", **_):
            self.txt.append(t)

        def tabela(self, titulo, cab, lin, **_):
            self.txt += [titulo, *cab, *(c for li in lin for c in li if isinstance(c, str))]

        def __getattr__(self, nome):
            return lambda *a, **k: None
    doc = Doc()
    (_, sub, (tit, cols, _), _, nota, escrever), = SS.partes(doc, p, [rod])
    escrever()
    tr = I._ler(cod)
    textos = [t for t in [sub, nota, *cols, *doc.txt] if t and any(ch.isalpha() for ch in t)]
    import re
    pt = re.compile(r"\b(da|de|do|em|na|no|com|sem|sapata|pilar|placa|padrão|digitado|Parâmetro|aterro)\b")
    iguais = [t for t in textos if tr.t(t) == t and pt.search(t)]
    assert not iguais, iguais
