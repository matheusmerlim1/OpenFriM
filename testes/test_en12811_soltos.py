"""Cargas EN 12811-1 num andaime de tubos soltos (importado do SOLIDWORKS, sem feature Andaime — pedido de 16/dez):
os tubos Pipe fora de feature viram uma pseudo-feature (nucleo.en12811_soltos) que en12811_combos.gerar aceita."""
import pytest

from nucleo import en12811_combos as EC
from nucleo import en12811_geo as G
from nucleo import en12811_soltos as S
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from testes.test_en12811_cargas import _resultante

D = 48.3


def _importado(ligar=True):
    """2 vãos de 2 m × 1 m, montantes de 2,5 m no eixo da grade; em z = 1000 e 2000 longarinas por fora (y = −D e
    1000 + D) e travessas apoiadas em cima (z + D), ao lado dos montantes — como os tubos reais do SOLIDWORKS."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", D, tw=3.2)

    def tubo(a, b):
        M.adicionar_barra(m, M.adicionar_no(m, *a), M.adicionar_no(m, *b), "T48")
    for x in (0, 2000, 4000):
        for y in (0, 1000):
            tubo((x, y, 0), (x, y, 2500))
            M.definir_apoio(m, next(n for n, c in m.juntas.items() if tuple(c) == (x, y, 0)), M.APOIOS["Rótula (fixo)"])
    for z in (1000, 2000):
        for y in (-D, 1000 + D):
            tubo((-200, y, z), (4200, y, z))
        for x in (D, 2000 + D, 4000 - D):
            tubo((x, -200, z + D), (x, 1200, z + D))
    if ligar:
        LT.ligar(m)
    return m


def test_pseudo_feature_e_geometria():
    m = _importado()
    assert not G.andaimes(m)
    t = S.feature(m)
    assert t["tipo"] == "soltos" and [x["nome"] for x in S.andaimes_ou_soltos(m)] == [S.NOME]
    geo = G.geometria(m, t)
    assert geo["xu"] == pytest.approx([0, 2000, 4000]) and geo["xv"] == pytest.approx([0, 1000])
    assert geo["z"] == pytest.approx([1000 + D, 2000 + D])                  # nível na cota das travessas
    assert len(G.travessas(geo, geo["z"][0])) == 3 and G.face(geo, geo["z"][0], "longarina", "v0")
    assert S.feature(M.novo_modelo()) is None


def test_gerar_combinacoes_nos_tubos_soltos():
    m = _importado()
    r = EC.gerar(m, S.feature(m), EC.Opcoes(classe=3, niveis=[0], q50=0.5))
    assert r.combos and any(k.startswith("ENU") for k in r.combos) and any(k.startswith("ENK") for k in r.combos)
    assert _resultante(m, "EN_Q1_N0") == pytest.approx(-2.0 * 4.0 * 1.0, rel=1e-6)   # q1 classe 3 × planta
    assert abs(_resultante(m, "EN_VSPU", 0)) > 0                              # vento nos tubos
