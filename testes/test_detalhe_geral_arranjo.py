"""Prancha geral em papel pequeno com muitos perfis (nucleo/detalhe/arranjo_geral): no A4 deitado a lateral ficava
numa coluna estreita por cima da tabela de quantidades e a isométrica saía 1:1000 — agora o arranjo muda (linha,
pilha, largo, faixas) até nada se cruzar; sem formato escolhido, o formato sobe (A3 → A2 → A1)."""
import pytest

from nucleo.detalhe import arranjo_geral as AR, estado as E, folha, formatos as F, geral as GE
from nucleo.edicao.secoes import secao_parametrica
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")


def _m(n_secoes):
    m = portico(vaos_x=(1500.0,) * 10)
    for k, f in enumerate(list(m.barras)[:n_secoes]):
        nome = f"I{100 + 5 * k}"
        m.secoes[nome] = secao_parametrica(nome, "I", "A36", 100 + 5 * k, 100, 8, 5)
        m.barras[f]["secao"] = nome
    return m


def _geral(m, fmt=None):
    est = E.novo()
    if fmt:
        est["formato"] = fmt
    return next(f for f in folha.gerar(m, est, {}).folhas if f.tipo == "geral")


def _sem_cruzar(fo):
    r, c, tab = F.moldura(fo.formato), F.carimbo(fo.formato), fo.extras["tabela"]
    cx = [AR.caixa(v) for v in fo.vistas]
    assert len(cx) == 4 and AR.cruzamento(fo) <= AR.TOL
    for i, a in enumerate(cx):
        assert r.contem(a, 0.5) and not a.cruza(c, -0.5) and not a.cruza(tab, -0.5)
        assert not any(a.cruza(b, -0.5) for b in cx[i + 1:])


@pytest.mark.parametrize("n", [5, 40])
def test_a4_deitado_nada_se_cruza(n):
    fo = _geral(_m(n), "A4")
    assert fo.formato == "A4" and fo.extras["arranjo"] != "coluna"
    _sem_cruzar(fo)


def test_a3_continua_no_arranjo_de_sempre():
    fo = _geral(portico(vaos_x=(2000.0,)), "A3")    # cabe a 1:100 ou maior: o arranjo de sempre
    assert fo.extras["arranjo"] == "coluna"
    _sem_cruzar(fo)


def test_formato_automatico_sobe_e_nao_cruza():
    fo = _geral(_m(40))
    assert fo.formato in GE.FORMATOS_AUTO
    _sem_cruzar(fo)
    assert max(v.escala for v in fo.vistas) <= GE.ESC_MAX_AUTO


def test_arranjos_tem_as_4_vistas_e_a_tabela_acima_do_carimbo():
    m = _m(40)
    geos, lista = folha._do_modelo(m, {})
    for fmt in ("A4", "A3", "A3R"):
        for a in AR.ARRANJOS:
            fo = folha.Folha(0, fmt, "geral", id="f3")
            if not GE.compor(fo, m, geos, lista, None, a):
                assert a in ("coluna", "pilha") and F.retrato(fmt)
                continue
            assert [v.id for v in fo.vistas] == list(GE.IDS) and fo.extras["arranjo"] == a
            tab, c = fo.extras["tabela"], F.carimbo(fmt)
            assert tab.y >= c.y2 and not tab.cruza(c) and F.moldura(fmt).contem(tab)


def test_fila_divide_na_mesma_escala():
    m = _m(5)
    geos, _l = folha._do_modelo(m, {})
    cel = F.Ret(0, 0, 400, 100)
    its = [(geos["superior"], GE.PAD_SUP), (geos["lateral"], GE.PAD_ELEV), (geos["iso"], GE.PAD_ISO)]
    rs = GE._fila(cel, its)
    assert len(rs) == 3 and sum(r.w for r in rs) == pytest.approx(400) and rs[0].x == 0
    assert all(r.h == 100 for r in rs) and rs[1].x == pytest.approx(rs[0].x2)
    rv = GE._fila(F.Ret(0, 0, 100, 400), its, vertical=True)
    assert sum(r.h for r in rv) == pytest.approx(400) and rv[0].y2 == pytest.approx(400)
