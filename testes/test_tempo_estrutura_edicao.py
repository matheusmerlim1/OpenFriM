"""Rodada 28 de tempo — editar o modelo não joga fora a rigidez montada e fatorada (nucleo/solver_lote.aparar).

Projeto.atualizar (depois de qualquer edição) limpava o guardado de estruturas do solver interno, que é por CONTEÚDO
(nós, apoios, barras, seções, materiais, rótulas, vínculos, molas). Mudar só uma carga refazia a montagem e a
fatoração da mesma K (andaime de 9 084 barras, 10 combinações: alterar carga + analisar 2,67 → 1,10 s). Agora fica a
estrutura usada por último: a mesma K volta pronta, e os resultados são bit a bit os de uma análise do zero."""
import numpy as np

from nucleo import solver_casca_cache as SC
from nucleo import solver_lote as SL
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _rodar(p):
    return {c: p.rodar(c, "1a", "interno").final for c in p.combos}


def _iguais(a, b):
    for c in a:
        for x, y in ((a[c].desloc, b[c].desloc), (a[c].reacoes, b[c].reacoes), (a[c].esforcos, b[c].esforcos)):
            assert np.array_equal(x, y), c


def _mais_carga(p):
    no = next(iter(p.sap.juntas))
    p.sap.padroes["LIVE"].nos.append((no, np.array([500.0, 0.0, -2000.0, 0, 0, 0])))
    p.atualizar()


def test_mudar_carga_reaproveita_a_estrutura_e_da_o_mesmo(tmp_path):
    SL.limpar()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", MG.andaime_grande(3, 1, 3, n_combos=3))
    _rodar(p)
    est = next(reversed(SL._cache.values()))
    assert est.lu                                                  # fatorada na 1ª análise
    _mais_carga(p)
    assert list(SL._cache.values()) == [est]                       # ficou (antes: limpo)
    depois = _rodar(p)
    assert list(SL._cache.values()) == [est]                       # a mesma K: nada montado de novo
    SL.limpar()                                                    # do zero: o mesmo, bit a bit
    p.atualizar()
    _iguais(depois, _rodar(p))
    assert next(iter(SL._cache.values())) is not est


def test_mudar_a_estrutura_monta_outra_e_guarda_no_maximo_uma_velha(tmp_path):
    SL.limpar()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", MG.andaime_grande(3, 1, 2, n_combos=2))
    _rodar(p)
    velha = next(iter(SL._cache.values()))
    n = next(iter(p.sap.juntas))
    p.sap.juntas[n] = p.sap.juntas[n] + np.array([0.0, 0.0, 10.0])  # nó movido: outra K
    p.atualizar()
    novo = _rodar(p)
    assert len(SL._cache) == 2 and next(iter(SL._cache.values())) is velha
    p.atualizar()                                                  # outra edição: a velha sai
    assert len(SL._cache) == 1 and velha not in SL._cache.values()
    SL.limpar()
    p.atualizar()
    _iguais(novo, _rodar(p))


def test_aparar_cascas():
    SL.limpar()
    for k in range(3):
        SC._guardar(SC._lus, f"k{k}", k)
        SC._guardar(SC._cascas, f"c{k}", k)
    SL.aparar()
    assert list(SC._lus) == ["k2"] and list(SC._cascas) == ["c2"]
    SL.limpar()
