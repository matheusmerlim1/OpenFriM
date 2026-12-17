"""Campos novos de 17/dez nos painéis (modelar uma estrutura real só com as ferramentas): Andaime (pontas, montantes
acima, feixes, linhas internas, travessa do topo, ligar às outras peças) e Mão francesa (várias inclinadas, cabos,
transversais por posição, planta, coluna, guarda-corpo) — campos que só valem em certas opções desabilitados, a
prévia acompanha, ✓ cria, e nenhum texto cortado nos temas claro e escuro."""
import pytest

from nucleo import esboco as S
from nucleo import mao_francesa as MF
from testes.test_andaime_ui import RET, _cliques
from testes.test_chapas import app, j  # noqa: F401


def _abrir_andaime(j, monkeypatch):
    e = S.esboco_do_modelo(j.proj.sap)
    for k in range(4):
        S.nova_linha(e, RET[k], RET[(k + 1) % 4])
    j.ac_andaime.trigger()
    _cliques(j, monkeypatch, [2])
    assert j.esb.clique_trelica(0, 0)
    return e


def test_andaime_campos_novos_mudam_a_previa_e_criam(j, monkeypatch):
    e = _abrir_andaime(j, monkeypatch)
    pfs = j.esb.pfs
    for k in ("ponta", "mont_topo", "n_long", "n_trav", "n_long_topo", "n_trav_topo", "trav_topo", "lig_ext"):
        assert k in pfs.campos, k
    pfs.definir("altura", 2000.0)
    pfs.definir("nivel", 2000.0)
    antes = sum(1 for *_, p in j.esb.segmentos_previa() if p == "diagonal")
    pfs.definir("faces", "grade")
    assert sum(1 for *_, p in j.esb.segmentos_previa() if p == "diagonal") > antes
    pfs.definir("ponta", 200.0)
    pfs.definir("mont_topo", 600.0)
    zs = [q[2] for a, b, p in j.esb.segmentos_previa() if p == "montante" for q in (a, b)]
    assert max(zs) == pytest.approx(2600)
    pfs.definir("n_long_topo", 3)
    pfs.definir("trav_topo", "baixo")
    j.canto._ok()
    t = e["trelicas"][-1]
    assert (t["faces"], t["ponta"], t["mont_topo"], int(t["n_long_topo"]), t["trav_topo"]) == \
        ("grade", 200.0, 600.0, 3, "baixo")
    assert any("x3" in j.proj.sap.barras[f]["secao"] for f in t["barras"])


def test_mao_francesa_cabos_e_guarda_corpo_no_painel(j):
    j.ac_mao.trigger()
    e, cs = j.esb, j.esb.pfs.campos
    for k in ("mf_comp", 2500.0), ("mf_qtd", 2), ("mf_dist", 1000.0):
        e.pfs.definir(*k)
    assert cs["mf_altura"].isEnabled() and not cs["mf_anc_z"].isEnabled() and not cs["mf_gc_alt"].isEnabled()
    e.pfs.definir("mf_suporte", "cabos")
    assert not cs["mf_altura"].isEnabled() and not cs["mf_alturas"].isEnabled() and cs["mf_anc_z"].isEnabled()
    e.pfs.definir("mf_pend_pos", "800; 1900")
    for k, v in (("mf_anc_x", -1200.0), ("mf_anc_z", 4500.0), ("mf_anc_dz", 100.0)):
        e.pfs.definir(k, v)
    n = MF.resumo(e.segmentos_previa())
    assert "diagonal" not in n and n["pendural"] == 4
    assert "cabo(s)" in e.pfs.lb_sel.text()
    e.pfs.definir("mf_transv_pos", "1200; 2300")
    assert not cs["mf_transv"].isEnabled() and not cs["mf_transv_recuo"].isEnabled()
    e.pfs.definir("mf_transv_lado", "ambos")
    e.pfs.definir("mf_gc_h", 1000.0)
    assert cs["mf_gc_alt"].isEnabled() and not cs["mf_n_col"].isEnabled()
    e.pfs.definir("mf_coluna", 1500.0)
    assert cs["mf_n_col"].isEnabled()
    n = MF.resumo(e.segmentos_previa())
    assert n["transversal"] == 2 and n["transv_inf"] == 2 and n["coluna"] == 2 and n["poste"] == 2
    j.canto._ok()
    t = S.esboco_do_modelo(j.proj.sap)["trelicas"][-1]
    assert t["mf_suporte"] == "cabos" and sum(bool(j.proj.sap.barras[f].get("cabo")) for f in t["barras"]) == 4


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_paineis_sem_texto_cortado(j, monkeypatch, tema):
    from PySide6.QtWidgets import QApplication, QLabel
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        for abrir in (lambda: _abrir_andaime(j, monkeypatch), j.ac_mao.trigger):
            abrir()
            QApplication.processEvents()
            pfs = j.esb.pfs
            for lb in pfs.findChildren(QLabel):
                if lb.isVisible() and lb.text():
                    assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
            for w in pfs.campos.values():
                assert w.width() >= min(w.minimumSizeHint().width(), 60) - 1
            assert pfs.minimumSizeHint().width() < 520
    finally:
        j.definir_tema(antes)                                   # o tema fica salvo na configuração: volta
