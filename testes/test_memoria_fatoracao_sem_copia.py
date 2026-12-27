"""Memória r51: a fatoração guardada na Estrutura (solver_rapido._fatoracao → fatorar(…, fixa=True)) não guarda mais a
cópia CSC de K[livre, livre] — a conferência pelo resíduo faz K·x com a própria K e a LU antiga refaz a cópia só se
for pedida (andaime de 19 mil barras: ~150 MB a menos depois da análise). Deslocamentos e esforços IGUAIS byte a byte
aos de antes; a cópia refeita é a mesma matriz."""
import numpy as np

from nucleo import solver_lote as SL, solver_rapido as SR
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def _malhas():
    out = []
    for m in (MG.andaime_grande(4, 2, 3, 2), MG.andaime_grande(3, 1, 3, 2, cabos=False, rotulas=True)):
        out.append(montar_mastan(m, next(iter(m.combos)))[0])
    return out


def _resolver(mod):
    SL.limpar()
    r = SR.resolver_1a(mod)
    est = SL.estrutura(mod)
    return r, est


def _estado(resolve) -> dict:
    return next(c.cell_contents for c in resolve.__closure__ if isinstance(c.cell_contents, dict)
                and "ok" in c.cell_contents)


def test_resultados_iguais_aos_de_antes(monkeypatch):
    for mod in _malhas():
        assert 6 * len(mod.nos) > SL.GDL_ESPARSO                       # LU esparsa (a que guardava a cópia)
        novo, est = _resolver(mod)
        (livre, _, resolve), = est.lu.values()
        assert _estado(resolve)["A"] is None                           # sem a cópia de K[livre, livre]
        orig = SR.fatorar
        monkeypatch.setattr(SR, "fatorar", lambda K, livre, esparsa, fixa=False: orig(K, livre, esparsa))
        velho, est2 = _resolver(mod)
        monkeypatch.setattr(SR, "fatorar", orig)
        (_, _, res2), = est2.lu.values()
        assert _estado(res2)["A"] is not None                          # como antes: a cópia ficava
        assert novo.desloc.tobytes() == velho.desloc.tobytes()
        assert novo.reacoes.tobytes() == velho.reacoes.tobytes()
        assert np.asarray(novo.esforcos).tobytes() == np.asarray(velho.esforcos).tobytes()
    SL.limpar()


def test_copia_refeita_e_produto_iguais_a_matriz():
    mod = _malhas()[0]
    _, est = _resolver(mod)
    (livre, _, _), = est.lu.values()
    A = est.K[livre][:, livre].tocsc()
    x = np.random.default_rng(51).normal(size=(int(livre.sum()), 3))
    assert np.allclose(SR._produto(est.K, livre, x), A @ x, rtol=1e-13, atol=1e-6)
    assert np.allclose(SR._produto(est.K, livre, x[:, 0]), A @ x[:, 0], rtol=1e-13, atol=1e-6)
    chamadas = []
    res = SR.lu_simetrica(A.copy(), refazer=lambda: chamadas.append(1) or A.copy(), produto=lambda v: A @ v)
    assert _estado(res)["A"] is None and not chamadas
    b = A @ x
    assert np.allclose(res(b), x, atol=1e-6) and not chamadas
    _estado(res)["lu"] = None                                          # força a LU antiga: refaz a cópia uma vez
    assert np.allclose(res(b), x, atol=1e-6) and np.allclose(res(b), x, atol=1e-6) and chamadas == [1]
    SL.limpar()
