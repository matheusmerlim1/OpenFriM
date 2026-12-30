"""LU esparsa em modo simétrico (rodada 4 de tempo do Analisar, 22/dez): nucleo.solver_rapido.lu_simetrica fatora a
rigidez com ordem MMD de A + Aᵀ e pivô na diagonal (muito menos preenchimento que a COLAMD com pivoteamento parcial
de antes: andaime de 57 mil GDL 1,5 → 0,13 s; de 178 mil, 17 → ~1 s; também na 2ª ordem e na flambagem). Conferido
contra a LU de antes (splu padrão): deslocamentos, reações, esforços, razões e autovalores da flambagem iguais a
~1e-9 relativo; matriz indefinida ou singular volta à LU antiga."""
import time

import numpy as np
import pytest
import scipy.sparse as sp

from nucleo import solver_lote as SL
from nucleo import solver_rapido as SR
from nucleo import superlu_dono as SD
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _rodar(tmp_path, nome, sap):
    SL.limpar()                                  # estrutura e fatoração guardadas: montar de novo
    p = Projeto(tmp_path / f"{nome}.$2k", tmp_path / nome, sap)
    rs = p.rodar_varias(list(p.combos), "1a", "interno")
    a = p.verificar_aisc("1a", motor="interno")
    return p, rs, a


def _antiga(A, fator=None, **_):                 # fator: o da flambagem em série (r27) — a antiga refatora
    # (**_: refazer/produto da cópia não guardada, r51 — a antiga guarda a própria A). Tempo r65: o splu padrão
    # pela thread dona (nucleo/superlu_dono, os mesmos números): direto, nas threads do rodar_varias, a memória
    # das fatorações não voltava (~300 MB a mais na sessão inteira do pytest)
    try:
        lu = SD.splu(A)
    except RuntimeError as e:
        raise np.linalg.LinAlgError(str(e)) from None
    return lu.solve


def _rel(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    return float(np.abs(x - y).max() / max(np.abs(x).max(), 1e-30))


@pytest.mark.parametrize("modelo", ["andaime", "cabos_rotulas"])
def test_resultados_iguais_a_lu_antiga(tmp_path, monkeypatch, modelo):
    sap = MG.andaime_grande(4, 2, 3, 6) if modelo == "andaime" else MG.andaime_grande(3, 2, 3, 4, cabos=True,
                                                                                     rotulas=True)
    usadas = []
    orig = SR.lu_simetrica
    monkeypatch.setattr(SR, "lu_simetrica", lambda A, *f, **k: usadas.append(A.shape) or orig(A, *f, **k))
    _, novo, an = _rodar(tmp_path, "n", sap)
    assert usadas and usadas[0][0] > 600                     # caminho esparso de fato
    monkeypatch.setattr(SR, "lu_simetrica", _antiga)
    _, velho, av = _rodar(tmp_path, "v", sap)
    for rn, rv in zip(novo, velho):
        assert rn.combo == rv.combo
        for a, b in ((rn.final.desloc, rv.final.desloc), (rn.final.reacoes, rv.final.reacoes),
                     (rn.final.esforcos, rv.final.esforcos)):
            assert _rel(b, a) < 1e-8
    assert an.keys() == av.keys()
    assert max(abs(an[f]["razao"] - av[f]["razao"]) for f in an) < 1e-8
    assert all(an[f]["combo"] == av[f]["combo"] for f in an)


def test_segunda_ordem_e_flambagem_iguais_a_lu_antiga(tmp_path, monkeypatch):
    sap = MG.andaime_grande(4, 2, 3, 3)

    def rodar(nome):
        SL.limpar()
        p = Projeto(tmp_path / f"{nome}.$2k", tmp_path / nome, sap)
        return {(r.combo, an): r for an in ("2a", "flamb") for r in p.rodar_varias(p.combos[:2], an, "interno")}
    novo = rodar("n")
    monkeypatch.setattr(SR, "lu_simetrica", _antiga)
    velho = rodar("v")
    for k, rn in novo.items():
        rv = velho[k]
        assert _rel(rv.final.desloc, rn.final.desloc) < 1e-8 and _rel(rv.final.esforcos, rn.final.esforcos) < 1e-8
        if k[1] == "flamb":
            la, lb = np.array([x for x, _ in rv.modos]), np.array([x for x, _ in rn.modos])
            assert len(la) == len(lb) and np.abs(la - lb).max() < 1e-8 * np.abs(la).max()


def test_indefinida_volta_a_lu_antiga_e_singular_da_erro():
    A = sp.csc_matrix(np.array([[0.0, 1.0, 0], [1.0, 0.0, 0], [0, 0, 2.0]]))     # pivô zero na diagonal
    b = np.array([1.0, 2.0, 3.0])
    assert np.allclose(SR.lu_simetrica(A)(b), np.linalg.solve(A.toarray(), b))
    with pytest.raises(np.linalg.LinAlgError):
        SR.lu_simetrica(sp.csc_matrix(np.array([[1.0, 1.0], [1.0, 1.0]])))
    r = np.random.default_rng(3)
    M = sp.random(300, 300, 0.02, random_state=4)
    S = (M + M.T + sp.eye(300) * 0.5).tocsc()                                   # simétrica indefinida
    B = r.normal(size=(300, 4))
    x = SR.lu_simetrica(S)(B)
    assert np.abs(S @ x - B).max() < 1e-8 * np.abs(B).max()


def test_tempo_folgado(tmp_path):
    sap = MG.andaime_grande(12, 4, 10, 4)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", sap)
    t0 = time.perf_counter()
    assert all(not isinstance(r, Exception) for r in p.rodar_varias(list(p.combos), "1a", "interno"))
    assert time.perf_counter() - t0 < 30.0          # medido: ~1 s (antes ~2,9 s; 178 mil GDL: 24,6 → 3,4 s)
