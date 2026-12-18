"""Seção DIAGNÓSTICO também no SMath (.sm — relatório da análise e memória do andaime) e no PowerPoint (pedido de
18/dez), com o mesmo conteúdo da seção do Word (nucleo.diagnostico_texto.secoes), e as sugestões de abraçadeira
quando as abraçadeiras já foram analisadas (dados["abrac_res"])."""
import xml.etree.ElementTree as ET
import zipfile

from nucleo import abracadeiras as AB
from nucleo import diagnostico as D
from nucleo import diagnostico_texto as T
from nucleo import relatorio_analise as R
from testes.test_diagnostico import _balanco, _verificar
from testes.test_diagnostico_andaime import _andaime
from testes.test_simulacoes import app, j  # noqa: F401


def _textos_pptx(arq) -> str:
    from pptx import Presentation
    return "\n".join(sh.text_frame.text for s in Presentation(str(arq)).slides for sh in s.shapes if sh.has_text_frame)


def test_smath_do_relatorio_com_diagnostico(tmp_path):
    p = _balanco(tmp_path)
    a = _verificar(p)
    res = R.resumos(p, ["C1"], "1a")
    arq = R.gerar_smath(p, tmp_path / "r.sm", res, aisc=a, dados={"conteudo": ["verificacao", "diagnostico"]})
    txt = arq.read_text(encoding="utf-8")
    ET.fromstring(txt)
    for s in ("Diagnóstico", "NÃO ATENDE", "Onde a estrutura falha e o que fazer", "→ trocar S por W"):
        assert s in txt, s
    sem = R.gerar_smath(p, tmp_path / "r2.sm", res, aisc=a, dados={"conteudo": ["verificacao"]})
    assert "Onde a estrutura falha" not in sem.read_text(encoding="utf-8")


def test_pptx_com_diagnostico(tmp_path):
    p = _balanco(tmp_path)
    a = _verificar(p)
    res = R.resumos(p, ["C1"], "1a")
    arq = R.gerar_pptx(p, tmp_path / "r.pptx", res, [], aisc=a, dados={"conteudo": ["verificacao", "diagnostico"]})
    txt = _textos_pptx(arq)
    d = D.diagnosticar(p, a)
    for tit, pars in T.secoes(d):                                      # o mesmo conteúdo do Word
        assert tit in txt, tit
    assert "Diagnóstico" in txt and "trocar S por W" in txt and "NÃO ATENDE" in txt
    arq2 = R.gerar_pptx(p, tmp_path / "r2.pptx", res, [], aisc=a, dados={"conteudo": ["verificacao"]})
    assert "Onde a estrutura falha" not in _textos_pptx(arq2)


def test_memoria_do_andaime_smath_com_diagnostico(tmp_path):
    from nucleo import memoria_andaime as MA
    from nucleo import memoria_andaime_sm as MS
    p, _, _, _ = _andaime(tmp_path)
    a = p.verificar_aisc("1a", True, "interno")
    ab = AB.verificar(p, ["D+L"])
    arq = MS.gerar(p, tmp_path / "m.sm", MA.dados(p, a, ab), a)
    txt = arq.read_text(encoding="utf-8")
    ET.fromstring(txt)
    for s in ("9. Conclusão", "9.1 Diagnóstico", "acrescentar tubo no feixe", "abraçadeira de segurança",
              "10. Análises do programa"):
        assert s in txt, s
    assert txt.index("9.1 Diagnóstico") < txt.index("10. Análises do programa")


def test_word_e_pptx_com_sugestoes_de_abracadeira(tmp_path):
    from nucleo import memoria_mc
    p, _, _, _ = _andaime(tmp_path)
    a = p.verificar_aisc("1a", True, "interno")
    ab = AB.verificar(p, ["D+L"])
    res = R.resumos(p, ["D+L"], "1a")
    dados = {"conteudo": ["verificacao", "diagnostico"], "abrac_res": ab}
    arq = memoria_mc.gerar(p, tmp_path / "mc.docx", res, {}, a, dados, "1a")
    with zipfile.ZipFile(arq) as z:
        x = z.read("word/document.xml").decode("utf-8")
    assert "DIAGNÓSTICO" in x and "abraçadeira de segurança" in x and "acrescentar tubo no feixe" in x
    pp = R.gerar_pptx(p, tmp_path / "a.pptx", res, [], aisc=a, dados=dados)
    assert "abraçadeira de segurança" in _textos_pptx(pp)


def test_botao_relatorio_leva_as_abracadeiras_analisadas(j, tmp_path):  # noqa: F811 — fixture da janela
    """Relatório › PowerPoint pela janela: as abraçadeiras já analisadas (j.abrac_res) chegam ao diagnóstico."""
    p, _, _, _ = _andaime(tmp_path)
    j._carregar(p)
    j.aisc = p.verificar_aisc("1a", True, "interno")
    j.abrac_res = AB.verificar(p, ["D+L"])
    feitos = j.gerar_relatorio({"pptx": tmp_path / "r" / "r.pptx"}, ["D+L"], [],
                               {"conteudo": ["verificacao", "diagnostico"]})
    assert "abraçadeira de segurança" in _textos_pptx(feitos["pptx"])
