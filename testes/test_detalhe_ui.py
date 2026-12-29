"""Aba 9 Detalhamento (interface): a aba depois da 8 Referência com os grupos da faixa; entrar troca a vista 3D pelas
folhas; arrastar vista/cota/balão, editar carimbo/cota/nota pelo duplo clique, Delete, ferramenta Balão (número do
item da barra clicada), desfazer/refazer, gravar no projeto e reabrir, PDF (páginas, texto, assinatura só com a
senha) e textos da tabela cabendo nas células com a fonte real."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import QPointF  # noqa: E402

from interface.detalhe import aba as A, acoes  # noqa: E402
from nucleo.detalhe import estado as E  # noqa: E402
from testes.detalhe_modelos import portico  # noqa: E402
from testes import test_interface_solidworks as _TIS  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")    # folha única: test_detalhe_unica

app, j = _TIS.app, _TIS.j                                   # fixtures


def _abrir(j, tmp_path):
    from nucleo.modelador import escrever_s2k
    from nucleo.projeto import Projeto
    arq = escrever_s2k(portico(), tmp_path / "portico.$2k")
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cm.mostrar(A.TITULO)
    return j.det_editor


def _grupos_na_faixa(pg):
    from PySide6.QtWidgets import QFrame, QToolButton
    grupos, atual = [], []
    for k in range(pg.h.count()):
        w = pg.h.itemAt(k).widget()
        if isinstance(w, QFrame) and w.frameShape() == QFrame.VLine:
            grupos.append(atual)
            atual = []
        elif w is not None:
            atual += [b.defaultAction().text() for b in ([w] if isinstance(w, QToolButton) else
                                                         w.findChildren(QToolButton))]
    return grupos + [atual]


def test_aba_depois_da_referencia_e_troca_a_vista(j, tmp_path):
    abas = list(j.cm.paginas)
    assert abas.index(A.TITULO) == abas.index("8 Referência") + 1 == len(abas) - 1
    assert _grupos_na_faixa(j.cm.paginas[A.TITULO]) == [list(v) for v in A.GRUPOS.values()]
    ed = _abrir(j, tmp_path)
    assert ed.isVisibleTo(j) and not j.divisor.isVisibleTo(j)
    assert ed.abas.count() == 4 and ed.abas.tabText(1) == "Folha 2" and ed.abas.tabText(3) == "+"
    # 5 itens de corte: pilar do meio aparado na viga que passa (2900), vigas aparadas nos pilares dos cantos
    assert "vista:iso" in ed.cena.itens and len([k for k in ed.cena.itens if k.startswith("balao:")]) == 5
    j.cm.mostrar("7 Resultados")
    assert not ed.isVisibleTo(j) and j.divisor.isVisibleTo(j)


def test_arrastar_editar_desfazer(j, tmp_path):
    ed = _abrir(j, tmp_path)
    it = ed.cena.itens["vista:iso"]
    x0, y0 = it.posicao_papel()
    it.setPos(it.pos() + QPointF(15, -10))                       # arrastou 15 mm à direita e 10 mm para cima
    ed.soltou(it)
    assert ed.estado["vistas"]["iso"]["pos"] == pytest.approx([x0 + 15, y0 + 10])
    assert ed.cena.itens["vista:iso"].posicao_papel() == pytest.approx((x0 + 15, y0 + 10))
    b = next(v for k, v in ed.cena.itens.items() if k.startswith("balao:"))
    assert b.parentItem() is ed.cena.itens["vista:iso"]           # balão vai junto com a vista
    ponta = b.dados["ponta"]
    b.dados["pos"] = (b.dados["pos"][0] - 5, b.dados["pos"][1] + 7)
    ed.soltou(b)
    nb = ed.cena.itens[b.g.id]
    assert nb.dados["ponta"] == pytest.approx(ponta)              # a ponta fica na barra
    assert ed.estado["baloes"][nb.dados["chave"]]["pos"] == pytest.approx(list(nb.dados["pos"]))
    ed.desfazer()
    ed.desfazer()
    assert ed.estado["vistas"] == {} and ed.estado["baloes"] == {}
    ed.refazer()
    assert "iso" in ed.estado["vistas"]
    assert j.modificado


def test_cota_carimbo_nota_e_delete(j, tmp_path):
    ed = _abrir(j, tmp_path)
    ed.mostrar_folha(1)
    cid = "cota:frontal:h:0:4000"
    c = ed.cena.itens[cid]
    c.mousePressEvent = None                                      # (só os métodos de arrastar)
    c._ini_dados = dict(c.dados)
    c.arrastar_cota(0.0, -6.0)                                    # 6 mm para baixo: afasta a linha de cota
    ed.soltou(c)
    assert ed.estado["cotas"]["frontal:h:0:4000"]["lado"] == pytest.approx(c._ini_dados["lado"] + 6)
    ed.pedir_texto = lambda *a: "4000 (E1-E2)"
    ed.duplo(ed.cena.itens[cid])
    assert ed.cena.itens[cid].dados["texto"] == "4000 (E1-E2)"
    ed.pedir_texto = lambda *a: "PROJETO DE TESTE"
    ed.duplo(ed.cena.itens["campo:projeto"])
    assert ed.des.folhas[1].campos["projeto"] == "PROJETO DE TESTE" == ed.des.folhas[0].campos["projeto"]
    ed.ferramentas.ativar("nota")
    ed.pedir_texto = lambda *a: "NOTA 1"
    ed.ferramentas.clique(QPointF(60, 60))
    assert [n["texto"] for n in ed.estado["notas"]] == ["NOTA 1"] and ed.estado["notas"][0]["folha"] == "f2"
    ed.cena.clearSelection()
    ed.cena.itens[cid].setSelected(True)
    ed._tecla(0x01000007)                                         # Delete
    assert cid not in ed.cena.itens and ed.estado["cotas"]["frontal:h:0:4000"]["oculta"]
    acoes.mostrar_ocultos(ed)
    assert cid in ed.cena.itens


def test_ferramenta_balao_na_barra(j, tmp_path):
    ed = _abrir(j, tmp_path)
    fo = ed.des.folhas[0]
    v = fo.vistas[0]
    f = sorted(v.geo.meio)[0]
    lx, ly = v.local(*v.geo.meio[f])
    from nucleo.detalhe import formatos as F
    H = F.tamanho(fo.formato)[1]
    ed.ferramentas.ativar("balao")
    ed.ferramentas.clique(QPointF(v.centro[0] + lx, H - (v.centro[1] + ly)))
    u = ed.estado["baloes_usuario"]
    assert len(u) == 1 and u[0]["barra"] == f
    it = ed.cena.itens["balao:u:1"]
    assert it.dados["numero"] == ed.des.lista.por_barra[f]
    ed.ferramentas.clique(QPointF(2, 2))                         # longe de tudo: nada
    assert len(ed.estado["baloes_usuario"]) == 1


def test_salvo_no_projeto_e_reaberto(j, tmp_path):
    ed = _abrir(j, tmp_path)
    acoes.campo(ed, "desenho", "DES-001")
    acoes.formato(ed, "A2")
    arq = j.proj.salvar(tmp_path / "salvo.$2k")
    from nucleo.projeto import Projeto
    j._carregar(Projeto.abrir(arq, tmp_path / "trab2"))
    A.entrar(j)
    assert j.det_editor.estado["carimbo"]["desenho"] == "DES-001"
    assert j.det_editor.des.folhas[0].formato == "A2"


def test_pdf_paginas_texto_e_assinatura_so_com_senha(j, tmp_path, monkeypatch):
    fitz = pytest.importorskip("pymupdf")
    ed = _abrir(j, tmp_path)
    acoes.campo(ed, "projeto", "PROJETO PDF")
    sem = A.exportar_pdf(j, str(tmp_path / "sem.pdf"), pedir_senha=lambda: "")
    doc = fitz.open(sem)
    assert doc.page_count == len(ed.des.folhas) == 3
    txt = doc[0].get_text()
    assert "PROJETO PDF" in txt and "1 de 3" in txt and "Comprimento (mm)" in txt
    assert abs(doc[0].rect.width / 72 * 25.4 - 420) < 0.5 and abs(doc[0].rect.height / 72 * 25.4 - 297) < 0.5
    assert not doc[0].get_images()
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QColor, QImage
    img = QImage(60, 20, QImage.Format_ARGB32)
    img.fill(QColor("navy"))
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    # erros-44: assinatura falsa cifrada de verdade numa pasta temporária (antes um módulo falso em sys.modules, que
    # o import já feito do módulo real ignorava — o teste abria a pasta real do usuário e falhava)
    from nucleo import assinatura_senha as AS
    monkeypatch.setenv("OPENFRIM_ASSINATURA", str(tmp_path / "ass"))
    AS.salvar(bytes(ba), "ENG. TESTE", "000", "ok")
    errada = fitz.open(A.exportar_pdf(j, str(tmp_path / "errada.pdf"), pedir_senha=lambda: "x"))
    assert not errada[0].get_images() and "ENG. TESTE" not in errada[0].get_text()
    com = fitz.open(A.exportar_pdf(j, str(tmp_path / "com.pdf"), pedir_senha=lambda: "ok"))
    assert com[0].get_images() and "ENG. TESTE" in com[0].get_text() and "CREA 000" in com[0].get_text()
    assert len(com[1].get_images()) == 1                        # uma vez por folha, só no carimbo


def test_dxf_pela_aba(j, tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    _abrir(j, tmp_path)
    r = A.exportar_dxf(j, str(tmp_path / "f.dxf"))
    assert len(ezdxf.readfile(r).modelspace().query("TEXT")) > 50


def test_textos_da_tabela_cabem_nas_celulas(j, tmp_path):
    from interface.detalhe.pintura import largura_texto
    from nucleo.detalhe import tabela as T
    ed = _abrir(j, tmp_path)
    for lin in [ed.des.cabecalho] + ed.des.linhas:
        if isinstance(lin, str):                                       # rodapé: na largura da tabela
            assert largura_texto(lin, T.H_TXT * 0.85) <= sum(ed.des.larguras) - T.PAD, lin
            continue
        for s, w in zip(lin, ed.des.larguras):
            assert largura_texto(s, T.H_TXT) <= w - T.PAD, (s, w)


def test_estado_sem_modelo_nao_quebra(j):
    assert E.vazio(E.do_modelo(j.proj.sap))
    j.cm.mostrar(A.TITULO)
    assert A.ativa(j)
