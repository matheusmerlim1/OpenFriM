"""Erros r50 (9): relatório em inglês/espanhol com trechos em português —
- "A estrutura ATENDE: nenhuma barra, flecha ou ligação passa de 1,0.{extra}": sem barra no limite (extra vazio) o
  modelo não casava e saía "The structure PASSES: nenhuma barra, flecha ou ligação passa de 1.0." (PowerPoint, SMath);
  agora o campo no fim do modelo pode vir vazio;
- comentário das equações do passo a passo ("(mesa compacta)", "(resistência à tração)", "(E4-2, torção)"…) no
  PowerPoint e no SMath: era traduzido junto da fórmula e não casava; agora sozinho;
- linha "Barra = 2   Seção = …   Método = ASD" do SMath: cada cabeçalho traduzido."""
import pytest

from nucleo import idioma as I
from nucleo.smath import Relatorio


@pytest.fixture(params=["en", "es"])
def lingua(request):
    I.definir(request.param)
    yield request.param
    I.definir("pt")


PT = ("nenhuma", "ligação", "mesa compacta", "resistência", "torção", "Seção")


def test_veredito_sem_extra(lingua):
    r = I.t("A estrutura ATENDE: nenhuma barra, flecha ou ligação passa de 1,0.")
    assert not any(p in r for p in PT), r
    assert I.t("Barra 3") != "Barra 3" or lingua == "es"
    assert I.t("Razão AISC") != "Razão AISC"


def test_comentario_das_equacoes_no_pptx_e_no_smath(lingua):
    from nucleo.pptx_passo import DocPptx
    from nucleo.smath_passo import DocSmath
    d = DocPptx()
    d.eq("M.n = M.p = 27.3'kN*'m", "  (mesa compacta)")
    assert not any(p in d.blocos[-1][2] for p in PT) and d.blocos[-1][2], d.blocos[-1]
    r = Relatorio("t")
    s = DocSmath(r)
    s.dado("F.y", 250, "MPa")
    s.eq("P.ct = P.n/1.67 = 100'kN", "  (resistência à tração)")
    s.tabela("", ["Barra", "Seção", "Método"], [["2", "W150X29.8", "ASD"]])
    xml = r.xml()
    assert not any(p in xml for p in PT), [p for p in PT if p in xml]
