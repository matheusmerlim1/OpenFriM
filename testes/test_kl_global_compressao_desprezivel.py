"""KL pela flambagem global (29/dez): barra com compressão desprezível (ruído numérico da 1ª ordem, ex.: a viga de um
pórtico com cargas só nos nós) fica com K = 1 — antes recebia KL = π·√(EI/(λ·N)) ~ 1e11 mm e a FLT com esse
comprimento dava razão ~4e6, diferente conforme as threads do BLAS."""
import types

from nucleo.normas import kl_global as KG


def _sec(A=1630.0, Ix=6.1e6, Iy=0.9e6):
    return types.SimpleNamespace(A=A, Ix=Ix, Iy=Iy)


def test_ruido_de_compressao_fica_sem_kl_global():
    E = 200000.0
    assert KG.fatores(_sec(), E, 5000.0, 0.17, 1e-6) is None
    assert KG.fatores(_sec(), E, 5000.0, 0.17, 0.9e-6 * E * 1630.0) is None     # abaixo de 1e-6 de deformação


def test_compressao_real_continua_com_kl_global():
    E = 200000.0
    k = KG.fatores(_sec(), E, 5000.0, 0.17, 150e3)
    assert k is not None and k["KL3"] > 0 and k["lambda"] == 0.17
