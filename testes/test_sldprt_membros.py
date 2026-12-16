"""Membros (nucleo.sldprt.membros): eixo, comprimento, pontas no centroide e seção (segmentos do esboço, forma e
medidas) de corpos prismáticos — prismas sintéticos e, se existir, um arquivo real."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import perfis_sw as PS
from nucleo.sldprt import container as C
from nucleo.sldprt import membros as M
from nucleo.sldprt import parasolid as X
from nucleo.sldprt import sintetico as S
from nucleo.sldprt import topologia as T

REAL = Path(r"C:\SolidworksDB\Weldment Profiles\Fiber\F0257-01.SLDPRT")
TEE = [(-50, 0), (-50, -10), (-5, -10), (-5, -100), (5, -100), (5, -10), (50, -10), (50, 0)]
CANT = [(0, 0), (64, 0), (64, 6.4), (6.4, 6.4), (6.4, 64), (0, 64)]


def _membro(aneis, comp, **kw):
    cs = T.corpos(X.nos(S.xt_prisma(aneis, comp, **kw)))
    return M.membro(next(iter(cs.values())))


@pytest.mark.parametrize("eixo", [(1, 0, 0), (0, 0, 1), (1, 1, 0), (0.3, -0.5, 0.8)])
def test_tubo_retangular_em_qualquer_direcao(eixo):
    ext = [(-50, -25), (50, -25), (50, 25), (-50, 25)]
    furo = [(-44, -19), (-44, 19), (44, 19), (44, -19)]          # horário
    m = _membro([ext, furo], 2500, origem=(100, 200, 300), eixo=eixo)
    d = np.asarray(eixo, float) / np.linalg.norm(eixo)
    assert m["prismatico"] and m["comprimento"] == pytest.approx(2500)
    assert abs(abs(np.dot(m["eixo"], d)) - 1) < 1e-9
    s = m["secao"]
    assert s["forma"] == "Box" and sorted((s["largura"], s["altura"])) == pytest.approx([50, 100])
    assert s["A"] == pytest.approx(100 * 50 - 88 * 38)
    ab = sorted([m["a"], m["b"]], key=lambda p: float(np.dot(p, d)))
    assert ab[0] == pytest.approx([100, 200, 300], abs=1e-3)
    assert ab[1] == pytest.approx(list(np.array([100, 200, 300]) + 2500 * d), abs=1e-3)


def test_te_centroide_e_segmentos_no_proprio_sistema():
    m = _membro([TEE], 1200)
    s = m["secao"]
    assert s["forma"] == "T" and s["A"] == pytest.approx(100 * 10 + 90 * 10)
    aneis = PS.aneis_de_segmentos(m["segs"])
    p = PS.propriedades(aneis)
    assert p["cx"] == pytest.approx(0, abs=1e-3) and p["cy"] == pytest.approx(0, abs=1e-3)
    yc = (1000 * -5 + 900 * -55) / 1900                     # centroide do tê (y local)
    meio = (np.asarray(m["a"]) + np.asarray(m["b"])) / 2
    assert np.linalg.norm(meio - [600, 0, 0]) == pytest.approx(abs(yc), abs=1e-3)
    assert len(m["corte"]) > 40                              # contorno denso para nucleo.leitor_sw.encaixar


def test_cantoneira_e_tubo_redondo():
    assert _membro([CANT], 600)["secao"]["forma"] == "L"
    m = _membro([("C", 0, 0, 30.15), ("C", 0, 0, 26.65)], 900, eixo=(0, 0, 1))
    s = m["secao"]
    assert s["forma"] == "Pipe" and s["D"] == pytest.approx(60.3) and s["t"] == pytest.approx(3.5)
    assert m["comprimento"] == pytest.approx(900)
    assert ["C", 0.0, 0.0, 30.15] in m["segs"]


def test_chapa_vira_prisma_curto_e_barra_chata_nao():
    """Bloco 400×300×12 (empate de faces laterais nas 3 direções): chapa → eixo na espessura. Barra chata
    100×8×2500: comprida → eixo no comprimento."""
    m = _membro([[(0, 0), (300, 0), (300, 12), (0, 12)]], 400)
    assert m["prismatico"] and m["comprimento"] == pytest.approx(12)
    m = _membro([[(0, 0), (100, 0), (100, 8), (0, 8)]], 2500)
    assert m["comprimento"] == pytest.approx(2500) and m["secao"]["forma"] == "R"


def test_membros_tolera_corpo_sem_geometria():
    r = M.membros({5: {"vertices": {}, "arestas": {}, "faces": {}}})
    assert r[5]["prismatico"] is False


def test_arquivo_real():
    if not REAL.exists():
        pytest.skip("arquivo do SOLIDWORKS de exemplo ausente nesta máquina")
    cs = T.corpos(X.nos(X.particao(C.ler_secoes(REAL)["Contents/Config-0-Partition"])))
    ms = list(M.membros(cs).values())
    assert all(m["prismatico"] for m in ms)
    comp = sorted(round(m["comprimento"], 1) for m in ms)
    assert comp == [760.0] * 27 + [1000.0] * 10 + [1500.0]   # = LENGTH × quantidade da lista de corte
    caixa = [m for m in ms if m["secao"]["forma"] == "Box"]
    assert len(caixa) == 1 and caixa[0]["secao"]["largura"] == pytest.approx(38.1)
