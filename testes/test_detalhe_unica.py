"""Folha única do detalhamento (nucleo/detalhe/unica): ortogonais + isométrica + listas na mesma folha quando cabe
(automática no lugar das folhas 1 e 2), senão as folhas separadas; nada se sobrepõe nem cruza o carimbo — núcleo
(interface: test_detalhe_unica_ui)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

from nucleo.detalhe import estado as E, folha as FO, folhas as FL, formatos as F, primitivas as PR  # noqa: E402
from nucleo.detalhe import tabela as T, unica as UN  # noqa: E402
from testes.detalhe_modelos import portico  # noqa: E402


def _caixa(v):
    hw, hh = v.meia
    return F.Ret(v.centro[0] - hw, v.centro[1] - hh, 2 * hw, 2 * hh)


def test_folha_unica_automatica_quando_cabe():
    m = portico()
    d = FO.gerar(m, E.novo(), pref={})
    assert [f.tipo for f in d.folhas] == ["unica", "geral"] and d.padrao == [dict(f) for f in FL.PADRAO_UNICA]
    fo = d.folhas[0]
    assert [v.id for v in fo.vistas] == list(UN.IDS)
    vs = {v.id: v for v in fo.vistas}
    assert vs["u:frontal"].escala <= UN.MAX_ORTO and vs["u:iso"].escala <= UN.MAX_ISO
    assert vs["u:superior"].escala == vs["u:frontal"].escala == vs["u:lateral"].escala
    assert vs["u:superior"].centro[0] == pytest.approx(vs["u:frontal"].centro[0])       # alinhadas (1º diedro)
    assert vs["u:lateral"].centro[1] == pytest.approx(vs["u:frontal"].centro[1])
    assert vs["u:superior"].centro[1] < vs["u:frontal"].centro[1] < vs["u:lateral"].centro[1] + 1e-6
    assert vs["u:frontal"].cotas and vs["u:iso"].baloes and not vs["u:iso"].cotas
    assert all(c["id"].startswith("u:") for v in fo.vistas for c in v.cotas)
    r, car = F.moldura(fo.formato), F.carimbo(fo.formato)
    caixas = [_caixa(v) for v in fo.vistas]
    for k, a in enumerate(caixas):
        assert r.contem(a) and not a.cruza(car)
        assert not any(a.cruza(b) for b in caixas[k + 1:])
        assert not any(a.cruza(b.ret) for b in fo.blocos)
    assert sum(b.fim - b.ini for b in fo.blocos) == len(d.linhas)        # lista inteira na folha
    tab = next(g for g in PR.grupos(d, 0) if g.id == "tabela:0")
    assert any(p[0] == "t" and p[4] == "LISTA DE DETALHAMENTO" for p in tab.prims)
    assert fo.blocos[0].ret.y2 + T.H_TIT <= r.y2 - T.FOLGA + 1e-6            # o título não sai da moldura
    assert fo.campos["escala"] == F.escala_texto(vs["u:frontal"].escala)  # carimbo: a das ortogonais


def test_folhas_separadas_quando_nao_cabe_ou_desligada():
    grande = portico(vaos_x=(20000.0, 20000.0), vao_y=15000.0, altura=12000.0)
    assert [f.tipo for f in FO.gerar(grande, E.novo(), pref={}).folhas] == ["conjunto", "vistas", "geral"]
    est = E.novo()
    est["opcoes"]["unica"] = False
    d = FO.gerar(portico(), est, pref={})
    assert [f.tipo for f in d.folhas] == ["conjunto", "vistas", "geral"] and d.padrao == [dict(f) for f in FL.PADRAO]
    est = E.novo()                                                    # folha única pedida num modelo grande:
    est["folhas"] = [{"id": "f9", "tipo": "unica"}]                   # sai mesmo assim (escala maior)
    fo = FO.gerar(grande, est, pref={}).folhas[0]
    assert fo.tipo == "unica" and len(fo.vistas) == 4 and fo.extras["cabe"] is False


def test_folha_unica_edicoes_valem():
    m = portico()
    est = E.novo()
    est["vistas"]["u:frontal"] = {"pos": [150.0, 200.0], "escala": 75}
    fo = FO.gerar(m, est, pref={}).folhas[0]
    vs = {v.id: v for v in fo.vistas}
    assert vs["u:frontal"].centro == (150.0, 200.0) and vs["u:frontal"].escala == 75
    assert vs["u:superior"].centro[0] == 150.0 and vs["u:superior"].escala == 75     # a filha segue a mãe
