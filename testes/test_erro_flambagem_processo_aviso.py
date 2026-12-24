"""Flambagem em processos (24/dez): o mecanismo que só aparece na flambagem (pilar birrotulado de modelo plano, torção
livre nas duas pontas) era tirado dos livres no trabalhador — o λ saía certo —, mas a lista de GDL achados ficava lá
e o aviso "Mecanismo sem carga" sumia quando a combinação ia a um processo. Agora o trabalhador devolve os achados."""
import numpy as np
import pytest

from nucleo import flambagem_processos as FPR
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.flambagem_partes import flambagem_e_1a
from nucleo.projeto import Projeto
from testes.test_erro_flambagem_mecanismo import _pilar_plano


def _mod(tmp_path):
    m = _pilar_plano((True, True, False, False, False, False))
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "p.$2k"), tmp_path / "p")
    return pj.malha("C1")[0]


def test_aviso_do_mecanismo_volta_do_trabalhador(tmp_path, monkeypatch):
    mod = _mod(tmp_path)
    lam0, _, _, r0 = flambagem_e_1a(mod)                           # serial
    assert r0.travados
    monkeypatch.setattr(FPR, "GDL_MIN", 0)                        # o pilar vai ao processo, como um modelo grande
    usados = []
    orig = FPR.resolver
    monkeypatch.setattr(FPR, "resolver", lambda *a, **k: usados.append(1) or orig(*a, **k))
    with FPR.pool(2) as ex:
        if ex is None:
            pytest.skip("pool de processos não abriu nesta máquina")
        lam, _, _, r = flambagem_e_1a(mod)
    assert usados and FPR.picos_mb()                              # a conta foi mesmo ao trabalhador
    assert sorted(r.travados) == sorted(r0.travados)
    assert np.allclose(lam, lam0, rtol=FPR.TOL_LAMBDA)


def test_tarefa_devolve_os_achados():
    from scipy import sparse
    K = sparse.diags([2.0, 1.0, 0.0]).tocsc()                     # 3º GDL: K e KG nulas (mecanismo)
    KG = sparse.diags([-1.0, -1.0, 0.0]).tocsc()
    lam, modos, _, achados = FPR._tarefa(K, KG, np.ones(3, bool), 2, 600)
    assert achados == [2] and np.allclose(sorted(lam), [1.0, 2.0])
