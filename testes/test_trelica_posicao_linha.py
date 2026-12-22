"""Posição da treliça na linha do esboço (pedido de 22/dez: "permitir editar a posição da treliça se ela está
centralizada ou alinhada com o banzo superior ou banzo inferior") — para qualquer nº de banzos e giro da seção."""
import numpy as np
import pytest

from nucleo import trelica_geo as TG

A, B = (0.0, 0.0, 3000.0), (4000.0, 0.0, 3000.0)


def _banzos_z(n, ref, rot=0.0):
    segs = TG.trelica_linha(A, B, n, 600.0, 800.0, painel=1000.0, padrao="pratt", rot=rot, ref_h=ref)
    zs = {round(float(p[2]), 6) for s in segs if s[2] == "banzo" for p in s[:2]}
    return min(zs), max(zs)


@pytest.mark.parametrize("n", [2, 3, 4, 5])
def test_centralizada_inferior_e_superior(n):
    lo, hi = _banzos_z(n, "baixo")
    assert lo == pytest.approx(3000.0) and hi > 3000.0                  # treliça em cima da linha
    lo, hi = _banzos_z(n, "cima")
    assert hi == pytest.approx(3000.0) and lo < 3000.0                  # treliça embaixo da linha
    lo, hi = _banzos_z(n, "centro")
    assert lo < 3000.0 < hi


def test_dois_banzos_igual_ao_anterior():
    assert _banzos_z(2, "baixo") == pytest.approx((3000.0, 3800.0))
    assert _banzos_z(2, "cima") == pytest.approx((2200.0, 3000.0))


def test_secao_girada_continua_apoiada_na_linha():
    lo, _hi = _banzos_z(3, "baixo", rot=180.0)
    assert lo == pytest.approx(3000.0)


def test_sobe_ref_centro_e_um_banzo():
    assert TG.sobe_ref(3, 600, 800, 0, "centro") == 0.0
    assert TG.sobe_ref(1, 600, 800, 0, "baixo") == 0.0
    assert TG.sobe_ref(4, 600, 800, 0, "baixo") == pytest.approx(400.0)
    assert np.isclose(TG.sobe_ref(3, 600, 800, 0, "cima"), -800 * 2 / 3)


def test_campo_posicao_e_o_primeiro_do_painel():
    from interface.esboco.acoes_trelica import CONF_TRELICA
    assert CONF_TRELICA["trelica"][2][0][0] == "ref_h"
