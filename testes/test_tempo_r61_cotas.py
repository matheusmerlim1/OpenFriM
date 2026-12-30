"""Tempo r61 (2): regenerar as folhas do detalhamento (cada arrasto/desfazer) — classificação das barras das cotas
(vertical, horizontal e Z das pontas) 1× por barra e guardada no cache do editor (nucleo/detalhe/cotas.guardando,
trocado com folha.chave_modelo), base de cada vista 1× em ponto_vista e a direção de cada barra 1× em
lista_material.pecas. Mesmo desenho que sem nada guardado, também depois de mover um nó e de mudar os apoios."""
import numpy as np

from nucleo import lista_material as LM
from nucleo.detalhe import cotas as C, folha as FO, primitivas as PR, projecao as P
from testes.detalhe_modelos import portico
from testes.modelos_grandes import andaime_grande


def _prims(d):
    out = []
    for k in range(len(d.folhas)):
        for g in PR.grupos(d, k):
            out.append((g.camada, g.cor, [tuple(x.tolist() if isinstance(x, np.ndarray) else x for x in p)
                                          for p in g.prims]))
    return out


def _conta(monkeypatch, mod, nome):
    n = [0]
    orig = getattr(mod, nome)

    def f(*a, **k):
        n[0] += 1
        return orig(*a, **k)
    monkeypatch.setattr(mod, nome, f)
    return n


def test_cotas_guardadas_por_barra_e_iguais(monkeypatch):
    m = andaime_grande(4, 2, 3)
    ref = _prims(FO.gerar(m, cache=None))
    n = _conta(monkeypatch, C, "_classe")
    c = {}
    assert _prims(FO.gerar(m, cache=c)) == ref
    assert 0 < n[0] <= len(m.barras)                     # 1× por barra (eram ~10 passadas por regeneração)
    n[0] = 0
    assert _prims(FO.gerar(m, cache=c)) == ref and n[0] == 0
    assert C._MEMO.get() is None                          # fora do gerar não fica nada ativo


def test_mover_no_e_mudar_apoio_refazem():
    m = portico()
    c = {}
    FO.gerar(m, cache=c)
    n = next(iter(m.juntas))
    m.juntas[n] = tuple(np.asarray(m.juntas[n], float) + (0.0, 0.0, 500.0))
    assert _prims(FO.gerar(m, cache=c)) == _prims(FO.gerar(m, cache=None))
    m.restricoes = {k: (True,) * 6 for k in list(m.juntas)[:1]}
    assert _prims(FO.gerar(m, cache=c)) == _prims(FO.gerar(m, cache=None))


def test_ponto_vista_base_fixa():
    for nome in P.NOMES:
        r, u = P.base(nome)
        p = np.array([123.4, -56.7, 890.1])
        assert P.ponto_vista(nome, p) == (float(p @ r), float(p @ u))
    r, _ = P._base_fixa("iso", P._ISO[0])            # detalhamento-6: a base iso depende da direção
    assert not r.flags.writeable


def test_pecas_direcao_uma_vez_por_barra(monkeypatch):
    m = andaime_grande(4, 2, 3)
    ref = LM.pecas(m, "continuo")
    n = _conta(monkeypatch, LM, "_direcao")
    assert LM.pecas(m, "continuo") == ref and LM.pecas(m) == LM.pecas(m, True)
    assert n[0] <= 2 * len(m.barras)
