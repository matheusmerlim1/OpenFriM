"""Rodada 31 de tempo — memória da 2ª ordem do solver interno em paralelo: a LU de K + KG da iteração anterior sai
antes da nova (antes as duas ficavam juntas durante a fatoração: andaime de 46 mil GDL, pico de memória reservada
+1 050 → +720 MB por rodada) e a estimativa por rodada (paralelo.mb_por_rodada) passa de 8 para 18 kB por GDL —
medido ~15,6 kB por GDL de 8,8 a 60 mil GDL (o SuperLU reserva conforme os termos da matriz, com os zeros dos
blocos desde a r30; r32: ~6,8 kB por GDL com a LU pela ordem dos nós, nucleo/ordem_nos → 9 kB por GDL). Mesmo
resultado (só muda quando a LU velha é solta)."""
import weakref

from nucleo import paralelo as PA
from nucleo import solver as S
from nucleo import solver_lote as SL
from nucleo import solver_rapido as SR
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def test_lu_anterior_solta_antes_da_nova(monkeypatch):
    SL.limpar()
    mod, _ = montar_mastan(MG.andaime_grande(3, 2, 2, 1), "C1")
    S.resolver_1a_ordem(mod)                             # a da 1ª ordem fica guardada (fora da conta)
    vivas, chamadas = [], []
    orig = SR.fatorar

    def espia(K, livre, esparsa):
        chamadas.append(sum(r() is not None for r in vivas))
        f = orig(K, livre, esparsa)
        vivas.append(weakref.ref(f))
        return f
    monkeypatch.setattr(SR, "fatorar", espia)
    S.resolver_2a_ordem(mod)
    assert len(chamadas) >= 2 and SL.estrutura(mod).ndof > SL.GDL_ESPARSO
    assert chamadas == [0] * len(chamadas)               # nenhuma LU de iteração anterior viva na fatoração


def test_estimativa_2a_medida():
    for gdl in (8766, 46278, 60222, 119442):
        mb = PA.mb_por_rodada(gdl, "interno", "2a")
        assert 1.15 * 0.0068 * gdl < mb < 2.0 * 0.0068 * gdl + 50.0       # r32: LU pela ordem dos nós
        assert PA.mb_por_rodada(gdl, "interno", "1a") < mb
    assert PA.mb_por_rodada(46278, "opensees", "2a") == 150.0 + 0.008 * 46278    # os outros motores como antes
    assert PA.mb_por_rodada(46278, "interno", "flamb") == 50.0 + 0.008 * 46278
