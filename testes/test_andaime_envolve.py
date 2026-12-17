"""Andaime envolvendo um objeto (pedido de 17/dez): torre de tubo e abraçadeira em volta de um objeto central —
n montantes num polígono em volta do eixo (vertical ou inclinado), anéis com as pontas sobrando, diagonais por face,
raio de atuação dado ou pela folga até o objeto; tubos afastados e abraçadeiras pelo mecanismo do andaime."""
import math

import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import andaime_envolve as AV
from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.projeto import Projeto


def _abr(m, t):
    return [f for f in t["barras"] if LT.eh_ligacao(m, f)]


def test_geometria_da_torre_quadrada():
    """4 montantes a 900 mm, 6 m em passos de 1,5 m: 4 níveis → 16 trechos de montante, 5 anéis × 4 tubos (pé
    incluído), 16 diagonais em zigue-zague; montantes a 900 mm do eixo; anel com 300 mm além de cada canto."""
    segs = AV.torre((0, 0, 0), (0, 0, 1), 900.0, 4, 6000.0, 1500.0, prolong=300.0)
    assert AV.resumo(segs) == {"montante": 16, "longarina": 20, "diagonal": 16}
    for a, b, p in segs:
        if p == "montante":
            assert math.hypot(a[0], a[1]) == pytest.approx(900.0) and b[2] - a[2] == pytest.approx(1500.0)
        if p == "longarina":
            lado = 900.0 * math.sqrt(2)
            assert np.linalg.norm(b - a) == pytest.approx(lado + 600.0) and a[2] == pytest.approx(b[2])
    zs = sorted({round(float(a[2])) for a, b, p in segs if p == "longarina"})
    assert zs == [0, 1500, 3000, 4500, 6000]


@pytest.mark.parametrize("diag, n_diag", [("x", 48), ("espiral", 24), ("nenhum", 0)])
def test_diagonais_e_sem_pe(diag, n_diag):
    """6 montantes, 4 níveis: X = 2 por face e nível, espiral/zigue = 1, nenhum = 0; base=False tira o anel do pé."""
    segs = AV.torre((0, 0, 0), (0, 0, 1), 1200.0, 6, 4000.0, 1000.0, diagonais=diag, base=False)
    assert AV.resumo(segs).get("diagonal", 0) == n_diag and AV.resumo(segs)["longarina"] == 24
    if diag == "espiral":                       # todas sobem no mesmo sentido (ângulo crescente)
        assert all(a[0] * b[1] - a[1] * b[0] > 0 for a, b, p in segs if p == "diagonal")


def test_eixo_inclinado_montantes_paralelos_e_aneis_perpendiculares():
    u = AV.unitario((0.2, 0.0, 1.0))
    segs = AV.torre((1000, 500, 0), u, 800.0, 4, 8000.0, 2000.0, inicio=500.0)
    for a, b, p in segs:
        d = (b - a) / np.linalg.norm(b - a)
        if p == "montante":
            assert abs(d @ u) == pytest.approx(1.0)
            r = a - np.array([1000, 500, 0]) - ((a - np.array([1000, 500, 0])) @ u) * u
            assert np.linalg.norm(r) == pytest.approx(800.0)
        if p == "longarina":
            assert d @ u == pytest.approx(0.0, abs=1e-9)
    pes = [a for a, b, p in segs if p == "montante" and (a - np.array([1000, 500, 0])) @ u < 501]
    assert len(pes) == 4                        # começa 500 mm acima do centro, ao longo do eixo


def test_raio_pela_folga_e_folga_real():
    R = AV.raio_por_folga(600.0, 150.0, 4, 48.3, True)
    assert AV.folga_real(R, 600.0, 4, 48.3, True) == pytest.approx(150.0)
    assert R == pytest.approx((300 + 150 + 24.15 + 48.3) / math.cos(math.pi / 4))
    with pytest.raises(ValueError):
        AV.raio_por_folga(600.0, 150.0, 2)
    with pytest.raises(ValueError):
        AV.torre((0, 0, 0), (0, 0, 0), 900.0, 4, 6000.0)


def test_feature_tubos_afastados_e_abracadeiras():
    """Feature no modelo: montante–anel (RA) nas 2 pontas de cada tubo do anel e montante–diagonal (SW) nas 2 pontas
    da diagonal; nenhum grupo solto; anel para dentro do montante, faces vizinhas em cotas diferentes; pés apoiados."""
    m = M.novo_modelo()
    t = T3.nova(m, AV.TIPO, [], altura=6000.0, nivel=1500.0, montantes=4, env_raio=900.0)
    assert t["nome"] == "Envolvente-1" and t["afastados"] is True and len(m.restricoes) == 4
    assert len(_abr(m, t)) == 2 * (20 + 16) and not LT.grupos_soltos(m)
    lst = AB.abracadeiras(m, so_barras=True)
    assert len(lst) == 72 and {x["tipo"] for x in lst} == {"RA", "SW"}
    aneis = [(a, b) for a, b, p, _ in T3.tubos(m, t) if p == "longarina"]
    for a, b in aneis:                         # dentro do polígono dos montantes (apótema 636 − 48,3)
        meio = (a + b) / 2
        assert math.hypot(meio[0], meio[1]) == pytest.approx(900 * math.cos(math.pi / 4) - 48.3, abs=0.1)
    zs = sorted({round(float(a[2]), 1) for a, b in aneis})
    assert zs == [0.0, 48.3, 1500.0, 1548.3, 3000.0, 3048.3, 4500.0, 4548.3, 5951.7, 6000.0]   # topo: desce


def test_cinco_montantes_eixo_inclinado_e_folga():
    """Nº ímpar de faces (a última sobe 2e), eixo inclinado, raio pela folga: todas as abraçadeiras e sem soltos."""
    m = M.novo_modelo()
    t = T3.nova(m, AV.TIPO, [], altura=12000.0, nivel=1200.0, montantes=5, env_modo="folga", env_obj_d=800.0,
                env_folga=100.0, diagonais="espiral", env_ux=0.15, env_uz=1.0)
    segs = T3.segmentos(m, t)
    assert AV.resumo(segs) == {"montante": 50, "longarina": 55, "diagonal": 50}
    assert len(_abr(m, t)) == 2 * (55 + 50) and not LT.grupos_soltos(m)


def test_eixo_pela_linha_do_esboco_e_editar():
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    ln = S.nova_linha(e, (2000, 0, 0), (2000, 0, 5000))
    t = T3.nova(m, AV.TIPO, [ln["id"]], altura=5000.0, nivel=2500.0, montantes=3, env_raio=700.0, afastados=False)
    pes = [m.juntas[j] for j in m.restricoes]
    assert len(pes) == 3 and all(math.hypot(p[0] - 2000, p[1]) == pytest.approx(700.0) for p in pes)
    T3.editar(m, "Envolvente-1", montantes=8)
    assert len(m.restricoes) == 8 and AV.resumo(T3.segmentos(m, t))["montante"] == 16


def test_salvar_abrir_e_rodar(tmp_path):
    """Guarda os parâmetros no .$2k, reabre igual e roda o peso próprio sem mecanismo (abraçadeiras rotuladas)."""
    m = M.novo_modelo()
    t = T3.nova(m, AV.TIPO, [], altura=4500.0, nivel=1500.0, montantes=6, env_raio=1100.0, env_giro=0.0,
                env_cx=500.0, env_cy=-300.0, diagonais="x", env_prolong=250.0)
    M.escrever_s2k(m, tmp_path / "a.$2k")
    t2 = S.esboco_do_modelo(Projeto.abrir(tmp_path / "a.$2k").sap)["trelicas"][0]
    assert t2["tipo"] == AV.TIPO and len(t2["barras"]) == len(t["barras"])
    for k in ("montantes", "env_raio", "env_cx", "env_cy", "env_prolong", "diagonais", "env_modo"):
        assert t2[k] == t[k]
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    r = Projeto(tmp_path / "b.$2k", tmp_path / "t", m).rodar("D", "1a", "interno")
    assert np.isfinite(r.final.desloc).all() and np.abs(r.final.desloc[:, :3]).max() < 10.0
