"""Malha de quadriláteros para chapa de contorno qualquer e regiões fechadas do esboço (15/dez)."""
import numpy as np
import pytest

from nucleo.malha_poligono import malha_2d, malha_3d
from nucleo.regioes_esboco import padrao, regioes


def _area(XY, quads):
    s = 0.0
    for q in quads:
        P = XY[list(q)]
        s += 0.5 * float(P[:, 0] @ np.roll(P[:, 1], -1) - P[:, 1] @ np.roll(P[:, 0], -1))
    return s


def _menor_angulo(XY, quads):
    pior = 180.0
    for q in quads:
        P = XY[list(q)]
        for k in range(4):
            a, b = P[k - 1] - P[k], P[(k + 1) % 4] - P[k]
            pior = min(pior, np.degrees(np.arccos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1))))
    return pior


@pytest.mark.parametrize("anel, furos, A", [
    ([[0, 0], [2000, 0], [2000, 1000], [0, 1000]], [], 2e6),
    ([[0, 0], [2000, 0], [2000, 1000], [1000, 1000], [1000, 2000], [0, 2000]], [], 3e6),          # L (côncavo)
    ([[0, 0], [2000, 0], [2000, 1000], [0, 1000]], [[[800, 300], [1200, 300], [1200, 700], [800, 700]]], 1.84e6),
    ([[0, 0], [600, 0], [0, 400]], [], 1.2e5),                                                      # triângulo
])
def test_malha_cobre_a_chapa_sem_elemento_ruim(anel, furos, A):
    XY, quads, _ = malha_2d(anel, furos, tamanho=150)
    assert _area(XY, quads) == pytest.approx(A, rel=1e-9)           # todos anti-horários, nada fora nem faltando
    assert _menor_angulo(XY, quads) > 20


def test_linha_interna_vira_nos_da_malha_e_e_recortada_no_contorno():
    """Viga que passa por baixo da chapa (e sai dela): a malha tem nós em toda a linha, só dentro da chapa."""
    XY, quads, borda = malha_2d([[0, 0], [2000, 0], [2000, 1000], [0, 1000]],
                                linhas=[([1000, -500], [1000, 1500])], tamanho=300)
    na_linha = [i for i in range(len(XY)) if abs(XY[i, 0] - 1000) < 1e-6]
    ys = sorted(XY[na_linha, 1])
    assert ys[0] == pytest.approx(0) and ys[-1] == pytest.approx(1000) and max(np.diff(ys)) < 300
    assert set(na_linha) <= set(borda) and _area(XY, quads) == pytest.approx(2e6)


def test_malha_3d_no_plano_inclinado():
    P = np.array([[0, 0, 0], [1000, 0, 0], [1000, 700, 700], [0, 700, 700]], float)
    pts, quads, _ = malha_3d(P, tamanho=200)
    n = np.cross(P[1] - P[0], P[3] - P[0])
    assert np.allclose((pts - P[0]) @ n, 0, atol=1e-6)               # tudo no plano
    a, b, d = pts[quads[0][0]], pts[quads[0][1]], pts[quads[0][3]]
    assert np.cross(b - a, d - a) @ n > 0                            # mesma normal da ordem do contorno


def _ret(x0, y0, x1, y1):
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(np.array(P[k], float), np.array(P[(k + 1) % 4], float)) for k in range(4)]


def test_regioes_do_esboco_como_os_contornos_do_solidworks():
    r = regioes(_ret(0, 0, 1000, 500))
    assert len(r) == 1 and r[0]["area"] == pytest.approx(5e5)
    r = regioes(_ret(0, 0, 1000, 500) + _ret(200, 100, 400, 300))     # contorno dentro de contorno = furo
    assert [round(x["area"]) for x in r] == [460000, 40000] and padrao(r) == [0] and len(r[0]["furos"]) == 1
    r = regioes(_ret(0, 0, 1000, 500) + [(np.array([500, -100.0]), np.array([500, 600.0]))])
    assert sorted(round(x["area"]) for x in r) == [250000, 250000]    # linha cruzando divide (sobras saem)
    assert regioes([(np.zeros(2), np.array([100.0, 0])), (np.array([100.0, 0]), np.array([100.0, 100]))]) == []
    r = regioes(_ret(0, 0, 1000, 1000) + _ret(100, 100, 900, 900) + _ret(300, 300, 700, 700))
    assert [round(x["area"]) for x in r] == [360000, 480000, 160000] and padrao(r) == [0, 2]
