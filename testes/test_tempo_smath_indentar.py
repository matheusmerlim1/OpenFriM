"""Rodada 38 de tempo: indentação do XML do SMath pela árvore leve do expat (nucleo/smath/indentar) em vez do
minidom — relatório do andaime (43 MB, 800 figuras): 0,41 → 0,31 s. O texto tem de ser o MESMO da receita de antes
(minidom.parseString + toprettyxml + " />"), num SMath de verdade e em casos difíceis: entidades, aspas, ">" no
texto, conteúdo misto, xmlns depois de outro atributo, atributo com quebra de linha; comentário, CDATA e instrução de
processamento dentro do documento vão pelo minidom."""
from __future__ import annotations

import re

import pytest

from nucleo.smath import indentar as IN
from nucleo.smath.relatorio import _indentar


def _antiga(xml: str) -> str:
    from xml.dom import minidom
    cabecalho = xml.split("<worksheet", 1)[0].strip()
    xml = re.sub(r">\s+<", "><", xml)
    corpo = minidom.parseString(xml.encode("utf-8")).documentElement.toprettyxml(indent="  ")
    return cabecalho + "\n" + corpo.replace("/>", " />").replace("  />", " />")


CAB = '<?xml version="1.0" encoding="utf-8"?>\n<?application progid="SMath Studio Desktop" version="1.0"?>\n'
CASOS = [
    '<worksheet xmlns="http://smath.info/schemas/worksheet/1.0"><a x="1" y="2"/><b>texto</b></worksheet>',
    '<worksheet a="1" xmlns="urn:x" xmlns:q="urn:q"><q:e q:z="3" k="&quot;&amp;&lt;&gt;&apos;"/></worksheet>',
    '<worksheet><p>a &amp; b &lt; c &gt; d "e" &apos;f&apos; &#233;&#x4e2d;</p><p>x > y</p></worksheet>',
    '<worksheet><m>antes<i>meio</i>depois<j/>  fim  </m><v>   </v><w>\n  <z/>\n</w></worksheet>',
    '<worksheet><r t="linha\nquebrada\tcom tab"><s>1</s><s>2</s></r><e></e></worksheet>',
    '<worksheet>\n  <regions>\n    <region id="0"><math><e type="operand">x</e></math></region>\n  </regions>\n'
    '</worksheet>',
    '<worksheet><raw>AAAA/BBBB+CCCC==</raw><t>a/>b</t></worksheet>',
]
MINIDOM = ['<worksheet><!-- c --><a/></worksheet>', '<worksheet><a><![CDATA[<x>]]></a></worksheet>',
           '<worksheet><?pi dado?><a/></worksheet>']


@pytest.mark.parametrize("xml", CASOS + MINIDOM)
def test_mesmo_texto_que_o_minidom(xml):
    assert _indentar(CAB + xml) == _antiga(CAB + xml)


@pytest.mark.parametrize("xml", MINIDOM)
def test_construcoes_raras_vao_pelo_minidom(xml):
    with pytest.raises(IN._Outro):
        IN._arvore(xml.encode("utf-8"))


def test_smath_de_verdade(tmp_path):
    from nucleo import relatorio_analise as R
    from testes.test_relatorio_analise import _balanco
    pj, _ = _balanco(tmp_path)
    sm = R.gerar_smath(pj, tmp_path / "r.sm", R.resumos(pj))
    texto = sm.read_text(encoding="utf-8-sig")
    assert texto == _antiga(texto) and _indentar(texto) == texto
    assert texto.count("\n") > 100
