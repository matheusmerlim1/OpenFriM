"""Topologia por corpo (nucleo.sldprt.topologia): vértices em mm, pontas das arestas pelas semiarestas, laços das
faces e amostragem de arcos — sobre prismas sintéticos e, se existir, um arquivo real."""
from pathlib import Path

import numpy as np
import pytest

from nucleo.sldprt import container as C
from nucleo.sldprt import parasolid as X
from nucleo.sldprt import sintetico as S
from nucleo.sldprt import topologia as T

REAL = Path(r"C:\SolidworksDB\Weldment Profiles\Fiber\F0257-01.SLDPRT")


def _corpos(xt):
    return T.corpos(X.nos(xt))


def test_prisma_um_corpo_com_pontas_das_arestas():
    cs = _corpos(S.xt_prisma([[(0, 0), (100, 0), (100, 50), (0, 50)]], 1000, corpo=7))
    assert list(cs) == [7]
    c = cs[7]
    assert len(c["vertices"]) == 8 and len(c["arestas"]) == 12 and len(c["faces"]) == 6
    comp = sorted(round(float(np.linalg.norm(a["b"] - a["a"])), 6) for a in c["arestas"].values())
    assert comp == [50] * 4 + [100] * 4 + [1000] * 4
    # cada laço fecha: 4 semiarestas nas faces laterais e nas tampas
    assert sorted(len(lc) for f in c["faces"].values() for lc in f["lacos"]) == [4] * 6


def test_dois_corpos_separados():
    xt = S.CABECALHO + S.xt_prisma([[(0, 0), (10, 0), (10, 10), (0, 10)]], 100, corpo=3)[len(S.CABECALHO):] + \
        S.xt_prisma([[(0, 0), (10, 0), (10, 10), (0, 10)]], 200, origem=(0, 500, 0), corpo=900,
                    base_indice=3000)[len(S.CABECALHO):]
    cs = _corpos(xt)
    assert sorted(cs) == [3, 900]
    mn, mx = T.caixa(cs[900])
    assert mn == pytest.approx([0, 500, -10]) and mx == pytest.approx([200, 510, 0])


def test_circulo_completo_e_arco():
    cs = _corpos(S.xt_prisma([("C", 0, 0, 30)], 100))
    c = next(iter(cs.values()))
    aneis = [a for a in c["arestas"].values() if a["a"] is None]
    assert len(aneis) == 2
    pts = T.pontos_da_aresta(aneis[0], 10.0)
    r = np.linalg.norm(pts - aneis[0]["curva"]["centro"], axis=1)
    assert r == pytest.approx(np.full(len(pts), 30.0)) and len(pts) == 37
    arco = dict(aneis[0], a=pts[0], b=pts[9])               # 90° anti-horário em torno da normal
    q = T.pontos_da_aresta(arco, 10.0)
    assert len(q) == 10 and q[-1] == pytest.approx(pts[9])


def test_arquivo_real():
    if not REAL.exists():
        pytest.skip("arquivo do SOLIDWORKS de exemplo ausente nesta máquina")
    cs = T.corpos(X.nos(X.particao(C.ler_secoes(REAL)["Contents/Config-0-Partition"])))
    assert len(cs) == 38
    assert all(c["faces"] and c["arestas"] for c in cs.values())
