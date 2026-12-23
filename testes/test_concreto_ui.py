"""Aba 4 Concreto (22/dez): botões, diálogos de Pilar/Viga (desenho animado, camadas, clique põe/tira barra, avisos,
atribuição às barras), Material, Norma, Laje e Verificar lajes; sólido 3D da seção de concreto; dicas dos campos e a
chave de animações. Animações terminam na hora (animacao_cfg.instantaneo)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtGui import QImage  # noqa: E402

from interface import animacao_cfg  # noqa: E402
from nucleo import modelador as M  # noqa: E402
from nucleo.concreto import lajes as LJ, materiais as MA  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    animacao_cfg.instantaneo(True)
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(800, 600)
    yield j
    j.modificado = False
    j.close()
    animacao_cfg.instantaneo(False)


def _secao_base(m) -> str:
    from nucleo.concreto import armadura as AR, secoes as SC
    if not m.secoes:
        SC.criar(m, "BASE", "Rectangular", 200, 200, MA.garantir_concreto(m, 30), AR.padrao("pilar"))
    return next(iter(m.secoes))


def _portico(m):
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    c, d = M.adicionar_no(m, 5000, 0, 3000), M.adicionar_no(m, 5000, 0, 0)
    sec = _secao_base(m)
    return [M.adicionar_barra(m, a, b, sec), M.adicionar_barra(m, b, c, sec), M.adicionar_barra(m, d, c, sec)]


def _imagem(w) -> QImage:
    w.resize(420, 440)
    img = QImage(w.size(), QImage.Format_ARGB32)
    w.render(img)
    return img


def test_aba_concreto_tem_todos_os_botoes(j):
    bots = j.cm.paginas["4 Concreto"].botoes
    assert {"Material concreto", "Pilar de concreto", "Viga de concreto", "Laje", "Norma de concreto",
            "Verificar lajes"} <= set(bots)
    assert set(j._encaixes_concreto) == {"sapata", "cargas"}            # pontos de encaixe consultados


def test_aba_concreto_tem_sapata_e_cargas_encaixadas(j):
    """Os encaixes engolem erro de importação: o teste garante que Sapata e Cargas aparecem na aba (merge 22/dez)."""
    assert j._encaixes_concreto == {"sapata": True, "cargas": True}
    assert hasattr(j, "ac_cargas_pre")


def test_aba_concreto_e_a_quarta_e_sem_import_dinamico(j):
    """23/dez: Concreto é a 4ª aba (modelar → cargas → analisar) e os botões Sapata/Cargas vêm de import estático —
    com importlib o PyInstaller não empacotava os módulos e o exe saía sem esses botões."""
    from pathlib import Path
    assert list(j.cm.paginas)[3] == "4 Concreto"
    assert {"Sapata", "Cargas pré-estabelecidas"} <= set(j.cm.paginas["4 Concreto"].botoes)
    fonte = (Path(__file__).parents[1] / "interface" / "janela" / "ribbon_concreto.py").read_text(encoding="utf-8")
    assert "import_module(" not in fonte


def test_material_concreto_cria_classe_e_acos(j):
    from interface.janela import concreto_acoes as A

    def preencher(d):
        d.cb_fck.setCurrentIndex(d.cb_fck.findData(40.0))
        assert "Ecs" in d.lb.text()
        return True
    assert A.material(j, preencher) == "C40"
    m = j.proj.sap
    assert m.materiais["C40"]["E"] == pytest.approx(MA.ecs(40))
    assert {"CA-50", "CA-60"} <= set(m.materiais)


def test_pilar_de_concreto_cria_atribui_e_desenha(j):
    from interface.janela import concreto_acoes as A
    fs = _portico(j.proj.sap)
    j.barra_sel = fs[0]
    vistos = {}

    def preencher(d):
        d.sp_b.setValue(300)
        d.sp_h.setValue(500)
        d.sp_nb.setValue(3)
        d.sp_nh.setValue(4)
        d.cb_dc.setCurrentIndex(d.cb_dc.findData(20.0))
        n0 = len(d.desenho.novo["barras"])
        d._clique(0.0, 0.0)                                               # clique no centro: põe barra
        vistos["mais"] = len(d.desenho.novo["barras"]) - n0
        d._clique(0.0, 0.0)                                               # de novo: tira
        vistos["igual"] = len(d.desenho.novo["barras"]) == n0
        vistos["img"] = _imagem(d.desenho)
        vistos["legenda"] = d.desenho.legenda
        vistos["avisos"] = list(d.avisos.textos)
        return True
    nome = A.secao(j, "pilar", preencher)
    m = j.proj.sap
    assert nome == "P300X500-C30" and m.barras[fs[0]]["secao"] == nome
    assert vistos["mais"] == 1 and vistos["igual"]
    assert vistos["legenda"].startswith("4Ø20 + 6Ø12,5")
    assert vistos["avisos"]
    img = vistos["img"]
    cores = {img.pixelColor(x, y).name() for x in range(0, img.width(), 7) for y in range(0, img.height(), 7)}
    assert "#d6d6d6" in cores                                          # concreto desenhado
    j.desenhar()                                                       # sólido 3D da seção retangular
    assert any(k.startswith("perfil") for k in j.vista.renderer.actors)


def test_viga_camadas_e_dividir(j):
    from interface.janela import concreto_acoes as A
    _portico(j.proj.sap)

    def preencher(d):
        d.tab._nova("inf")
        w = [d.tab.t.cellWidget(d.tab.t.rowCount() - 1, c) for c in range(5)]
        w[1].setValue(8)
        w[2].setCurrentIndex(w[2].findData(20.0))
        assert any("2ª camada" in t for t in d.avisos.textos)
        n = d.tab.t.rowCount()
        d._dividir()
        assert d.tab.t.rowCount() > n
        assert not any("2ª camada" in t for t in d.avisos.textos)
        return True
    nome = A.secao(j, "viga", preencher)
    c = j.proj.sap.secoes[nome]["Concreto"]
    assert c["elemento"] == "viga" and len([k for k in c["camadas"] if k["face"] == "inf"]) >= 3


def test_norma_de_concreto_no_modelo(j):
    from interface.janela import concreto_acoes as A
    from nucleo.concreto.normas import norma_do_modelo

    def preencher(d):
        d.cb.setCurrentText("ACI 318-19")
        return True
    assert A.norma(j, preencher) == "ACI 318-19"
    assert norma_do_modelo(j.proj.sap) == "ACI 318-19"


def test_laje_nas_barras_selecionadas_e_verificar(j, monkeypatch):
    from interface.janela import concreto_acoes as A
    m = j.proj.sap
    MA.garantir_concreto(m, 30)
    nos = [M.adicionar_no(m, x, y, 3000) for x, y in ((0, 0), (4000, 0), (4000, 3000), (0, 3000))]
    fs = [M.adicionar_barra(m, nos[k], nos[(k + 1) % 4], _secao_base(m)) for k in range(4)]
    monkeypatch.setattr(j, "barras_realcadas", lambda: set(fs))

    def preencher(d):
        d.sp_h.setValue(60)                                            # < mínimo: aviso de espessura
        assert any("13.2.4" in t for t in d.avisos.textos)
        d.sp_h.setValue(120)
        return True
    c = A.laje(j, preencher)
    assert c is not None and c["laje"]["armadura"]["1_inf"][0] == 8.0
    assert LJ.lista(m) and any(a.get("chapa") == c["nome"] for a in m.areas.values())
    res = A.verificar_lajes(j, mostrar=True)
    assert c["nome"] in res and c["nome"] in j._dlg_lajes.barras
    j._dlg_lajes.close()


def test_campos_tem_dica_e_animacao_desligavel(j):
    from interface.concreto_ui import DialogoSecaoConcreto
    from interface.dica_campos import conteudo
    MA.garantir_concreto(j.proj.sap, 30)
    d = DialogoSecaoConcreto(j, j.proj.sap, "pilar")
    rotulos = [w for w in d.findChildren(QtWidgets.QLabel) if w.text() in ("Cobrimento superior", "Ø dos cantos",
                                                                            "Espaçamento nas pontas")]
    assert len(rotulos) == 3 and all(conteudo(w) for w in rotulos)
    assert not animacao_cfg.ligadas()                                  # instantâneo nos testes
    animacao_cfg.instantaneo(False)
    try:
        animacao_cfg.definir(False)
        assert not animacao_cfg.ligadas()
        animacao_cfg.definir(True)
        assert animacao_cfg.ligadas()
    finally:
        animacao_cfg.instantaneo(True)
    d.close()


def test_arvore_concreto_editar_e_excluir(j):
    from interface.janela import concreto_acoes as A
    m = j.proj.sap
    fs = _portico(m)
    j.barra_sel = None
    nome = A.secao(j, "viga", lambda d: True)                          # sem seleção: só cria
    j.arvore.carregar(m)
    it = j.arvore.item_de(("secao", nome))
    assert it is not None and "Viga 200 × 500" in it.text(0)
    assert j.arvore.item_de(("grupo_concreto",)) is not None
    textos = [a.text() for a in j.arvore.montar_menu(None, it).actions()]
    assert "Editar seção de concreto…" in textos and "Excluir (Del)" in textos
    abertos = []
    from interface.janela import concreto_acoes
    orig = concreto_acoes.secao
    concreto_acoes.secao = lambda j_, elemento="pilar", preencher=None, nome=None: abertos.append(nome)
    try:
        j._arvore_editar(("secao", nome))                              # duplo clique: diálogo da seção
    finally:
        concreto_acoes.secao = orig
    assert abertos == [nome]
    j._arvore_excluir(("secao", nome))                                 # sem barras: sai direto
    assert nome not in m.secoes and fs[0] in m.barras


def test_memoria_tem_capitulo_de_concreto(tmp_path):
    from nucleo.concreto import memoria as MCO
    from nucleo.memoria_calculo.documento import _Doc, _Numero
    from nucleo.projeto import Projeto
    from testes.test_concreto import _portico as portico_concreto
    m, fs = portico_concreto()
    p = Projeto(tmp_path / "c.$2k", tmp_path / "t", m)
    res = p.verificar_aisc("1a", motor="interno")
    doc = _Doc("Teste", "MC-1")
    MCO.escrever(doc, _Numero(), p, res)
    txt = "\n".join(par.text for par in doc.d.paragraphs)
    cel = " ".join(c.text for t in doc.d.tables for r in t.rows for c in r.cells)
    assert "ESTRUTURAS DE CONCRETO" in txt and "V20X50" in cel and "C30" in cel


def test_seletor_de_perfil_agrupa_concreto():
    from interface.seletor_grupos import CONCRETO, NO_MODELO, grupos_por_tipo
    m = M.novo_modelo()
    _secao_base(m)
    assert grupos_por_tipo(m)[CONCRETO][NO_MODELO] == ["BASE"]


def test_tabelas_de_concreto_com_razao_acima_de_1_em_vermelho(app, tmp_path):
    from interface.tabelas_ui import VERMELHO, DialogoTabelas
    from nucleo.concreto.tabelas import todas
    from testes.test_concreto import _portico as portico_concreto
    m, fs = portico_concreto()
    r = Projeto(tmp_path / "c.$2k", tmp_path / "t", m).verificar_aisc("1a", motor="interno")
    tabs = todas(r)
    assert any("Beam" in t[0] for t in tabs)
    d = DialogoTabelas(None, tabs)
    k = next(i for i, t in enumerate(tabs) if "Beam" in t[0])
    d.lista.setCurrentRow(k)
    t = d.tabela
    cr = next(c for c in range(t.columnCount()) if t.horizontalHeaderItem(c).text() == "Ratio")
    vermelhas = [t.item(i, cr).foreground().color().name() == VERMELHO for i in range(t.rowCount())]
    assert any(vermelhas)                                              # viga 2Ø10 em cima: razão > 1
    d.close()
