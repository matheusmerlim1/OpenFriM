"""Tempo r59 (2): leitor_s2k — linhas com aspas separadas pelos 3 espaços (_campos_aspas) dão os mesmos campos, na
mesma ordem, da expressão _PAR.findall; o que não for "Nome=valor" inteiro volta para a expressão."""
from __future__ import annotations

import random

import pytest

from nucleo import leitor_s2k as L
from testes.cronometro import mais_rapida

LINHA = ('   Linha=437   Plano="Esboço 3D"   X1=20000   Y1=8400   Z1=2000   X2=20000   Y2=8400   Z2=4000   '
         'Perfil="TUBO 48.3x3.2"   Id=437   Esboco=-   Construcao=Nao   RefPerfil=-   RefLinha=-   Membro=-   Grupo=-')


def _expr(s):
    m = L._Memo()
    return {c: m[v] for c, v, _ in L._PAR.findall(s)}


def _rapido(s):
    return L._campos_aspas(s, L._Memo(), {})


def _igual(s):
    r = _rapido(s)
    if r is not None:
        ref = _expr(s)
        assert r == ref and list(r) == list(ref), (s, r, ref)
    return r is not None


def test_linha_do_projeto_salvo():
    assert _igual(LINHA)
    assert _rapido(LINHA)["Perfil"] == "TUBO 48.3x3.2" and _rapido(LINHA)["X1"] == 20000.0


@pytest.mark.parametrize("s", ['   A="a   b"', '   A= "x"', '   A="x" B=1', '   A="x   B=1', '   A=x"y"',
                               '   A=\xa0y   B="z"', '   São="a"   -B=1   C="d"', '   ="x"', '   A="x"y',
                               '   A="x"   palavra'])
def test_casos_estranhos_vao_para_a_expressao(s):
    assert _rapido(s) is None


def test_sorteio_igual_a_expressao():
    rnd = random.Random(59)
    chaves = ["A", "Bc", "São", "k_1", "a-b", "", "X"]
    vals = ["1", "2,5", "-3e4", "Yes", '"TUBO 48.3x3.2"', '""', '"a=b c"', '"x"', "N.A.", '"é ü"', 'q"r', '"a   b"',
            '"\xa0x"', "y\xa0", '"q', 'w"', '"', '"=1"', "a=b", '"x y"z']
    aceitas = 0
    for _ in range(40000):
        s = "".join(rnd.choice(["   ", "    ", "\t   ", "   \xa0", " "]) + rnd.choice(chaves) +
                    rnd.choice(["=", "=", "=", "==", ""]) + rnd.choice(vals) for _ in range(rnd.randint(1, 6)))
        if '"' in s:
            aceitas += _igual(s)
    assert aceitas > 1000


def test_arquivo_inteiro_igual(tmp_path, monkeypatch):
    from testes.modelos_grandes import andaime_grande
    from nucleo.esboco_modelo.adotar import adotar
    from nucleo.modelador import escrever_s2k
    m = andaime_grande(4, 2, 3, n_combos=3)
    adotar(m)
    arq = tmp_path / "a.$2k"
    escrever_s2k(m, arq)
    novo = L.ler_tabelas(arq)
    monkeypatch.setattr(L, "_campos_aspas", lambda s, memo, simples: None)
    velho = L.ler_tabelas(arq)
    assert list(novo) == list(velho)
    for k in novo:
        assert novo[k] == velho[k] and [list(r) for r in novo[k]] == [list(r) for r in velho[k]]


def test_mais_rapido():
    linhas = [LINHA.replace("437", str(k)) for k in range(3000)]
    memo, simples = L._Memo(), {}
    mais_rapida(lambda: [L._campos_aspas(s, memo, simples) for s in linhas],
                lambda: [{c: memo[v] for c, v, _ in L._PAR.findall(s)} for s in linhas], fator=0.95)
