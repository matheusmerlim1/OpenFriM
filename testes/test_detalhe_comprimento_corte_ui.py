"""Comprimento no eixo × de corte na interface do detalhamento: o botão da faixa liga/desliga, a lista de corte da
folha 1 muda (itens, rodapé) e desfazer volta; a Lista de material das outras abas não muda."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.detalhe import aba as A, acoes  # noqa: E402
from nucleo.detalhe import tabela as TB  # noqa: E402
from nucleo.detalhe.lista import NOTA, NOTA_EIXO  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")

app, j = _U.app, _U.j                                       # fixtures


def test_comprimento_no_eixo_liga_desliga(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    ed.mostrar_folha(0)
    assert TB.rodape(ed.des.linhas).endswith(NOTA)

    def comps():
        return sorted(round(it.comprimento) for it in ed.des.lista.itens if it.comprimento)
    corte = comps()
    acoes.opcao(ed, "eixo")
    assert ed.estado["opcoes"]["eixo"] is True and TB.rodape(ed.des.linhas).endswith(NOTA_EIXO)
    assert comps() != corte and 7000 in comps() and 6800 not in comps()
    textos = [p[4] for it in ed.cena.itens.values() if it.tipo == "tabela" for p in it.prims if p[0] == "t"]
    assert "7000" in textos
    ed.desfazer()
    assert comps() == corte and TB.rodape(ed.des.linhas).endswith(NOTA)
    from PySide6.QtWidgets import QToolButton
    bt = next(b for b in j.cm.paginas[A.TITULO].findChildren(QToolButton)
              if b.defaultAction() and b.defaultAction().text() == "Comprimento no eixo")
    assert bt.fontMetrics().horizontalAdvance(bt.text()) <= bt.sizeHint().width()       # texto não cortado
    bt.defaultAction().trigger()
    assert ed.estado["opcoes"]["eixo"] is True
