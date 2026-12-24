"""Flambagem com a Estrutura do solver_lote buscada uma vez (rodada 27 de tempo): flambagem_e_1a fazia o hash do
modelo (solver_lote.chave) na 1ª ordem e de novo em K/KG; agora uma vez só, com os MESMOS λ, modos e 1ª ordem bit a
bit do caminho de antes. Com trecho rígido (outro modelo) a Estrutura recebida não vale e é ignorada."""
import numpy as np

from nucleo import flambagem_esparsa as FE, solver_lote as SL, solver_rapido as SR
from nucleo.flambagem_partes import flambagem_e_1a
from nucleo.modelador import escrever_s2k
from nucleo.projeto import Projeto
from nucleo.solver import GDL_ESPARSO, resolver_1a_ordem
from testes.modelos_galpao import galpao


def _modelo(tmp_path):
    arq = escrever_s2k(galpao(3, 6, n_combos=2, n_strength=2), tmp_path / "g.$2k")
    proj = Projeto.abrir(str(arq), tmp_path / "trab")
    return proj.malha(list(proj.sap.combos)[0])[0]


def test_um_hash_e_resultado_igual(tmp_path, monkeypatch):
    mod = _modelo(tmp_path)
    r1 = resolver_1a_ordem(mod)                                  # caminho de antes: cada parte busca a sua
    K, KG, livre = FE.matrizes(mod, FE.normais(r1.esforcos))
    lam0, vec0 = FE.autovalores(K, KG, livre, 5, GDL_ESPARSO)
    n = []
    orig = SL.chave
    monkeypatch.setattr(SL, "chave", lambda *a, **k: (n.append(1), orig(*a, **k))[1])
    lam, vec, _, r = flambagem_e_1a(mod)
    assert len(n) == 1                                           # era 2 (1ª ordem + matrizes)
    assert lam.tobytes() == lam0.tobytes() and vec.tobytes() == vec0.tobytes()
    assert r.esforcos.tobytes() == r1.esforcos.tobytes() and r.desloc.tobytes() == r1.desloc.tobytes()


class _M:
    pass


def test_estrutura_ignorada_com_outro_modelo(monkeypatch):
    mod, novo = _M(), _M()
    recebida = []
    monkeypatch.setattr(FE, "_sem_trecho_rigido", lambda m, N: (novo, N))
    monkeypatch.setattr(SL, "pode", lambda m: True)
    monkeypatch.setattr(SR, "matrizes_flambagem", lambda m, N, est=None: (recebida.append((m, est)), (1, 2, 3))[1])
    FE.matrizes(mod, np.zeros(1), True, est="estrutura de mod")
    assert recebida == [(novo, None)]
    monkeypatch.setattr(FE, "_sem_trecho_rigido", lambda m, N: (m, N))
    FE.matrizes(mod, np.zeros(1), True, est="estrutura de mod")
    assert recebida[-1] == (mod, "estrutura de mod")
