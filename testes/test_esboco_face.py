"""Esboço na face de uma chapa (15/dez): a face sob o cursor vira plano e o esboço abre nela, como no SOLIDWORKS."""
import numpy as np
import pytest

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import esboco_face as EF
from nucleo import modelador as MD
from testes.test_chapas import XY, _esboco_ret, app, j  # noqa: F401


def _chapa(m, t=10.0, furo=((400, 400), (600, 600))):
    nome = _esboco_ret(m, 1000, 1000, furo=furo)
    CH.nova(m.esboco, nome, t, "A36", "cego")
    CH.reconstruir(m)


def test_raio_acerta_a_face_de_cima_de_baixo_e_nao_o_furo():
    m = MD.novo_modelo()
    _chapa(m)
    t, f = EF.face_no_raio(m, [200, 200, 500], [200, 200, -500])
    assert "de cima" in f["nome"] and f["origem"][2] == pytest.approx(10.0) and t == pytest.approx(0.49)
    _, f = EF.face_no_raio(m, [200, 200, -500], [200, 200, 500])
    assert "de baixo" in f["nome"] and np.allclose(f["normal"], [0, 0, -1])
    achou = EF.face_no_raio(m, [500, 500, 500], [500, 500, -500])        # no furo: passa direto
    assert achou is None or "lateral" in achou[1]["nome"]
    assert EF.face_no_raio(m, [2000, 2000, 500], [2000, 2000, -500]) is None
    _, f = EF.face_no_raio(m, [-500, 300, 5], [500, 300, 5])              # de lado: face lateral
    assert "lateral" in f["nome"] and np.allclose(f["normal"], [-1, 0, 0])


def test_plano_da_face_cria_uma_vez_e_o_esboco_fica_na_face():
    m = MD.novo_modelo()
    _chapa(m, t=12.0)
    nome = next(f["nome"] for f in EF.todas_as_faces(m) if "de cima" in f["nome"])
    p1 = EF.plano_da_face(m, nome)
    p2 = EF.plano_da_face(m, nome)
    planos = [p for p in S.planos_do_modelo(m) if p.nome == p1]
    assert p1 == p2 == nome and len(planos) == 1
    p = planos[0]
    assert np.allclose(p.normal, [0, 0, 1]) and p.origem[2] == pytest.approx(12.0)
    assert np.allclose(p.v, [0, 1, 0]) and np.allclose(p.u, [1, 0, 0])   # reto, como os planos globais
    S.adicionar_linha(m, np.array([100.0, 100, 12]), np.array([300.0, 100, 12]), p1)
    assert EF.plano_da_face(m, "Chapa9 — face nada") is None


def test_clicar_na_face_da_chapa_abre_esboco_nela(j):
    m = j.proj.sap
    _chapa(m, t=8.0)
    j.esb.iniciar("linha")
    assert j.esb.escolhendo
    j.esb._raio = lambda x, y: [np.array([200.0, 200, 900]), np.array([200.0, 200, -900])]
    nome = j.esb.plano_na_tela(0, 0)
    assert "Chapa1 — face de cima" == nome                               # a face ganha do Plano XY atrás dela
    j.esb.passar_plano(nome)
    j.desenhar()                                                          # face realçada sem erro
    j.esb.clique(0, 0)
    assert j.esb.ativo and j.esb.plano.nome == nome and j.esb.plano.origem[2] == pytest.approx(8.0)
    j.esb.sair(False)
    j.esb.iniciar("linha")                                                # fora da chapa: o plano XY
    j.esb._raio = lambda x, y: [np.array([3000.0, 0, 900]), np.array([3000.0, 0, -900])]
    assert j.esb.plano_na_tela(0, 0) != nome
