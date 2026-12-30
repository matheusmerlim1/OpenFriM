"""Tempo r65: 2ª ordem em CASCAS sem a fatoração da 1ª ordem viva. soltar_fatoradas (solver_casca_cache) soltava só
os guardados de fatorada (_lus); a mesma LU continuava no sistema da 1ª ordem por molde (r53, sistema()) e ficava
viva durante a LU da 2ª ordem — duas reservas do SuperLU juntas (modelo de 28 barras convertido, 30 mil equações:
pico de memória reservada da 2ª ordem 2,85 → 1,80 GB). Os resultados são os mesmos, bit a bit."""
import gc
import weakref

import numpy as np

from nucleo import solver_casca_cache as SCC
from nucleo import solver_montagem as SM
from testes.test_tempo_r53_casca import _limpar, _modelo, _rodar


def test_soltar_fatoradas_solta_o_sistema_da_1a_ordem(tmp_path, monkeypatch):
    monkeypatch.setattr(SM, "GDL_ESPARSO", 60)
    pj, _ = _rodar(_modelo(), tmp_path / "a")
    assert len(SCC._sistemas) == 1
    (sis,) = SCC._sistemas.values()
    (feito,) = sis.values()
    viva = weakref.ref(feito[5])                       # a fatoração guardada no sistema (resolve)
    del sis, feito
    SCC.soltar_fatoradas()
    gc.collect()
    assert not SCC._sistemas and not SCC._lus
    assert viva() is None
    del pj
    _limpar()


def test_2a_ordem_sem_a_lu_da_1a_viva(tmp_path, monkeypatch):
    """Na LU de cada iteração da 2ª ordem não há outra fatoração guardada nem sistema da 1ª ordem."""
    monkeypatch.setattr(SM, "GDL_ESPARSO", 60)
    pj, _ = _rodar(_modelo(), tmp_path / "a")
    vistos = []
    orig = SM._resolver_livre

    def resolver(*a):
        vistos.append((len(SCC._lus), len(SCC._sistemas)))
        return orig(*a)
    monkeypatch.setattr(SM, "_resolver_livre", resolver)
    pj.rodar(pj.combos[0], "2a", "interno")
    assert vistos and all(v == (0, 0) for v in vistos)
    _limpar()


def test_resultados_iguais_bit_a_bit(tmp_path, monkeypatch):
    """1ª ordem de todas as combinações, 2ª ordem e de novo a 1ª ordem (refatorada depois da 2ª): os mesmos
    deslocamentos e reações de um projeto novo em cada análise."""
    monkeypatch.setattr(SM, "GDL_ESPARSO", 60)
    pj, um = _rodar(_modelo(), tmp_path / "a")
    c = pj.combos[0]
    r2 = pj.rodar(c, "2a", "interno").final
    pj.rodadas.clear()
    for k in pj.combos:
        r = pj.rodar(k, "1a", "interno").final
        assert np.array_equal(r.desloc, um[k][0]) and np.array_equal(r.reacoes, um[k][1])
    pn, _ = _rodar(_modelo(), tmp_path / "b")
    r2n = pn.rodar(c, "2a", "interno").final
    assert np.array_equal(r2.desloc, r2n.desloc) and np.array_equal(r2.reacoes, r2n.reacoes)
    _limpar()
