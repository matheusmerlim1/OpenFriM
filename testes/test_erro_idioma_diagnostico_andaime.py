"""Diagnóstico de ANDAIME em en/es (25/dez): nucleo.diagnostico_andaime montava o papel do tubo concatenando artigo
+ papel em português ("d" + "a" + " longarina") e as frases saíam "add a tube to bundle da longarina", "click nesta
diagonal", "brace o montante", "a diagonal becomes presa"; nomes internos crus ("do transv_inf") e "desto montante" no
português. Agora cada (papel, forma) é uma frase inteira com tradução (nucleo.diagnostico_papeis; EN 12811 em inglês,
UNE-EN em espanhol) e os modelos são traduzidos com marcas no lugar dos campos (nucleo.idioma.formatar: o "Onde"
com "'Distância máx. entre…'" deslocava os campos do modelo e ficava em português)."""
import re

import pytest

from testes.test_diagnostico_andaime import _andaime

PT_COMUM = r"[ãõçêô]|\b(não|razão|nó|neste|nesta|deste|desta|desto|presa|longarina|travessa|clique|aba|nível|ou|passa|" \
           r"feixe|abraçadeira|Contraventamento|tubos iguais)\b"
PT = {"en": re.compile(PT_COMUM + r"|\b(da|do|dos|das|ao|preso|juntos|montantes?)\b", re.I),
      "es": re.compile(PT_COMUM, re.I)}


@pytest.fixture
def idioma():
    from nucleo import idioma as I
    yield I.definir
    I.definir("pt")


def _textos(tmp_path):
    from nucleo import abracadeiras as AB
    from nucleo import diagnostico as D
    from nucleo.idioma import t
    p, _, _, _ = _andaime(tmp_path)
    d = D.diagnosticar(p, p.verificar_aisc("1a", True, "interno"), AB.verificar(p, ["D+L"]))
    sug = [s["texto"] for x in d["falhas"] for s in x.get("sugestoes", [])]
    sug += [s["texto"] for k in ("maiores", "arrancamento") for r in d["reacoes"][k] for s in r.get("sugestoes", [])]
    return d, [t(s) for s in sug]                       # como são exibidas (diagnostico_texto / Word)


@pytest.mark.parametrize("cod, feixe", [("en", "add a tube to the bundle of the ledger"),
                                        ("es", "agregar un tubo al haz del larguero")])
def test_andaime_reprovado_sem_portugues(tmp_path, idioma, cod, feixe):
    idioma(cod)
    _, sug = _textos(tmp_path)
    acoes = " ".join(sug)
    assert feixe in acoes
    for s in sug:
        assert not PT[cod].search(s), (PT[cod].search(s).group(0), s)


def test_portugues_como_antes(tmp_path, idioma):
    idioma("pt")
    _, sug = _textos(tmp_path)
    txt = "\n".join(sug)
    assert "acrescentar tubo no feixe da longarina" in txt and "clique nesta longarina" in txt
    assert "travar o montante no meio" in txt and "'Distância máx. entre horizontais' ≤ 1000 mm" in txt


def test_frases_dos_papeis():
    from nucleo import diagnostico_papeis as PP
    from nucleo import idioma as I
    assert PP.frase_pt("montante", "dest") == "deste montante"           # era "desto montante"
    assert PP.frase_pt("transv_inf", "d") == "da transversal inferior"     # era "da transv_inf"
    assert PP.frase_pt("rodape", "nest") == "neste rodapé"
    assert PP.frase_pt("xyz_abc", "o") == "o xyz abc"
    try:
        for cod, esperado in (("en", "on this toe board"), ("es", "en este rodapié")):
            I.definir(cod)
            assert PP.frase("rodape", "nest") == esperado
            for p in PP.NOMES:                                             # toda frase tem tradução inteira
                for f in PP.FORMAS:
                    assert PP.frase(p, f) != PP.frase_pt(p, f), (cod, p, f)
    finally:
        I.definir("pt")


def test_formatar_campos_com_ponto(idioma):
    from nucleo import idioma as I
    idioma("en")
    s = I.formatar("travar {} no meio com transversal/diagonal (comprimento de flambagem {} → {} mm): razão {} → {} "
                   "({}). Onde: {}. {}.", "the standard", "2000", "1000", "3,84", "0,70", "passes",
                   "x 'Max. distance' y", "Run again")
    assert s == ("brace the standard at the middle with a transverse/diagonal (buckling length 2000 → 1000 mm): "
                 "ratio 3.84 → 0.70 (passes). Where: x 'Max. distance' y. Run again.")
    idioma("pt")
    assert I.formatar("a {} b {}", "1,5", "") == "a 1,5 b "
