"""Elementos de cálculo fora da lista na interface do detalhamento: o modelo gravado e reaberto (links rígidos,
material sem peso, cabo) sai na folha, no PDF e no DXF sem eles na lista e com a linha "Fora da lista"."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes import test_detalhe_ui as _U  # noqa: E402
from testes.detalhe_modelos_tipicos import guarda_corpo  # noqa: E402

app, j = _U.app, _U.j                                       # fixtures


def test_fora_da_lista_na_tela_e_no_pdf(j, tmp_path):
    fitz = pytest.importorskip("fitz")
    from nucleo.detalhe.lista import lista_corte
    from nucleo.modelador import escrever_s2k
    from nucleo.projeto import Projeto
    arq = escrever_s2k(guarda_corpo(), tmp_path / "gc.$2k")
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cm.mostrar(_U.A.TITULO)
    ed = j.det_editor
    ed.mostrar_folha(0)
    ref = lista_corte(guarda_corpo(com_aux=False))
    assert ed.des.lista.massa_total == pytest.approx(ref.massa_total, rel=1e-3)
    assert {mt for _t, _q, mt in ed.des.lista.auxiliares} == {"rigido", "sem_peso", "cabo"}
    txt = fitz.open(_U.A.exportar_pdf(j, str(tmp_path / "g.pdf"), pedir_senha=lambda: None))[0].get_text()
    assert "Fora da lista" in txt and "LINK" not in txt.split("Fora da lista")[0]
