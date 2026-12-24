"""Flambagem de várias combinações em série com a K livre e a LU guardadas (nucleo.flambagem_fatores, rodada 27 de
tempo): os mesmos λ e modos BIT A BIT de fatorar em cada combinação; a fatoração reaproveitada; nada guardado fora
da thread do bloco nem acima do teto; lu_simetrica com o fator pronto = a de sempre."""
import threading
from contextlib import contextmanager

import numpy as np
import pytest
from scipy.sparse import random as sprandom, identity

from nucleo import flambagem_fatores as FF
from nucleo import solver_rapido as SR
from nucleo.modelador import escrever_s2k
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _projeto(tmp_path, nome):
    d = tmp_path / nome
    d.mkdir()
    arq = escrever_s2k(galpao(3, 6, n_combos=4, n_strength=4), d / "g.$2k")
    proj = Projeto.abrir(str(arq), d / "trab")
    return proj, list(proj.sap.combos)[:4]


def _flamb(proj, combos):
    rods = proj.rodar_varias(combos, "flamb", "interno")
    assert not [r for r in rods if isinstance(r, Exception)], rods
    return rods


@pytest.fixture
def serial(monkeypatch):
    monkeypatch.setenv("OPENFRIM_FLAMB_SERIAL", "1")


def test_guardada_igual_bit_a_bit(tmp_path, monkeypatch, serial):
    usos = []
    orig = FF.guardados

    @contextmanager
    def contando(*a, **k):
        with orig(*a, **k):
            yield
            usos.append(FF.usos())
    monkeypatch.setattr(FF, "guardados", contando)
    pa, combos = _projeto(tmp_path, "a")
    ra = _flamb(pa, combos)
    assert usos and usos[0] >= len(combos) - 1              # a K livre e a LU da 1ª valeram para as outras

    monkeypatch.setattr(FF, "guardados", lambda *a, **k: orig(teto_mb=0.0))    # nada guardado: como antes
    pb, _ = _projeto(tmp_path, "b")
    rb = _flamb(pb, combos)
    assert len(ra) == len(rb) == len(combos)
    for a, b in zip(ra, rb):
        assert len(a.modos) == len(b.modos) and a.modos
        assert a.passos[-1].fator_carga == b.passos[-1].fator_carga
        for (la, da), (lb, db) in zip(a.modos, b.modos):
            assert la == lb and da.tobytes() == db.tobytes()
    assert not FF._estado                                    # solto no fim do bloco


def _matriz(n=300, seed=1):
    A = sprandom(n, n, density=0.02, random_state=seed)
    return ((A + A.T) * 0.5 + identity(n) * 10.0).tocsc()


def test_lu_simetrica_com_fator_pronto_igual():
    A = _matriz()
    b = np.linspace(-1.0, 1.0, A.shape[0])
    assert SR.lu_simetrica(A, SR.fator_simetrico(A))(b).tobytes() == SR.lu_simetrica(A)(b).tobytes()


def _livre_sim(K, idx, s):
    return K[idx][:, idx].tocsc() * s


def test_k_livre_so_na_thread_do_bloco_e_ate_o_teto():
    K = _matriz()
    livre = np.ones(K.shape[0], bool)
    livre[:5] = False
    idx = np.flatnonzero(livre)
    assert FF.k_livre(K, livre, idx, _livre_sim)[1] is None          # fora do bloco: nada
    with FF.guardados():
        m1, f1 = FF.k_livre(K, livre, idx, _livre_sim)
        m2, f2 = FF.k_livre(K, livre, idx, _livre_sim)
        assert m1 is m2 and f1 is f2 and FF.usos() == 1
        outra = {}
        t = threading.Thread(target=lambda: outra.update(r=FF.k_livre(K, livre, idx, _livre_sim)))
        t.start()
        t.join()
        assert outra["r"][0] is not m1 and outra["r"][1] is None      # outra thread: como antes
        livre2 = livre.copy()
        livre2[7] = False
        assert FF.k_livre(K, livre2, np.flatnonzero(livre2), _livre_sim)[0] is not m1   # outros livres
    with FF.guardados(teto_mb=0.0):
        FF.k_livre(K, livre, idx, _livre_sim)
        FF.k_livre(K, livre, idx, _livre_sim)
        assert FF.usos() == 0 and not FF._estado["itens"]
    assert not FF._estado
