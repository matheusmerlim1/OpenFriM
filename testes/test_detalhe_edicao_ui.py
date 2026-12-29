"""Detalhamento (interface) como o desenho do SOLIDWORKS: abas de folha embaixo ("+" = nova, renomear, duplicar,
apagar, arrastar para reordenar, propriedades A0–A4/retrato/escala), árvore Folhas → Vistas → anotações, menu do
clique direito, Inserir vista, Vista projetada (alinhada: só anda na direção livre), Ocultar barras, Cota
inteligente (horizontal/vertical/alinhada pelo lugar do clique, EL, ângulo, cadeia), propriedades da cota, Delete e
desfazer — e tudo salvo no projeto."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np  # noqa: E402
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import QPointF  # noqa: E402

from interface.detalhe import acoes, acoes_folhas as AF, menus  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")    # folha única: test_detalhe_unica

app, j = _U.app, _U.j                                       # fixtures


def _acao(m, texto):
    for a in m.actions():
        if a.text() == texto:
            return a
        if a.menu():
            r = _acao(a.menu(), texto)
            if r is not None:
                return r
    return None


def _no_papel(ed, vid, m, n):
    """(x, y) no papel do nó n na vista vid da folha atual."""
    from nucleo.detalhe import projecao as P
    v = next(v for v in ed.des.folhas[ed.k].vistas if v.id == vid)
    lx, ly = v.local(*P.ponto_vista(v.nome, m.juntas[n]))
    return v.centro[0] + lx, v.centro[1] + ly


def _no(m, x, y, z):
    return next(n for n, p in m.juntas.items() if np.allclose(p, (x, y, z)))


def test_abas_de_folha_mais_renomear_duplicar_apagar_reordenar(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    ed.menu_sem_exec = True
    assert ed.abas.tabText(ed.abas.count() - 1) == "+"
    ed.abas.setCurrentIndex(ed.abas.count() - 1)                # aba "+": nova folha em branco
    assert len(ed.des.folhas) == 4 and ed.k == 3 and ed.des.folhas[3].tipo == "branca"
    ed.pedir_texto = lambda *a: "DETALHES"
    _acao(menus.menu_folha(ed, 3), "Renomear folha").trigger()
    assert ed.abas.tabText(3) == "DETALHES"
    _acao(menus.menu_folha(ed, 1), "Duplicar folha").trigger()  # cópia da folha de vistas, logo depois dela
    assert [f.tipo for f in ed.des.folhas] == ["conjunto", "vistas", "branca", "geral", "branca"] and ed.k == 2
    assert [v.nome for v in ed.des.folhas[2].vistas] == ["frontal", "superior", "lateral"]
    ed._moveu_aba(4, 0)                                         # arrastar a aba DETALHES para o começo
    assert ed.des.folhas[0].nome == "DETALHES"
    _acao(menus.menu_folha(ed, 0), "Apagar folha").trigger()
    assert len(ed.des.folhas) == 4
    ed.pedir_form = lambda t, v: {"tamanho": "A2", "retrato": True, "escala": "1:20", "nome": ""}
    _acao(menus.menu_folha(ed, 0), "Propriedades da folha").trigger()
    fo = ed.des.folhas[0]
    assert fo.formato == "A2R" and fo.escala == 20 and fo.vistas[0].escala == 20
    while ed.pilha.canUndo():
        ed.desfazer()
    assert [f.tipo for f in ed.des.folhas] == ["conjunto", "vistas", "geral"]


def test_arvore_e_menu_do_clique_direito(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    ed.menu_sem_exec = True
    raiz = ed.arvore.topLevelItem(1)
    assert ed.arvore.topLevelItemCount() == 3 and raiz.childCount() == 3
    ed.arvore._clicou(raiz.child(0))                            # vista frontal na árvore → folha 2, selecionada
    assert ed.k == 1 and [it.g.id for it in ed.selecionados()] == ["vista:frontal"]
    m = menus.menu_cena(ed, None, None)
    for t in ("Propriedades da vista", "Vista projetada", "Cota inteligente", "Ocultar barras", "Apagar vista"):
        assert _acao(m, t) is not None, t
    _acao(m, "Apagar vista").trigger()
    assert "vista:frontal" not in ed.cena.itens
    acoes.mostrar_ocultos(ed)
    assert "vista:frontal" in ed.cena.itens
    ed.cena.clearSelection()
    m = menus.menu_cena(ed, None, QPointF(200, 150))
    _acao(m, "Vista isométrica").trigger()                      # Inserir vista › isométrica, onde clicou
    v = ed.des.folhas[1].vistas[-1]
    assert v.nome == "iso" and v.centro == pytest.approx((200, 297 - 150))
    assert any(it.text(0).startswith("Vista isométrica") or "ISOM" in it.text(0).upper()
               for it in [ed.arvore.topLevelItem(1).child(k) for k in range(ed.arvore.topLevelItem(1).childCount())])


def test_vista_projetada_alinhada_e_ocultar_barras(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    m = ed.m
    AF.nova_folha(ed)
    ed.ferramentas.ativar("vista:frontal")
    ed.ferramentas.clique_papel(120, 200)
    fr = ed.des.folhas[3].vistas[0]
    ed.ferramentas.ativar("projetada")
    ed.ferramentas.clique_papel(*fr.centro)                      # a vista-mãe
    ed.ferramentas.clique_papel(fr.centro[0] + 5, 70)            # abaixo: superior (1º diedro)
    vs = ed.des.folhas[3].vistas
    assert [v.nome for v in vs] == ["frontal", "superior"] and vs[1].centro[0] == fr.centro[0]
    it = ed.cena.itens["vista:" + vs[1].id]
    x0 = it.pos().x()
    it.setPos(QPointF(x0 + 40, it.pos().y() - 10))              # arrastar de lado: a vista alinhada não sai do eixo
    assert it.pos().x() == x0
    diag = next(f for f, b in m.barras.items() if b["secao"] == "T60" and m.juntas[b["i"]][1] == 0)
    p = (np.asarray(m.juntas[m.barras[diag]["i"]]) + np.asarray(m.juntas[m.barras[diag]["j"]])) / 2
    from nucleo.detalhe import projecao as P
    v = ed.des.folhas[3].vistas[0]
    lx, ly = v.local(*P.ponto_vista("frontal", p))
    ed.ferramentas.ativar("ocultar_barras", v.id)
    ed.ferramentas.clique_papel(v.centro[0] + lx, v.centro[1] + ly)
    assert diag in ed.estado["vistas"][v.id]["ocultas"]
    assert diag not in ed.des.folhas[3].vistas[0].geo.barras


def test_cota_inteligente_na_folha(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    m = ed.m
    ed.mostrar_folha(1)
    a, b, t = _no(m, 0, 0, 0), _no(m, 4000, 0, 3000), _no(m, 0, 0, 3000)
    pa, pb, pt = (_no_papel(ed, "frontal", m, n) for n in (a, b, t))
    F = ed.ferramentas
    F.ativar("cota")
    F.clique_papel(*pa)
    F.clique_papel(*pb)
    F.clique_papel((pa[0] + pb[0]) / 2, pa[1] - 15)               # abaixo do vão: horizontal
    F.clique_papel(*pa)
    F.clique_papel(*pb)
    F.clique_papel(pb[0] + 15, (pa[1] + pb[1]) / 2)               # ao lado: vertical
    F.clique_papel(*pb)
    F.clique_papel(*pb)                                           # o mesmo nó 2×: elevação
    F.ativar("cota_ang")
    for p in (pa, pt, pb):
        F.clique_papel(*p)
    F.clique_papel(pa[0] + 5, pa[1] + 12)
    F.ativar("cadeia")
    pc = _no_papel(ed, "frontal", m, _no(m, 7000, 0, 3000))
    for p in (pt, pb, pc):
        F.clique_papel(*p)
    F.clique_papel(pb[0], pb[1] + 25)                             # longe dos nós: onde a cadeia fica
    cs = [c for c in ed.estado["cotas_usuario"]]
    assert [(c["tipo"], c.get("modo"), c.get("serie")) for c in cs] == [
        ("lin", "h", None), ("lin", "v", None), ("el", "a", None), ("ang", "a", None), ("lin", "h", "cadeia")]
    txt = {g.id: it.dados["texto"] for g, it in ((it.g, it) for it in ed.cena.itens.values()) if g.id.startswith(
        "cota:u:")}
    assert txt["cota:u:c1:0"] == "4000" and txt["cota:u:c2:0"] == "3000" and txt["cota:u:c3"] == "EL +3000"
    assert txt["cota:u:c4"] == "53.1°" and [txt[f"cota:u:c5:{k}"] for k in range(2)] == ["4000", "3000"]
    it = ed.cena.itens["cota:u:c1:0"]
    it._ini_dados = dict(it.dados)
    it.arrastar_cota(0.0, -6.0)                                   # arrastar a cota para baixo
    ed.soltou(it)
    assert ed.estado["cotas_usuario"][0]["lado"] == pytest.approx(it._ini_dados["lado"] - 6)
    ed.pedir_form = lambda t, v: {"prefixo": "2x ", "tol": "±1"}
    ed.duplo(ed.cena.itens["cota:u:c1:0"])                        # duplo clique: propriedades da cota
    assert ed.cena.itens["cota:u:c1:0"].dados["texto"] == "2x 4000 ±1"
    ed.cena.clearSelection()
    ed.cena.itens["cota:u:c2:0"].setSelected(True)
    from PySide6.QtCore import Qt
    ed._tecla(Qt.Key_Delete)
    assert "cota:u:c2:0" not in ed.cena.itens
    ed.desfazer()
    assert "cota:u:c2:0" in ed.cena.itens
    from nucleo.detalhe import estado as E
    assert E.linhas_s2k(m) and len(E.do_modelo(m)["cotas_usuario"]) == 5


def test_esc_cancela_ferramenta(j, tmp_path):
    from PySide6.QtCore import Qt
    ed = _U._abrir(j, tmp_path)
    ed.ferramentas.ativar("cota")
    assert ed.vista.ferramenta == "cota"
    ed._tecla(Qt.Key_Escape)
    assert ed.ferramentas.ativa is None and ed.vista.ferramenta is None


def test_autobalao_na_vista_e_pdf_sem_assinatura(j, tmp_path):
    from interface.detalhe import aba as A
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(1)
    n = AF.autobalao(ed, "frontal")
    bs = [b for b in ed.estado["baloes_usuario"] if b["vista"] == "frontal"]
    assert n == len(bs) > 0 and AF.autobalao(ed, "frontal") == 0          # 2ª vez: nada repetido
    nums = {it.dados["numero"] for k, it in ed.cena.itens.items() if k.startswith("balao:u:")}
    assert nums and None not in nums and nums <= {it.numero for it in ed.des.lista.itens}   # erros-44: aparecem
    r = A.exportar_pdf(j, str(tmp_path / "s.pdf"), pedir_senha=lambda: None)
    assert os.path.getsize(r) > 1000
