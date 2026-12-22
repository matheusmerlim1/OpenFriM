"""Guarda-corpo na interface (pedido de 22/dez): botão com ícone e balão na aba 3, escolher a linha (clique nas linhas
do esboço, em nós/barras ou pontos digitados — a linha nova vira linha do esboço), prévia e texto que acompanham,
✓ cria com os perfis escolhidos, "só como peso" sem barras, Recarregar sem mexer na câmera, editar pela árvore,
Ctrl+Z, cota no foco da altura e nenhum texto do painel cortado nos temas claro e escuro."""
import os

import numpy as np
import pytest

from interface import cota_campo as CC
from nucleo import esboco as S
from nucleo import guarda_corpo as GC
from testes.test_andaime_ui import _cliques
from testes.test_chapas import app, j  # noqa: F401

L_ = [(0, 0, 0), (5000, 0, 0), (5000, 3000, 0)]
ABA = "3 Treliça e pau de carga"
PRINTS = os.environ.get("OPENFRIM_PRINTS", "")


def _linha(j, P=L_):
    e = S.esboco_do_modelo(j.proj.sap)
    return [S.nova_linha(e, P[k], P[k + 1])["id"] for k in range(len(P) - 1)]


def _ok(j):
    j.canto._ok()
    return S.esboco_do_modelo(j.proj.sap)["trelicas"][-1]


def _aberto(j, monkeypatch, P=L_):  # noqa: F811
    ids = _linha(j, P)
    j.ac_guardacorpo.trigger()
    _cliques(j, monkeypatch, list(range(len(ids))))
    for _ in ids:
        assert j.esb.clique_trelica(0, 0)
    return ids


def test_botao_na_aba_icone_e_balao(j):  # noqa: F811
    from interface import dica_animada as DA
    from interface.icones import icone
    pg = j.cm.paginas[ABA]
    assert pg.botoes["Guarda-corpo"] is not None and "Guarda-corpo" in j.ac_guardacorpo.text()
    assert "postes" in j.ac_guardacorpo.toolTip() and "só como peso" in j.ac_guardacorpo.toolTip()
    assert DA.chave_de(pg.botoes["Guarda-corpo"]) == "guarda_corpo"
    img, outra = (icone(n).pixmap(32, 32).toImage() for n in ("guarda_corpo", "plataforma"))
    assert not img.isNull() and img != outra
    assert np.count_nonzero([img.pixelColor(x, y).alpha() for x in range(32) for y in range(32)]) > 60
    from interface.estudo_pm.arvore_features import nome_icone
    assert nome_icone(GC.TIPO) == "guarda_corpo"


def test_escolher_linhas_previa_perfis_e_criar(j, monkeypatch):  # noqa: F811
    m = j.proj.sap
    j.ac_guardacorpo.trigger()
    e = j.esb
    assert e.ferr_solda == GC.TIPO and "Clique nas linhas" in e.pfs.lb_sel.text()
    ids = _linha(j)
    _cliques(j, monkeypatch, [0, 1])
    e.clique_trelica(0, 0)
    e.clique_trelica(0, 0)
    assert "2 linha(s)" in e.pfs.lb_sel.text() and "8,00 m de linha" in e.pfs.lb_sel.text()
    assert "6 postes" in e.pfs.lb_sel.text() and "kg/m" in e.pfs.lb_sel.text()
    e.pfs.definir("gc_h", 1200.0)
    assert max(max(a[2], b[2]) for a, b, _ in e.segmentos_previa()) == pytest.approx(1200.0)
    e.pfs.definir("gc_vao", 1500.0)
    assert GC.resumo(e.segmentos_previa())["poste"] == 4 + 1 + 2   # 5000/1500 → 4 vãos; 3000/1500 → 2
    e.pfs.definir("gc_trav", "0")
    assert not e.pfs.campos["p_travessao"].isEnabled() and "travessao" not in GC.resumo(e.segmentos_previa())
    e.pfs.definir("gc_trav", "")
    assert not e.pfs.campos["p_rodape"].isEnabled()
    e.pfs.definir("gc_rodape", 150.0)
    assert e.pfs.campos["p_rodape"].isEnabled()
    e.pfs.definir("p_poste", "Pipe50STD")
    j.desenhar()
    assert "trelica_previa" in j.vista.renderer.actors and not m.barras
    t = _ok(j)
    assert t["tipo"] == GC.TIPO and t["linhas"] == ids and t["gc_h"] == 1200.0 and "gc_pontos" not in t
    secs = {m.barras[f]["secao"] for f in t["barras"]}
    assert "Pipe50STD" in secs and "Pipe40STD" in secs and len(secs) == 4
    j.desfazer()
    assert not S.esboco_do_modelo(j.proj.sap)["trelicas"] and not j.proj.sap.barras


def test_criar_a_linha_por_pontos_e_por_cliques_em_nos(j, monkeypatch):  # noqa: F811
    from nucleo import modelador as M
    from nucleo import trelica_perfis as TP
    m = j.proj.sap
    j.ac_guardacorpo.trigger()
    e = j.esb
    e.pfs.definir("gc_pontos", "0; 0; 0 / 4000; 0; 0 / 4000; 2000; 0")
    assert "linha nova de 3 pontos" in e.pfs.lb_sel.text() and e.segmentos_previa()
    e.pfs.definir("gc_pontos", "0; 0")
    assert "c62828" in e.pfs.campos["gc_pontos"].styleSheet()       # não é ponto: vermelho, fica o de antes
    e.pfs.definir("gc_pontos", "0; 0; 0 / 4000; 0; 0 / 4000; 2000; 0")
    t = _ok(j)
    ls = {ln["id"]: ln for ln in S.esboco_do_modelo(m)["linhas"]}
    assert len(t["linhas"]) == 2 and all(i in ls for i in t["linhas"])
    assert np.allclose(ls[t["linhas"][1]]["b"], (4000, 2000, 0))
    # clique em nós/barras do modelo: uma viga (barra = as duas pontas) e depois um nó
    M.importar_linhas(m, [((0, 5000, 0), (3000, 5000, 0)), ((3000, 5000, 0), (3000, 5000, 3000))],
                      TP.secao(m, "Pipe100STD"))
    viga = next(f for f, b in m.barras.items() if m.juntas[b["j"]][0] == 3000 and m.juntas[b["j"]][2] == 0)
    no = next(n for n, c in m.juntas.items() if tuple(c) == (3000.0, 5000.0, 3000.0))
    j.ac_guardacorpo.trigger()
    _cliques(j, monkeypatch, [], [None, viga])
    assert j.esb.clique_trelica(0, 0)
    _cliques(j, monkeypatch, [], [no])
    assert j.esb.clique_trelica(0, 0)
    assert len(j.esb._fs["pontos"]) == 3 and "/" in j.esb.pfs.valores()["gc_pontos"]


def test_so_peso_na_interface(j, monkeypatch):  # noqa: F811
    from nucleo import modelador as M
    from nucleo import trelica_perfis as TP
    m = j.proj.sap
    M.importar_linhas(m, [((0, 0, 0), (5000, 0, 0))], TP.secao(m, "Pipe100STD"))
    n0 = len(m.barras)
    _aberto(j, monkeypatch, [(0, 0, 0), (5000, 0, 0)])
    j.esb.pfs.definir("gc_analise", "peso")
    assert not j.esb.pfs.campos["rotuladas"].isEnabled() and not j.esb.pfs.campos["apoio"].isEnabled()
    assert "Só peso" in j.esb.pfs.lb_sel.text()
    j.desenhar()
    assert "trelica_previa" in j.vista.renderer.actors              # a prévia mostra o guarda-corpo mesmo assim
    t = _ok(j)
    assert t["barras"] == [] and len(m.barras) == n0 and m.padroes["DEAD"].barras
    assert sum(q * (b - a) for c in m.padroes["DEAD"].barras for a, b, q, _ in c.trechos) == \
        pytest.approx(t["gc_w"] * 5000.0)


def test_recarregar_camera_arvore_e_ctrl_z(j, monkeypatch):  # noqa: F811
    m = j.proj.sap
    _aberto(j, monkeypatch)
    j.desenhar()
    assert j.esb.recarregar()
    cam = [(6000.0, -9000.0, 4000.0), (2500.0, 1500.0, 500.0), (0.0, 0.0, 1.0)]
    j.vista.camera_position = cam
    j.esb.pfs.definir("gc_h", 2000.0)
    assert j.esb.recarregar()
    assert np.allclose(np.array([list(v) for v in j.vista.camera_position], float), cam)
    assert max(c[2] for c in m.juntas.values()) == pytest.approx(2000.0)
    j.canto._ok()
    its = [it for it in j.arvore._todos() if it.data(0, 0x0100) == ("trelica", "Guarda-corpo-1")]
    assert len(its) == 1
    j.esb.ferr_solda = None
    j.arvore._duplo(its[0], 0)                                     # duplo clique: abre o PropertyManager
    assert j.esb.ferr_solda == GC.TIPO and j.esb._fs["editar"] == "Guarda-corpo-1"
    assert j.esb.pfs.valores()["gc_h"] == 2000.0 and "Editando" in j.esb.pfs.lb_sel.text()
    j.esb.pfs.definir("gc_h", 900.0)
    j.esb.aplicar_solda()
    assert max(c[2] for c in m.juntas.values()) == pytest.approx(900.0)
    j.desfazer()                                                    # Ctrl+Z: volta a 2000
    assert max(c[2] for c in j.proj.sap.juntas.values()) == pytest.approx(2000.0)


def test_cota_no_foco_da_altura_e_do_vao(app, j, monkeypatch):  # noqa: F811
    _aberto(j, monkeypatch)
    j.desenhar()
    cam = j.vista.camera_position
    G = CC.gerente()
    G.foco(None, j.esb.pfs.campos["gc_h"])
    app.processEvents()
    assert G.geo["p2"] - G.geo["p1"] == pytest.approx([0, 0, 1100.0]) and G.geo["texto"] == "1100"
    j.esb.pfs.definir("gc_h", 1250.0)
    app.processEvents()
    assert G.geo["p2"][2] == pytest.approx(1250.0)
    G.foco(None, j.esb.pfs.campos["gc_vao"])
    assert float(np.linalg.norm(G.geo["p2"] - G.geo["p1"])) == pytest.approx(5000 / 3) and "≈" in G.geo["texto"]
    G.foco(None, j.esb.pfs.campos["gc_trav"])
    assert G.geo["p2"][2] == pytest.approx(625.0)
    G.foco(None, j.esb.pfs.campos["gc_analise"])                    # sem cota: some
    assert G.campo is None
    assert j.vista.camera_position == cam and not j.proj.sap.barras


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_nenhum_texto_do_painel_cortado(j, monkeypatch, tema):  # noqa: F811
    from PySide6.QtWidgets import QApplication, QLabel
    j.resize(1366, 768)
    j.show()
    j.definir_tema(tema)
    try:
        _aberto(j, monkeypatch)
        QApplication.processEvents()
        pfs = j.esb.pfs
        for lb in pfs.findChildren(QLabel):
            if lb.isVisible() and lb.text():
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
        for w in pfs.campos.values():
            assert w.width() >= min(w.minimumSizeHint().width(), 60) - 1
        from interface.dicas_campos_textos import dica
        for lb in pfs.findChildren(QLabel):
            if lb.isVisible() and lb.text() and getattr(lb, "_ofm_dica", None) is lb:
                assert dica(lb.text()) is not None, lb.text()
        if PRINTS:
            j.desenhar()
            QApplication.processEvents()
            j.grab().save(os.path.join(PRINTS, f"guarda_corpo_{tema}.png"))
    finally:
        j.definir_tema("claro")


def test_todo_rotulo_tem_dica_e_traducao(j):  # noqa: F811
    from interface.dicas_campos_textos import dica
    from nucleo import idioma as I
    from testes.test_dica_campos import _rotulos
    j.esb.iniciar_solda(GC.TIPO)
    rs = _rotulos(j.esb.pfs)
    assert len(rs) == len(j.esb.pfs.campos)
    tr = {c: I._ler(c) for c in ("en", "es")}
    for lb, _campo in rs:
        assert dica(lb.text()) is not None, lb.text()
        assert tr["en"].t(lb.text()) != lb.text() or lb.text() == "Material", lb.text()   # igual em inglês
        assert tr["es"].t(lb.text()) != lb.text() or lb.text() in ("Material", "Postes — perfil"), lb.text()


def test_ajustes_viga_emendada_ctrl_z_escada_e_vertical(j, monkeypatch):  # noqa: F811
    """22/dez: passar para "só como peso" emenda a viga partida nos postes (Ctrl+Z volta a partida); o log conta a
    carga concentrada do trecho sem barra; linha inclinada avisa no painel; linha vertical: erro claro, nada criado."""
    from nucleo import modelador as M
    from nucleo import trelica_perfis as TP
    m = j.proj.sap
    M.importar_linhas(m, [((0, 0, 0), (3000, 0, 0))], TP.secao(m, "Pipe100STD"))
    _aberto(j, monkeypatch, [(0, 0, 0), (6000, 0, 0)])
    t = _ok(j)
    assert len([f for f in m.barras if f not in t["barras"]]) == 2           # viga partida no poste de 2000
    msgs = []
    monkeypatch.setattr(j, "log", msgs.append)
    its = [it for it in j.arvore._todos() if it.data(0, 0x0100) == ("trelica", t["nome"])]
    j.esb.ferr_solda = None
    j.arvore._duplo(its[0], 0)                                               # abre para editar
    j.esb.pfs.definir("gc_analise", "peso")
    assert "trecho sem barra" in j.esb.pfs.lb_sel.text()
    j.esb.aplicar_solda()
    assert len(j.proj.sap.barras) == 1 and "concentrados em 1 ponto" in msgs[-1] and "sem barra" in msgs[-1]
    j.desfazer()                                                              # Ctrl+Z: estrutura e viga partida
    m = j.proj.sap
    t = S.esboco_do_modelo(m)["trelicas"][-1]
    assert t["gc_analise"] == "barras" and len([f for f in m.barras if f not in t["barras"]]) == 2
    j.ac_guardacorpo.trigger()
    j.esb.pfs.definir("gc_pontos", "0; 5000; 0 / 3000; 5000; 3000")
    assert "inclinada (até 45°)" in j.esb.pfs.lb_sel.text() and j.esb.segmentos_previa()
    j.esb.pfs.definir("gc_pontos", "0; 9000; 0 / 0; 9000; 3000")
    assert "vertical" in j.esb.pfs.lb_sel.text() and not j.esb.segmentos_previa()
    n = len(S.esboco_do_modelo(m)["trelicas"])
    j.canto._ok()
    assert len(S.esboco_do_modelo(j.proj.sap)["trelicas"]) == n and "escada" in msgs[-1]
