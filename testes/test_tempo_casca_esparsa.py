"""Modelos com casca (lajes, chapas) na montagem esparsa (rodada 4 de tempo do Analisar, 22/dez): antes iam sempre à
matriz CHEIA (laje de 12 m com malha de 200 mm: 22 mil GDL, 4 GB, resolução densa — rodar 15,5 → 4,4 s). As cascas
entram como blocos na mesma montagem esparsa das barras (k de areas.k_casca, a mesma) e a LU simétrica resolve.
Conferido contra a montagem cheia: deslocamentos, reações, esforços e tensões de casca iguais a ~1e-9 relativo."""
import time

import numpy as np

from nucleo import modelador as M
from nucleo import solver_montagem as SMg
from nucleo.concreto import armadura as AR
from nucleo.concreto import lajes as LJ
from nucleo.concreto import materiais as MA
from nucleo.concreto import secoes as SC
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _laje(L=4000.0, malha=250.0):
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    nos = [M.adicionar_no(m, x, y, 0) for x, y in ((0, 0), (L, 0), (L, L), (0, L))]
    SC.criar(m, "V", "Rectangular", 200, 400, mat, AR.padrao("viga"))
    fs = [M.adicionar_barra(m, nos[k], nos[(k + 1) % 4], "V") for k in range(4)]
    for n in nos[:3]:
        M.definir_apoio(m, n, M.APOIOS["Engaste"])
    M.definir_apoio(m, nos[3], M.APOIOS["Rótula (fixo)"])
    LJ.criar(m, 120, mat, barras=fs, malha=malha)
    M.definir_combinacao(m, "C1", [("DEAD", 1.4)])
    return m


def _rel(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    return float(np.abs(x - y).max() / max(np.abs(x).max(), 1e-30))


def _rodar(tmp_path, nome, m, combo):
    p = Projeto(tmp_path / f"{nome}.$2k", tmp_path / nome, m)
    r = p.rodar(combo, "1a", "interno")
    return p, r


def test_casca_esparsa_igual_a_matriz_cheia(tmp_path, monkeypatch):
    for k, m in enumerate((_laje(), MG.portico_misto(casca=True))):
        combo = Projeto(tmp_path / "x.$2k", tmp_path / "x", m).combos[0]
        usadas = []
        orig = SMg._montar_esparsa
        monkeypatch.setattr(SMg, "_montar_esparsa", lambda *a, **kw: usadas.append(1) or orig(*a, **kw))
        pn, rn = _rodar(tmp_path, f"n{k}", m, combo)
        monkeypatch.setattr(SMg, "GDL_ESPARSO", 10 ** 9)                  # o caminho de antes: matriz cheia
        pv, rv = _rodar(tmp_path, f"v{k}", m, combo)
        monkeypatch.undo()
        if k == 0:
            assert usadas                                                  # a laje foi pela montagem esparsa
        for a, b in ((rv.final.desloc, rn.final.desloc), (rv.final.reacoes, rn.final.reacoes),
                     (rv.final.esforcos, rn.final.esforcos)):
            assert _rel(a, b) < 1e-8
        cn, cv = pn.cascas(combo, rn), pv.cascas(combo, rv)
        for chave in cv:
            if isinstance(cv[chave], np.ndarray) and cv[chave].dtype.kind == "f":
                assert _rel(cv[chave], cn[chave]) < 1e-8, chave


def test_tempo_folgado(tmp_path):
    m = _laje(8000.0, 200.0)
    t0 = time.perf_counter()
    _rodar(tmp_path, "t", m, "C1")
    assert time.perf_counter() - t0 < 60.0          # medido: ~1 s (antes: matriz cheia de 1,5 GB, ~5 s)


def test_rigidez_e_plano_guardados_iguais_a_conta():
    from nucleo import areas as AR
    r = np.random.default_rng(1)
    for tipo in ("casca", "membrana", "placa"):
        xyz = np.array([[0, 0, 0], [500, 10, 3], [520, 480, 0], [-5, 500, 2]], float) + r.normal(0, 1, (4, 3))
        k1 = AR.k_casca(xyz, 30000.0, 0.2, 120.0, tipo)
        k1[0, 0] = 1e99                                            # cópia: mexer não estraga o guardado
        k2 = AR.k_casca(xyz.copy(), 30000.0, 0.2, 120.0, tipo)
        assert np.array_equal(k2, AR._k_casca(xyz, 30000.0, 0.2, 120.0, tipo))
        assert not np.array_equal(AR.k_casca(xyz, 30000.0, 0.2, 121.0, tipo), k2)   # outra espessura: outra k
        xy, R = AR._local(xyz)
        xy0, R0 = AR._local_calc(xyz)
        assert np.array_equal(xy, xy0) and np.array_equal(R, R0)
        d = r.normal(size=(4, 6))
        assert AR.tensoes(xyz, d, 30000.0, 0.2, 120.0, tipo) == AR.tensoes(xyz.copy(), d, 30000.0, 0.2, 120.0, tipo)


def _nodais_antigo(P, elem, q_vetor):
    from nucleo.areas import area_poligono
    F = np.zeros((len(P), 3))
    for e in elem:
        unicos = list(dict.fromkeys(e))
        A = area_poligono(P[unicos])
        for k in unicos:
            F[k] += np.asarray(q_vetor) * A / len(unicos)
    return F


def test_carga_nodal_da_casca_em_lote_igual_ao_laco():
    from nucleo import areas as AR
    r = np.random.default_rng(7)
    pts, elem = AR.malha(np.array([[0, 0, 0], [3000, 0, 200], [3100, 2500, 0], [-100, 2400, 50]], float), 230.0)
    elem = list(elem) + [(0, 1, 2, 2), (3, 4, 4, 5)]                     # triângulos (nó repetido)
    pts = pts + r.normal(0, 3, pts.shape)
    for q in ([0.0, 0.0, -0.004], np.array([1e-3, -2e-3, 5e-3]), [0, 0, 0]):
        assert np.array_equal(AR.nodais_uniforme(pts, elem, q), _nodais_antigo(pts, elem, q))
    assert np.array_equal(AR.nodais_uniforme(pts, [], [0, 0, 1.0]), np.zeros((len(pts), 3)))
