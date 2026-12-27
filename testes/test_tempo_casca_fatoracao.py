"""Modelos com casca no solver interno (rodada 5 de tempo, 23/dez): a rigidez das cascas (CSR) e a fatoração da
rigidez livre ficam guardadas pelo conteúdo (nucleo.solver_casca_cache) — a 1ª combinação fatora, as demais só
resolvem (laje de 3 600 cascas, 8 combinações: rodar 3,9 → 1,6 s). Conferido contra cada combinação montada e
fatorada do zero: resultados iguais a 1e-12; mudar o apoio refatora."""
import time

import numpy as np

from nucleo import modelador as M
from nucleo import solver_casca_cache as CC
from nucleo import solver_rapido as SR
from nucleo.projeto import Projeto
from testes.test_tempo_casca_esparsa import _laje, _rel


def _laje_combos(L=3000.0, malha=250.0):
    m = _laje(L, malha)
    m.padroes["Q"] = M.Padrao("Q", 0.0)
    M.carga_nodal(m, "Q", 3, (0.0, 0.0, -5000.0, 0, 0, 0))
    for k in range(3):
        M.definir_combinacao(m, f"K{k}", [("DEAD", 1.0 + 0.2 * k), ("Q", 1.5 - k)])
    return m


def test_uma_fatoracao_e_igual_a_do_zero(tmp_path, monkeypatch):
    m = _laje_combos()
    combos = ["C1", "K0", "K1", "K2"]
    feitas = []
    orig = SR.lu_simetrica
    monkeypatch.setattr(SR, "lu_simetrica", lambda A, **k: feitas.append(1) or orig(A, **k))   # r53: refazer
    CC.limpar()
    pn = Projeto(tmp_path / "n.$2k", tmp_path / "n", m)
    novas = pn.rodar_varias(combos, "1a", "interno")
    assert len(feitas) == 1                                       # uma fatoração para as 4 combinações
    for c, rn in zip(combos, novas):
        CC.limpar()                                               # do zero: monta e fatora de novo
        pv = Projeto(tmp_path / f"v{c}.$2k", tmp_path / f"v{c}", m)
        rv = pv.rodar(c, "1a", "interno")
        for a, b in ((rv.final.desloc, rn.final.desloc), (rv.final.reacoes, rn.final.reacoes),
                     (rv.final.esforcos, rn.final.esforcos)):
            assert _rel(a, b) < 1e-12, c
    assert len(feitas) == 1 + len(combos)


def test_outro_apoio_refatora(tmp_path):
    CC.limpar()
    m = _laje_combos()
    r1 = Projeto(tmp_path / "a.$2k", tmp_path / "a", m).rodar("C1", "1a", "interno")
    M.definir_apoio(m, 4, M.APOIOS["Engaste"])
    r2 = Projeto(tmp_path / "b.$2k", tmp_path / "b", m).rodar("C1", "1a", "interno")
    CC.limpar()
    r3 = Projeto(tmp_path / "c.$2k", tmp_path / "c", m).rodar("C1", "1a", "interno")
    assert _rel(r2.final.desloc, r3.final.desloc) < 1e-12
    assert _rel(r1.final.desloc, r2.final.desloc) > 1e-6


def test_tempo_folgado(tmp_path):
    CC.limpar()
    m = _laje_combos(8000.0, 200.0)
    p = Projeto(tmp_path / "t.$2k", tmp_path / "t", m)
    t0 = time.perf_counter()
    rods = p.rodar_varias(["C1", "K0", "K1", "K2"], "1a", "interno")
    assert not any(isinstance(r, Exception) for r in rods)
    assert time.perf_counter() - t0 < 60.0            # medido: ~1 s (antes: ~2,5 s, 4 fatorações)
    CC.limpar()
    assert np.isfinite(rods[-1].final.desloc).all()
