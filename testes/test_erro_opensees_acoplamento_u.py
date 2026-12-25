"""Erros-10 (25/dez): OpenSees sem o acoplamento do U com JMod ≠ 1 (Secao.acop).

O solver interno multiplica a flexibilidade cruzada cortante–torção do balanço por acop (solver_lote.acoplamento_sap,
como o SAP2000 26; erros-8), mas o OpenSees montava o par de sempre (opensees_cisalhamento: elemento no centro de
cisalhamento com Tᵀ·k·T) sem o fator: balanço C150X12.2 de catálogo com o giro sob V2 e o deslocamento sob torção
10 % (JMod 1,23) a 41 % (JMod 2, A2Mod 2) abaixo do SAP2000 e do interno; pórtico de U da bateria erros-7 com M3 da
reação 10 % fora. Agora o par leva o centro de cisalhamento a acop·e e a área de cortante 1/A' = 1/A + (1 − acop²)·e²/J
(opensees_cisalhamento.equivalente) — a mesma K do interno, exata para qualquer comprimento (A' pode ser negativa)."""
import tempfile
from pathlib import Path

import numpy as np
import pytest

from nucleo import opensees as O
from nucleo.modelo import Secao
from nucleo.opensees_cisalhamento import equivalente
from nucleo.solver_lote import k_local
from testes import bateria_sap_util as BU
from testes.test_erro_acoplamento_u_jmod import CASOS, _balanco

U150 = (1540.0, 5.45e6, 2.86e5, 30600.0, 1.26e9, 84600.0, 16200.0)        # C150X12.2: A, Izz, Iyy, J, Cw, Zzz, Zyy


def _k(s, L, E=200000.0, G=76923.0):
    return k_local(E, G, s.A, s.Izz, s.Iyy, s.J, np.array([L]), s.Ayy, s.Azz, s.ysc, s.zsc, s.acop)[0]


def _k_neg(s, L, E=200000.0, G=76923.0):
    """K com φ de qualquer sinal no plano de v (área de cortante negativa entra na conta, como no OpenSees; o
    k_local só aceita A > 0): o plano de Timoshenko à mão + o resto do k_local, depois o centro de cisalhamento."""
    from nucleo.solver_lote import centro_cisalhamento
    phy = 12 * E * s.Izz / (G * s.Ayy * L ** 2)
    a = E * s.Izz / ((1 + phy) * L ** 3)
    k = k_local(E, G, s.A, 0.0, s.Iyy, s.J, np.array([L]), np.inf, s.Azz)
    for (p, q), x in {(1, 1): 12, (1, 5): 6 * L, (1, 7): -12, (1, 11): 6 * L, (5, 5): (4 + phy) * L * L,
                      (5, 7): -6 * L, (5, 11): (2 - phy) * L * L, (7, 7): 12, (7, 11): -6 * L,
                      (11, 11): (4 + phy) * L * L}.items():
        k[0, p, q] += a * x
        if p != q:
            k[0, q, p] += a * x
    return centro_cisalhamento(k, np.array([s.ysc]), np.array([s.zsc]))[0]


@pytest.mark.parametrize("acop,L", [(1.02, 3000.0), (1.02, 300.0), (1.1103, 3000.0), (1.1103, 500.0),
                                    (1.414, 200.0)])
def test_par_equivalente_tem_a_k_do_interno(acop, L):
    s = Secao(1, "U", *U150, Ayy=772.16, Azz=850.1, zsc=-29.89, acop=acop)
    e = equivalente(s)
    assert e.acop == 1.0 and e.zsc == pytest.approx(acop * s.zsc) and e.J == s.J and e.Azz == s.Azz
    assert 1 / e.Ayy == pytest.approx(1 / s.Ayy + (1 - acop ** 2) * s.zsc ** 2 / s.J)
    K, Ke = _k(s, L), (_k(e, L) if e.Ayy > 0 else _k_neg(e, L))
    assert np.abs(Ke - K).max() <= 1e-12 * np.abs(K).max()


def test_sem_acoplamento_a_secao_e_a_mesma():
    s = Secao(1, "U", *U150, Ayy=772.16, Azz=850.1, zsc=-29.89)
    assert equivalente(s) is s                                   # galpão (U de seção própria): acop = 1, nada muda


@pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
@pytest.mark.parametrize("caso", list(CASOS))
def test_balanco_no_opensees_igual_ao_sap2000(tmp_path, caso):
    F, H, mud, nome, u1, r3 = CASOS[caso]
    d = BU.resultados_of(_balanco(F, H, mud, nome), tmp_path, motor="opensees")["desloc"]["2"]
    assert d[0] == pytest.approx(u1, rel=2e-4) and d[5] == pytest.approx(r3, rel=2e-4)


@pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
def test_portico_de_u_opensees_igual_ao_interno():
    from testes import bateria_sap_erros7 as B
    i = BU.resultados_of(B.portico_u(), Path(tempfile.mkdtemp()))
    o = BU.resultados_of(B.portico_u(), Path(tempfile.mkdtemp()), motor="opensees")
    chave, dif, onde = BU.pior(o, i)
    assert dif < 1e-4, (chave, onde)
