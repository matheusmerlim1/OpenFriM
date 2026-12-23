"""Modos de direção das cargas do painel (nucleo/carga_direcoes, pedido de 23/dez): alinhada a uma coordenada (global
ou eixo local da barra), componentes numa carga só (nó: Fx…Mz; barra: qx qy qz / Px Py Pz, global ou local) e
alinhada a um plano (normal ou a um ângulo). Tudo vira as estruturas de sempre e o .$2k grava o mesmo que o SAP2000
entenderia (componentes globais)."""
import numpy as np
import pytest

from nucleo import carga_clique as CC
from nucleo import carga_direcoes as CD
from nucleo import modelador as M


def _viga():
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    a, b, c = (M.adicionar_no(m, x, 0, 0) for x in (0, 2000, 4000))
    return m, (a, b, c), (M.adicionar_barra(m, a, b, "T48"), M.adicionar_barra(m, b, c, "T48"))


def test_modo():
    assert CD.modo({"direcao": "comp"}) == "comp" and CD.modo({"modo": "comp", "direcao": "X"}) == "comp"
    assert CD.modo({"modo": "plano"}) == "plano" and CD.modo({}) == "eixo"


def test_distribuida_por_componentes_globais_vira_uma_carga_por_direcao():
    m, _, (f1, f2) = _viga()
    msg = CC.aplicar(m, "dist", [f1], {"padrao": "D", "modo": "comp", "direcao": "comp", "fx": 1.0, "fz": -2.0})
    c = m.padroes["D"].barras
    assert [list(x.direcao) for x in c] == [[1, 0, 0], [0, 0, 1]]
    assert [x.trechos[0][2] for x in c] == [1.0, -2.0] and "qx = 1, qz = −2" not in msg and "qx = 1" in msg


def test_concentrada_por_componentes_locais():
    m, _, (f1, _f2) = _viga()
    CC.aplicar(m, "ponto", [f1], {"padrao": "P", "modo": "comp", "direcao": "comp", "sistema": "local",
                                  "fy": 3.0, "dist": 500.0})
    (p,) = m.padroes["P"].pontos
    assert np.allclose(p.direcao, m.eixos_sap(f1)[1]) and p.P == pytest.approx(3000.0) and p.dist == 500.0


def test_eixo_local_e_zero_nos_componentes():
    m, _, (f1, _f2) = _viga()
    CC.aplicar(m, "dist", [f1], {"padrao": "D", "direcao": "-2", "valor": 4.0})
    (c,) = m.padroes["D"].barras
    assert np.allclose(c.direcao, m.eixos_sap(f1)[1]) and c.trechos[0][2] == pytest.approx(-4.0)
    with pytest.raises(ValueError, match="componentes"):
        CC.aplicar(m, "dist", [f1], {"padrao": "D", "modo": "comp", "direcao": "comp"})


def test_alinhada_ao_plano_normal_e_angulo():
    m, (a, b, _c), (f1, _f2) = _viga()
    CC.aplicar(m, "no", [b], {"padrao": "N", "modo": "plano", "plano": "Plano XZ (Y = 0)", "sentido": "normal",
                              "valor": 2.0})
    F = m.padroes["N"].nos[0][1]
    assert np.allclose(F, [0, -2000.0, 0, 0, 0, 0])               # normal do XZ = X × Z = −Y
    CC.aplicar(m, "dist", [f1], {"padrao": "N", "modo": "plano", "plano": "Plano XY (Z = 0)", "sentido": "angulo",
                                 "ang": 90.0, "valor": 1.5})
    c = m.padroes["N"].barras[-1]
    assert np.allclose(c.direcao, [0, 1, 0]) and c.trechos[0][2] == pytest.approx(1.5)
    pr = CC.previa(m, "dist", [f1], {"modo": "plano", "plano": "Plano XY (Z = 0)", "sentido": "angulo", "ang": 90.0,
                                     "valor": 1.5})
    assert len(pr) == 5 and all(x["vetor"][1] > 0 for x in pr)
    with pytest.raises(ValueError, match="não existe"):
        CC.aplicar(m, "no", [b], {"padrao": "N", "modo": "plano", "plano": "Plano 9", "valor": 1.0})


def test_exporta_componentes_globais_e_volta_igual(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, _, (f1, _f2) = _viga()
    CC.aplicar(m, "dist", [f1], {"padrao": "D", "modo": "plano", "plano": "Plano XY (Z = 0)", "sentido": "angulo",
                                 "ang": 30.0, "valor": 2.0})
    arq = escrever_s2k(m, tmp_path / "d.$2k")
    txt = arq.read_text(encoding="utf-8")
    assert "Dir=X" in txt and "Dir=Y" in txt and "CoordSys=GLOBAL" in txt      # o SAP2000 lê componentes globais
    m2 = ler_sap(arq)
    q = sum(c.trechos[0][2] * np.asarray(c.direcao) for c in m2.padroes["D"].barras)
    assert np.allclose(q, 2.0 * np.array([np.cos(np.radians(30)), np.sin(np.radians(30)), 0]))
