"""Direção da isométrica por modelo (nucleo/detalhe/projecao.melhor_iso): escada inclinada que fica de topo na iso
padrão (1, −1, 1) passa para outra das 4 do SOLIDWORKS com área projetada bem maior; modelos comuns ficam na padrão."""
import numpy as np

from nucleo.detalhe import estado as E, folha as FO, projecao as P
from testes.detalhe_modelos import portico
from testes.detalhe_modelos_tipicos import cesto, escada


def _area(g3d, d):
    r, u = P._base_dir(d)
    return P._area_casco(np.concatenate([g3d.xi, g3d.xj]) @ np.stack([r, u], axis=1))


def test_escada_nao_fica_de_topo():
    g = P.geo3d(escada())
    assert _area(g, P.ISO_SW[0]) < 0.2 * max(_area(g, d) for d in P.ISO_SW)       # a padrão: quase uma linha
    d = P.melhor_iso(g)
    assert d != P.ISO_SW[0] and _area(g, d) >= 0.98 * max(_area(g, d2) for d2 in P.ISO_SW)
    assert d == (-1.0, -1.0, 1.0)                                                 # empate: a 1ª na ordem do SW


def test_modelos_comuns_na_padrao():
    for m in (portico(), cesto()):
        assert P.melhor_iso(P.geo3d(m)) == P.ISO_SW[0]


def test_folha_usa_a_direcao_escolhida():
    try:
        d = FO.gerar(escada(), E.novo(), pref={})
        iso = next(v for fo in d.folhas for v in fo.vistas if v.nome == "iso")
        assert iso.geo.largura > 0 and iso.geo.altura > 0.3 * iso.geo.largura          # não vira uma linha
        assert P.iso_atual() == (-1.0, -1.0, 1.0)
        FO.gerar(portico(), E.novo(), pref={})
        assert P.iso_atual() == P.ISO_SW[0]                                            # outro modelo: volta
    finally:
        P.usar_iso(P.ISO_SW[0])
