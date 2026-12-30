"""Botão "Detalhes de ligação" da aba Detalhamento: liga a folha dos detalhes típicos (aba nova na árvore, PDF
com "TÍPICO"), Ctrl+Z desfaz, clicar de novo desliga."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes import test_detalhe_ui as _U  # noqa: E402
from testes.test_detalhe_ligacoes import portico  # noqa: E402

app, j = _U.app, _U.j                                       # fixtures


def test_botao_liga_desfaz_e_desliga(j, tmp_path):
    fitz = pytest.importorskip("fitz")
    from nucleo.modelador import escrever_s2k
    from nucleo.projeto import Projeto
    j._carregar(Projeto.abrir(escrever_s2k(portico(), tmp_path / "p.$2k"), tmp_path / "trab"))
    j.cm.mostrar(_U.A.TITULO)
    ed = j.det_editor
    tipos = lambda: ["ligacoes" if any(v.id.startswith("lig:") for v in fo.vistas) else fo.tipo   # noqa: E731
                     for fo in ed.des.folhas]
    assert "ligacoes" not in tipos()
    assert j.ac_det_ligacoes.text() == "Detalhes de ligação" and j.ac_det_ligacoes.toolTip()
    j.ac_det_ligacoes.trigger()
    assert "ligacoes" in tipos()
    k = tipos().index("ligacoes")
    ed.mostrar_folha(k)
    assert any(i.startswith("vista:lig:") for i in ed.cena.itens)
    doc = fitz.open(_U.A.exportar_pdf(j, str(tmp_path / "l.pdf"), pedir_senha=lambda: None))
    assert "TÍPICO" in doc[k].get_text() and "LOCAIS" in doc[k].get_text()
    ed.desfazer()
    assert "ligacoes" not in tipos()
    ed.refazer()
    assert "ligacoes" in tipos()
    j.ac_det_ligacoes.trigger()
    assert "ligacoes" not in tipos()
