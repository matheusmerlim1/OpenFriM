"""Casca-4 (12): balão animado em cada campo e botão de Configurar cascas… e no "Face da casca" da aba 7 (pedido de
29/dez: "não esqueça todas as animações") — cena própria (interface.dica_campo_casca), texto com tradução en/es;
"Espessura" e "Material" mostram a cena da casca nesta janela (contexto "casca"), não a genérica."""
import pytest

from interface.dica_campo_anim import TIPOS
from interface.dica_campos import conteudo
from interface.dicas_campos_casca import DICAS_CASCA
from testes.test_casca4_interface import app, j  # noqa: F401


@pytest.mark.parametrize("cod", ["en", "es"])
def test_textos_tem_traducao_e_animacao(cod):
    from nucleo import idioma as I
    tr = I._ler(cod)
    for rot, (anim, txt) in DICAS_CASCA.items():
        assert anim in TIPOS and anim.startswith(("casca_", "ctrl_")), rot
        assert tr.t(txt) != txt, (cod, rot)


def test_todo_campo_e_botao_do_dialogo_tem_balao(j):  # noqa: F811
    from PySide6.QtWidgets import QFormLayout, QLabel, QPushButton
    from interface.janela.casca_ribbon import abrir_config
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = abrir_config(j)
    rotulos = [f.itemAt(r, QFormLayout.LabelRole).widget() for f in d.findChildren(QFormLayout)
               for r in range(f.rowCount()) if f.itemAt(r, QFormLayout.LabelRole) is not None]
    rotulos = [w for w in rotulos if isinstance(w, QLabel) and w.text()]
    assert len(rotulos) >= 12
    for w in rotulos + d.findChildren(QPushButton) + [d.ck_barra]:
        c = conteudo(w)
        assert c is not None and c[1].startswith(("casca_", "ctrl_")), w.text()
    esp = next(w for w in rotulos if w.text() == "Espessura")
    assert conteudo(esp)[1] == "casca_espessura"                   # não a genérica "numero"


def test_face_da_casca_na_faixa_tem_balao(j):  # noqa: F811
    from PySide6.QtWidgets import QLabel
    lb = next(w for w in j.col_face_casca.findChildren(QLabel) if w.text() == "Face da casca")
    assert conteudo(lb)[1] == "casca_face"
