"""Andaime/torre a partir de linhas do esboço escolhidas uma a uma (pedido de 16/dez): sem desenhar o retângulo, as
linhas que já estão no esboço — mesmo sem se tocarem — completam a base: 4 linhas (2 pares paralelos), 2 lados opostos
ou 2 lados a partir de um canto."""
import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import trelica_geo as TG
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401


def _ln(a, b):
    return {"a": np.array(a, float), "b": np.array(b, float)}


def _mesmo_retangulo(cantos, esperado):
    assert {tuple(np.round(c, 3)) for c in cantos} == {tuple(map(float, p)) for p in esperado}


RET = [(0, 0, 0), (6000, 0, 0), (6000, 1200, 0), (0, 1200, 0)]


def test_quatro_linhas_que_nao_se_tocam_e_que_passam_do_canto():
    ls = [_ln((-500, 0, 0), (5000, 0, 0)),                 # passa do canto à esquerda e não chega ao da direita
          _ln((6000, 100, 0), (6000, 1100, 0)),            # não toca em ninguém
          _ln((5800, 1200, 0), (300, 1200, 0)),
          _ln((0, 1500, 0), (0, -200, 0))]
    cantos = TG.retangulo_de_linhas([ls[0], ls[2], ls[1], ls[3]])    # em qualquer ordem
    _mesmo_retangulo(cantos, RET)
    for k in range(4):                                     # na ordem do contorno (lados = os do retângulo)
        assert min(abs(np.linalg.norm(cantos[k] - cantos[k - 1]) - v) for v in (6000.0, 1200.0)) < 1e-6


def test_dois_lados_opostos_ou_dois_lados_de_um_canto():
    _mesmo_retangulo(TG.retangulo_de_linhas([_ln((0, 0, 0), (6000, 0, 0)), _ln((6000, 1200, 0), (0, 1200, 0))]),
                     RET)
    _mesmo_retangulo(TG.retangulo_de_linhas([_ln((0, 0, 0), (6000, 0, 0)), _ln((0, 1200, 0), (0, 0, 0))]), RET)
    _mesmo_retangulo(TG.retangulo_de_linhas([_ln((100, 0, 0), (6000, 0, 0)), _ln((0, 50, 0), (0, 1200, 0))]), RET)


def test_linhas_que_nao_formam_retangulo_sao_recusadas():
    with pytest.raises(ValueError, match="2 linhas"):
        TG.retangulo_de_linhas([_ln((0, 0, 0), (1000, 0, 0))])
    with pytest.raises(ValueError, match="paralelas"):
        TG.retangulo_de_linhas([_ln((0, 0, 0), (6000, 0, 0)), _ln((0, 0, 0), (0, 1000, 0)),
                                _ln((0, 1000, 0), (6000, 1500, 0)), _ln((6000, 0, 0), (6000, 1500, 0))])
    with pytest.raises(ValueError, match="esquadro"):
        TG.retangulo_de_linhas([_ln((0, 0, 0), (1000, 0, 0)), _ln((0, 0, 0), (700, 700, 0))])
    with pytest.raises(ValueError, match="mesma reta"):
        TG.retangulo_de_linhas([_ln((0, 0, 0), (1000, 0, 0)), _ln((2000, 0, 0), (3000, 0, 0))])


def test_andaime_escolhendo_as_linhas_uma_a_uma(j, monkeypatch):
    e = S.esboco_do_modelo(j.proj.sap)
    for a, b in [((-500, 0, 0), (5000, 0, 0)), ((6000, 100, 0), (6000, 1100, 0)), ((5800, 1200, 0), (300, 1200, 0)),
                 ((0, 1500, 0), (0, -200, 0)), ((9000, 0, 0), (9500, 500, 0))]:
        S.nova_linha(e, a, b)
    n0 = len(e["linhas"]) - 5
    j.ac_andaime.trigger()
    _cliques(j, monkeypatch, [n0, n0 + 4, n0 + 4, n0 + 1, n0 + 2, n0 + 3])
    logs = []
    monkeypatch.setattr(j, "log", logs.append)
    assert j.esb.clique_trelica(0, 0) and "escolha mais" in logs[-1]       # 1 linha solta: não fecha
    assert j.esb.clique_trelica(0, 0) and "escolha mais" in logs[-1]       # a 45°: não é canto em esquadro
    j.esb.clique_trelica(0, 0)                                              # clicar de novo tira a linha
    assert len(j.esb._fs["linhas"]) == 1
    assert j.esb.clique_trelica(0, 0) and "✓ cria" in logs[-1]             # 2 de um canto, sem se tocarem
    assert j.esb.clique_trelica(0, 0) and "escolha mais" in logs[-1]       # 3: falta uma
    assert j.esb.clique_trelica(0, 0) and "✓ cria" in logs[-1] and len(j.esb._fs["linhas"]) == 4
    j.esb.pfs.definir("altura", 4000.0)
    assert j.esb.segmentos_previa()
    j.canto._ok()
    (t,) = e["trelicas"]
    m = j.proj.sap
    pes = sorted({tuple(np.round(m.juntas[n][:2])) for n in m.restricoes})
    assert (0.0, 0.0) in pes and (6000.0, 1200.0) in pes and len(t["linhas"]) == 4


def test_duas_linhas_de_um_canto_ja_bastam(j, monkeypatch):
    e = S.esboco_do_modelo(j.proj.sap)
    S.nova_linha(e, (0, 0, 0), (6000, 0, 0))
    S.nova_linha(e, (0, 0, 0), (0, 1200, 0))
    n0 = len(e["linhas"]) - 2
    j.ac_andaime.trigger()
    _cliques(j, monkeypatch, [n0, n0 + 1])
    j.esb.clique_trelica(0, 0)
    j.esb.clique_trelica(0, 0)
    j.canto._ok()
    (t,) = e["trelicas"]
    assert t["tipo"] == "andaime" and t["barras"]
