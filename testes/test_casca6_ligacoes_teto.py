"""Casca-6 (2): no INTELIGENTE automático só as ligações que importam viram casca (nucleo/casca_int_ligacoes).

Galpão de treliças do usuário (2 122 barras, 1 191 ligações, combinação de projeto, 1/3 da RAM):

| modelo                      | tempo   | pico de memória | cascas  | comprimento em casca |
|-----------------------------|---------|-----------------|---------|----------------------|
| Cascas                      | 27,5 s  | 1,9 GB          | 91 064  | 100 %                |
| Inteligente antes (casca-5) | 47,9 s  | 2,1 GB          | 95 771  | 69 % (todas)         |
| Inteligente agora (máx. 20) |  3,3 s  | 0,36 GB         |  4 764  | 1 % (20 de 1 191)    |

As 20 são as de maior razão de tensão na 1ª passada em barras (a ligação da barra mais carregada, U 4 x 1/8 b276
com razão de norma 0,98, entra). Aqui: pórtico em U (8 ligações) e uma treliça densa gerada no teste."""
import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import casca_int_ligacoes as CIL
from nucleo import casca_inteligente as CI
from testes.portico_u_casca5 import portico_u


def _razoes(m):
    import copy
    mb = copy.deepcopy(m)
    CC.definir_modelo(mb, "barras")
    return CI._passada(mb, ["DEAD"])


def test_com_poucas_ligacoes_entram_todas():
    m, n, fs = portico_u()
    CC.definir_modelo(m, "inteligente")
    assert len(CI.ligacoes(m)) == 8 <= CIL.MAX_LIG
    _, nos = CI.previa(m, ["DEAD"])
    assert nos == CI.ligacoes(m)


def test_teto_pega_as_de_maior_razao_e_explica():
    m, n, fs = portico_u()
    CC.definir_modelo(m, "inteligente")
    CIL.definir_maximo(m, 3)
    raz = _razoes(m)
    rj = CIL.razao_juntas(m, raz, CI.ligacoes(m))
    top = set(sorted(rj, key=lambda j: (-rj[j][0], j))[:3])
    barras, nos = CI.previa(m, ["DEAD"])
    assert nos == top
    assert all(rj[j][0] >= max(rj[k][0] for k in set(rj) - top) for j in top)
    mc = CI.modelo_misto(m, ["DEAD"])
    av = next(a for a in mc.avisos_casca if " de 8 ligações em casca" in a)
    assert av.startswith("Inteligente: 3 de 8") and "razão" in av and "barra" in av
    assert any(a.startswith("Inteligente: 3 ligação(ões) em casca") for a in mc.avisos_casca)


def test_zero_sao_todas_e_configuracao():
    m, _, _ = portico_u()
    assert CIL.maximo(m) == CIL.MAX_LIG
    CIL.definir_maximo(m, 0)
    assert CIL.maximo(m) == 0
    assert CIL.escolher(m, {}, set(range(50)))[0] == set(range(50))
    CIL.definir_maximo(m, CIL.MAX_LIG)
    assert CIL.K_MAXLIG not in (m.verificacao or {})                   # padrão não grava
    with pytest.raises(ValueError):
        CIL.definir_maximo(m, -1)


def _trelica(n_vaos=40, vao=1000.0, h=1200.0):
    from nucleo import modelador as MD
    from nucleo.edicao.links_cargas import carga_nodal
    from nucleo.edicao.secoes import secao_parametrica
    m = MD.novo_modelo()
    m.secoes["T"] = secao_parametrica("T", "Pipe", "A36", 60.3, tw=3.91)
    b = [MD.adicionar_no(m, k * vao, 0, 0) for k in range(n_vaos + 1)]
    c = [MD.adicionar_no(m, k * vao, 0, h) for k in range(n_vaos + 1)]
    for k in range(n_vaos):
        MD.adicionar_barra(m, b[k], b[k + 1], "T")
        MD.adicionar_barra(m, c[k], c[k + 1], "T")
        MD.adicionar_barra(m, b[k], c[k + 1] if k < n_vaos / 2 else c[k], "T")
        MD.adicionar_barra(m, b[k + 1] if k < n_vaos / 2 else b[k], c[k + 1] if k < n_vaos / 2 else c[k + 1], "T")
    MD.adicionar_barra(m, b[0], c[0], "T")
    MD.definir_apoio(m, b[0], (True, True, True, True, False, False))
    MD.definir_apoio(m, b[-1], (False, True, True, True, False, False))
    m.padroes["DEAD"].peso_proprio = 0.0
    for j in c[1:-1]:
        carga_nodal(m, "DEAD", j, [0, 0, -2000.0, 0, 0, 0])
    return m


def test_trelica_densa_fica_barata():
    """Treliça de 40 vãos (~80 ligações): o automático põe em casca só 20 e um pedaço pequeno do comprimento."""
    m = _trelica()
    CC.definir_modelo(m, "inteligente")
    lig = CI.ligacoes(m)
    assert len(lig) > 60
    tr, _, _, ligs, av = CI._plano_auto(m, ["DEAD"], CI.LIMITE)
    assert len(ligs) == CIL.MAX_LIG and av
    comp = sum(b - a for f, v in tr.items() for a, b in CI._juntar(v, CI._L(m, f)))
    tot = sum(CI._L(m, f) for f in m.barras)
    assert comp / tot < 0.25
    raz = _razoes(m)
    rj = CIL.razao_juntas(m, raz, lig)
    assert min(rj[j][0] for j in ligs) >= max(rj[j][0] for j in lig - ligs) - 1e-12
    xs = [float(m.juntas[j][0]) for j in ligs]                # banzos mais carregados: no meio do vão (M máximo)
    assert np.mean([abs(x - 20000) for x in xs]) < 8000
