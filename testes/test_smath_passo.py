"""Passo a passo da verificação no relatório do SMath com as contas VIVAS (09/dez: "mostre o passo a passo também no
SMath. ajuste ele faça testes execute e analise").

Conferido no SMath Studio 1.5 (abrindo cada folha, deixando o SMath calcular e lendo os resultados que ele grava):
1 377 contas vivas em 16 folhas (6 normas, 2 métodos, 5 modelos) deram os mesmos valores do programa. Os testes aqui
refazem as contas da folha a partir do XML (como o SMath faz) e guardam os erros achados na execução:
- min(a, b) dá erro "#" no SMath → vira min de um vetor (mat);
- <metadata lang="por" /> vazio faz o SMath abrir a folha EM BRANCO;
- parágrafos de texto ocupam ~30 px no SMath (não 16) → linhas sobrepostas."""
import math
import xml.etree.ElementTree as ET

import pytest

from nucleo.normas import NORMAS
from nucleo.smath import Relatorio
from nucleo.smath.expressao import analisar
from testes.test_simulacoes import app, j  # noqa: F401

NS = "{http://smath.info/schemas/worksheet/1.0}"
UN = {"mm": (1e-3, (1, 0, 0)), "m": (1.0, (1, 0, 0)), "N": (1.0, (1, 1, -2)), "kN": (1e3, (1, 1, -2)),
      "MPa": (1e6, (-1, 1, -2)), "Pa": (1.0, (-1, 1, -2))}


# ---- intérprete do RPN gravado na folha (o que o SMath executa) --------------------------------------------------
class Q:
    def __init__(self, v, d=(0, 0, 0)):
        self.v, self.d = float(v), tuple(d)


def _op(a, b, op):
    if op in "+-":
        assert a.d == b.d, "soma com unidades diferentes"
        return Q(a.v + b.v if op == "+" else a.v - b.v, a.d)
    if op == "*":
        return Q(a.v * b.v, tuple(x + y for x, y in zip(a.d, b.d)))
    if op == "/":
        return Q(a.v / b.v, tuple(x - y for x, y in zip(a.d, b.d)))
    if op == "^":
        assert b.d == (0, 0, 0)
        return Q(a.v ** b.v, tuple(x * b.v for x in a.d))
    raise AssertionError(op)


def _rpn(elems, amb):
    pilha = []
    for e in elems:
        tipo, txt, args = e.get("type"), e.text, int(e.get("args") or 0)
        if tipo == "operand" and e.get("style") == "unit":
            f, d = UN[txt]
            pilha.append(Q(f, d))
        elif tipo == "operand":
            if txt == "π":
                pilha.append(Q(math.pi))
            else:
                try:
                    pilha.append(Q(float(txt)))
                except ValueError:
                    pilha.append(amb[txt])            # KeyError = nome que a folha não definiu antes
        elif tipo == "bracket":
            pass
        elif tipo == "operator" and args == 1:
            a = pilha.pop()
            pilha.append(Q(-a.v, a.d))
        elif tipo == "operator":
            b, a = pilha.pop(), pilha.pop()
            pilha.append(_op(a, b, txt))
        elif tipo == "function" and txt == "mat":
            ncol, nlin = pilha.pop().v, pilha.pop().v
            itens = [pilha.pop() for _ in range(args - 2)][::-1]
            assert len(itens) == ncol * nlin
            pilha.append(itens)
        elif tipo == "function" and txt in ("min", "max"):
            assert args == 1, "o SMath não aceita min/max com vários argumentos (erro '#')"
            itens = pilha.pop()
            assert isinstance(itens, list) and all(i.d == itens[0].d for i in itens)
            pilha.append((min if txt == "min" else max)(itens, key=lambda q: q.v))
        elif tipo == "function" and txt == "sqrt":
            a = pilha.pop()
            pilha.append(Q(math.sqrt(a.v), tuple(x / 2 for x in a.d)))
        else:
            raise AssertionError(f"elemento não previsto: {tipo} {txt}")
    assert len(pilha) == 1
    return pilha[0]


def recalcular(xml_texto: str):
    """Executa a folha de cima para baixo e devolve [(valor na unidade do contrato, casas)] de cada resultado."""
    raiz = ET.fromstring(xml_texto.encode("utf-8"))
    amb, saida = {}, []
    for m in raiz.iter(NS + "math"):
        entrada = m.find(NS + "input")
        elems = list(entrada)
        if elems[-1].get("type") == "operator" and elems[-1].text == ":":
            nome = elems[0].text                          # nome := expressão (o nome é o 1º operando)
            r = _rpn(elems[1:-1], amb)
            amb[nome] = r
        else:
            r = _rpn(elems, amb)
        if m.find(NS + "result") is not None:
            c = m.find(NS + "contract")
            f, d = (1.0, (0, 0, 0)) if c is None else (lambda q: (q.v, q.d))(_rpn(list(c), {}))
            assert all(abs(a - b) < 1e-9 for a, b in zip(r.d, d)), "unidade do resultado ≠ unidade pedida"
            saida.append((r.v / f, int(m.get("decimalPlaces", 4))))
    return saida


# ---- regressões do que a execução no SMath mostrou -----------------------------------------------------------------
def test_min_max_viram_vetor_no_smath():
    rpn = "".join(analisar("min(a, b, c)").rpn())
    assert 'args="5">mat</e>' in rpn and 'args="1">min</e>' in rpn and 'args="3">min' not in rpn
    assert 'args="1">sqrt</e>' in "".join(analisar("sqrt(a)").rpn())
    a, d = analisar("min(F.ex, F.ey, F.ez)").caixa()
    assert a + d >= 3 * 17                     # três linhas empilhadas: altura para não cobrir a região de baixo


def test_folha_sem_autor_nao_grava_metadata_vazio():
    assert "<metadata" not in Relatorio("t").xml()
    assert "<author>OpenFriM</author>" in Relatorio("t", autor="OpenFriM").xml()


def test_altura_do_texto_conta_o_espaco_entre_paragrafos():
    from nucleo.smath.relatorio import _altura_texto
    um, tres = _altura_texto("a", 750), _altura_texto("a\nb\nc", 750)
    assert tres - um >= 2 * 28                 # ~30 px por parágrafo no SMath


def test_avaliador_de_unidades():
    from nucleo.smath_passo import Grandeza, avaliar
    amb = {"E": Grandeza(200000e6, (-1, 1, -2)), "L": Grandeza(3.0, (1, 0, 0)), "r.x": Grandeza(0.05, (1, 0, 0))}
    g = avaliar(analisar("π^2*E/(L/r.x)^2"), amb)
    assert g.d == (-1, 1, -2) and g.v / 1e6 == pytest.approx(math.pi**2 * 200000 / 60**2)
    with pytest.raises(ValueError):
        avaliar(analisar("E + L"), amb)


def test_conta_que_nao_bate_fica_com_o_valor_do_programa():
    from nucleo.smath_passo import DocSmath
    r = Relatorio("t")
    d = DocSmath(r)
    d.dado("E", 200000, "MPa")
    d.dado("F.y", 250, "MPa")
    d.eq("C.c = sqrt(2*pi^2*E/F.y) = 125.7")                       # viva: bate
    d.eq("65/sqrt(F.y) = 4.1", "  (B5.1, Fy em ksi)")              # em ksi: nunca viva
    d.eq("Q = Q.s*Q.a = 0.95")                                     # símbolo que a folha não tem
    d.eq("E = 200000'MPa")                                         # dado repetido: mostra, não redefine
    assert d.vivas == 2 and d.fixas == 1 and d.nao_vivas == ["Q = Q.s*Q.a"]
    xml = r.xml()
    assert xml.count('<e type="operator" args="2">:</e>') == 4          # E, F.y, C.c, Q (E não é redefinido)
    assert [round(v, 1) for v, _ in recalcular(xml)] == [125.7, 200000.0]


@pytest.mark.parametrize("modelo", ["viga", "portico", "escada", "marinheiro", "piperack"])
def test_folha_refaz_as_contas_e_bate_com_a_verificacao(j, modelo, tmp_path):
    """Todas as normas e métodos: a folha (XML) recalculada dá os valores do passo a passo, a razão final é viva e
    a maior parte das contas é viva."""
    from nucleo import relatorio_analise as R
    from nucleo import smath_passo as SP
    j.novo(modelo)
    for n, e in NORMAS.items():
        for met in e["metodos"]:
            aisc = j.proj.verificar_aisc("1a", motor="interno", norma=n, metodo=met)
            r = Relatorio("t", autor="OpenFriM")
            docs = SP.acrescentar(r, j.proj, aisc)
            xml = r.xml()
            ET.fromstring(xml.encode("utf-8"))
            esperados = [x for d in docs for x in d.esperados]
            obtidos = recalcular(xml)
            assert len(obtidos) == len(esperados), (n, met)
            for (v, casas), (desc, ve, un, _) in zip(obtidos, esperados):
                assert v == pytest.approx(ve, rel=1e-6, abs=1e-9), (n, met, desc)
            vivas = sum(d.vivas for d in docs)
            fixas = sum(d.fixas for d in docs)
            assert vivas > fixas, (n, met, vivas, fixas)
            # a razão D/C da interação é refeita pelo SMath e bate com a da verificação
            for d in docs:
                if d.res["razao"] >= 9.99:           # ASD: fa ≥ F'e, razão convencional (texto explica)
                    continue
                assert d.esperados[-1][1] == pytest.approx(d.res["razao"], rel=2e-3, abs=6e-4), (n, met, d.barra)
    # e o relatório inteiro (cabeçalho + passo a passo) sai como arquivo válido
    sm = R.gerar_smath(j.proj, tmp_path / "r.sm", [], aisc=aisc)
    texto = sm.read_text(encoding="utf-8-sig")
    assert "passo a passo" in texto and "Dados da barra" in texto
    ET.fromstring(texto.encode("utf-8"))

