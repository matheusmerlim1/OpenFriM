"""Rigidez das cascas em lote (rodada 5 de tempo, 23/dez): nucleo.areas_lote faz a conta de areas._k_casca para a
pilha de elementos de uma vez (laje de 3 600 cascas: 1ª montagem ~3 s → ~0,1 s). Conferido contra o laço de um por
vez: k igual a ~1e-15; deslocamentos, reações, esforços e tensões da laje iguais a 1e-10."""
import time

import numpy as np

from nucleo import areas as AR
from nucleo import areas_lote as AL
from nucleo.projeto import Projeto
from testes.test_tempo_casca_esparsa import _laje, _rel


def _limpar():
    AR._RIGIDEZES.d.clear()
    AR._LOCAIS.d.clear()


def test_lote_igual_ao_laco_em_todos_os_tipos():
    r = np.random.default_rng(3)
    base = np.array([[0, 0, 0], [500, 10, 3], [520, 480, 0], [-5, 500, 2]], float)
    for tipo in ("casca", "membrana", "placa"):
        P = base[None] + r.normal(0, 30, (60, 4, 3))
        _limpar()
        kl = AL.k_cascas(P, 30000.0, 0.2, 120.0, tipo)
        for p, k in zip(P, kl):
            ref = AR._k_casca(p, 30000.0, 0.2, 120.0, tipo)
            assert _rel(ref, k) < 1e-13, tipo
            xy, R = AR._local(p)                                   # plano guardado pelo lote
            xy0, R0 = AR._local_calc(p)
            assert np.allclose(xy, xy0, rtol=0, atol=1e-9) and np.allclose(R, R0, rtol=0, atol=1e-14)


def test_triangulo_e_ja_guardada_vao_pela_conta_de_um_por_vez():
    _limpar()
    tri = np.array([[0, 0, 0], [400, 0, 0], [0, 300, 0], [0, 300, 0]], float)
    quad = np.array([[0, 0, 0], [400, 0, 0], [400, 300, 0], [0, 300, 0]], float)
    k0 = AR.k_casca(quad, 200000.0, 0.3, 10.0, "casca")              # já guardada: não é refeita
    ks = AL.k_cascas(np.array([tri, quad]), 200000.0, 0.3, 10.0, "casca")
    assert np.array_equal(ks[0], AR._k_casca(tri, 200000.0, 0.3, 10.0, "casca"))
    assert np.array_equal(ks[1], k0)
    ks[1][0, 0] = 1e99                                                # cópia
    assert not np.array_equal(AL.k_cascas(np.array([quad]), 200000.0, 0.3, 10.0, "casca")[0], ks[1])


def test_laje_igual_ao_laco(tmp_path, monkeypatch):
    m = _laje(3000.0, 250.0)
    _limpar()
    pn = Projeto(tmp_path / "n.$2k", tmp_path / "n", m)
    rn = pn.rodar("C1", "1a", "interno")
    _limpar()

    def laco(mod, cascas):
        return [AR._k_casca(np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in c["nos"]]),
                            c["E"], c["nu"], c["t"], c["tipo"]) for c in cascas]
    import nucleo.areas_lote
    monkeypatch.setattr(nucleo.areas_lote, "k_cascas_modelo", laco)
    pv = Projeto(tmp_path / "v.$2k", tmp_path / "v", m)
    rv = pv.rodar("C1", "1a", "interno")
    for a, b in ((rv.final.desloc, rn.final.desloc), (rv.final.reacoes, rn.final.reacoes),
                 (rv.final.esforcos, rn.final.esforcos)):
        assert _rel(a, b) < 1e-10
    cn, cv = pn.cascas("C1", rn), pv.cascas("C1", rv)
    for chave in cv:
        if isinstance(cv[chave], np.ndarray) and cv[chave].dtype.kind == "f":
            assert _rel(cv[chave], cn[chave]) < 1e-10, chave


def test_tempo_folgado():
    _limpar()
    P = np.array([[0, 0, 0], [250, 0, 0], [250, 250, 0], [0, 250, 0]], float)[None] + \
        np.random.default_rng(1).normal(0, 3, (3600, 4, 3))
    t0 = time.perf_counter()
    AL.k_cascas(P, 30000.0, 0.2, 120.0, "casca")
    assert time.perf_counter() - t0 < 5.0          # medido: ~0,1 s (laço de um por vez: ~1,1 s; no Analisar ~3 s)
    _limpar()
