"""Na interface: Símbolo de solda (clique na junta, dimensão, arrastar, duplo clique, todo o contorno, apagar) e
Notas gerais (Nota ▾, uma por folha, acima do carimbo, editável) — na tela, no PDF e no DXF; núcleo:
test_detalhe_anotacoes."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtWidgets import QToolButton  # noqa: E402

from interface.detalhe import acoes, menus  # noqa: E402
from nucleo.detalhe import formatos as F  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")

app, j = _U.app, _U.j                                       # fixtures


def _botao(j, texto):
    return next(b for b in j.cm.paginas[_U.A.TITULO].findChildren(QToolButton)
                if b.defaultAction() and b.defaultAction().text() == texto)


def test_simbolo_de_solda(j, tmp_path):
    fitz = pytest.importorskip("fitz")
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(1)
    bt = _botao(j, "Símbolo de solda")
    assert bt.fontMetrics().horizontalAdvance(bt.text()) <= bt.sizeHint().width()          # texto inteiro
    bt.defaultAction().trigger()
    assert ed.ferramentas.ativa == "solda"
    ed.pedir_texto = lambda *a: "6"
    ed.ferramentas.clique_papel(150.0, 120.0)
    c = ed.estado["chamadas"][-1]
    assert c["tipo"] == "solda" and c["texto"] == "6" and c["ponta"] == [150.0, 120.0]
    it = ed.cena.itens["chamada:" + str(c["id"])]
    assert "6" in [p[4] for p in it.prims if p[0] == "t"]
    it._ini_dados = dict(it.dados)
    it.dados["pos"] = [c["pos"][0] + 10.0, c["pos"][1]]
    ed.soltou(it)                                                    # arrastar: só a referência anda
    c = ed.estado["chamadas"][-1]
    assert c["ponta"] == [150.0, 120.0] and c["pos"][0] == pytest.approx(172.0)
    ed.pedir_texto = lambda *a: "8"
    ed.duplo(ed.cena.itens["chamada:" + str(c["id"])])
    assert ed.estado["chamadas"][-1]["texto"] == "8"
    ed.cena.clearSelection()
    ed.cena.itens["chamada:" + str(c["id"])].setSelected(True)
    m = menus.menu_cena(ed)
    next(a for a in m.actions() if a.text() == "Solda em todo o contorno").trigger()
    assert ed.estado["chamadas"][-1]["contorno"] is True
    it = ed.cena.itens["chamada:" + str(c["id"])]
    assert any(p[0] == "c" for p in it.prims)
    doc = fitz.open(_U.A.exportar_pdf(j, str(tmp_path / "s.pdf"), pedir_senha=lambda: None))
    assert "8" in doc[1].get_text()
    ed.desfazer()
    assert not ed.estado["chamadas"][-1].get("contorno")
    ed.cena.clearSelection()
    ed.cena.itens["chamada:" + str(c["id"])].setSelected(True)
    ed._tecla(0x01000007)                                            # Delete
    assert not [x for x in ed.estado["chamadas"] if x["tipo"] == "solda"]


def test_notas_gerais(j, tmp_path):
    fitz = pytest.importorskip("fitz")
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(1)
    bt = _botao(j, "Nota")
    acao = next(a for a in bt.menu().actions() if a.text() == "Notas gerais")
    acao.trigger()
    ns = [n for n in ed.estado["notas"] if n.get("gerais")]
    assert len(ns) == 1 and ns[0]["texto"].startswith("1. ")
    acao.trigger()                                                    # uma por folha
    assert len([n for n in ed.estado["notas"] if n.get("gerais")]) == 1
    fo = ed.des.folhas[ed.k]
    assert ns[0]["pos"][1] > F.carimbo(fo.formato, fo.modelo).y2                  # acima do carimbo
    it = ed.cena.itens["nota:" + str(ns[0]["id"])]
    assert it.prims[0][4] == "NOTAS GERAIS"
    ed.pedir_texto = lambda *a: "1. Nota do projeto."
    ed.duplo(it)
    it = ed.cena.itens["nota:" + str(ns[0]["id"])]
    assert [p[4] for p in it.prims] == ["NOTAS GERAIS", "1. Nota do projeto."]
    doc = fitz.open(_U.A.exportar_pdf(j, str(tmp_path / "n.pdf"), pedir_senha=lambda: None))
    assert "NOTAS GERAIS" in doc[1].get_text() and "Nota do projeto" in doc[1].get_text()
    ed.desfazer()
    assert ed.estado["notas"][-1]["texto"].startswith("1. Dimensões")
    acoes.texto_nota(ed, "nota:" + str(ns[0]["id"]), "")                     # vazio = apagar
    assert not [n for n in ed.estado["notas"] if n.get("gerais")]
