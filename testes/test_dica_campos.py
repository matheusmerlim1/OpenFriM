"""Balão animado nos campos de configuração (pedido de 22/dez: "gere aquela animação para se o mouse ficar parado em
alguma configuração de perfil, treliça, qualquer configuração — igual fez com a barra de cima"): todo rótulo da
Treliça tem texto, o mouse parado abre o mesmo balão da faixa com a animação do campo, sair fecha, o texto não
corta e há tradução em inglês e espanhol."""
import pytest
from PySide6.QtCore import QEvent, QPointF
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QFormLayout, QLabel

from interface import dica_campos as DC
from interface.dica_campo_anim import TIPOS
from interface.dicas_campos_textos import DICAS, SUFIXOS, dica
from testes.test_chapas import app, j  # noqa: F401


def _rotulos(pfs):
    f = pfs.form
    out = []
    for r in range(f.rowCount()):
        it = f.itemAt(r, QFormLayout.LabelRole)
        if it is not None and it.widget() is not None:
            out.append((it.widget(), f.itemAt(r, QFormLayout.FieldRole).widget()))
    return out


def test_textos_e_animacoes_do_dicionario():
    for rot, (anim, txt) in {**DICAS, **SUFIXOS}.items():
        assert anim in TIPOS, rot
        assert len(txt) > 20 and txt.strip() == txt, rot
    assert dica("Banzos — perfil") == SUFIXOS["perfil"]
    assert dica("Comprimento do painel:") == DICAS["Comprimento do painel"]
    assert dica("Rótulo que não existe") is None


@pytest.mark.parametrize("cod", ["en", "es"])
def test_traducao_de_todos_os_textos(cod):
    from nucleo import idioma as I
    tr = I._ler(cod)
    faltam = [txt for _a, txt in [*DICAS.values(), *SUFIXOS.values()] if tr.t(txt) == txt]
    assert not faltam, faltam[:3]


@pytest.mark.parametrize("modo", ["trelica", "torre", "andaime"])
def test_todo_rotulo_do_painel_tem_dica_e_esta_ligado(j, modo):  # noqa: F811
    j.esb.iniciar_solda(modo)
    rs = _rotulos(j.esb.pfs)
    assert len(rs) >= 9
    for lb, campo in rs:
        assert dica(lb.text()) is not None, lb.text()
        assert getattr(lb, "_ofm_dica", None) is lb and getattr(campo, "_ofm_dica", None) is lb, lb.text()


def test_mouse_parado_abre_balao_animado_e_sair_fecha(app, j):  # noqa: F811
    j.esb.iniciar_solda("trelica")
    lb = next(lb for lb, _c in _rotulos(j.esb.pfs) if lb.text() == "Comprimento do painel")
    F = DC.filtro()
    F.eventFilter(lb, QEnterEvent(QPointF(2, 2), QPointF(2, 2), QPointF(2, 2)))
    assert F.alvo is lb and F.espera.isActive()
    b = F.abrir(forcar=True)                                   # offscreen: underMouse() é sempre falso
    assert b is not None and b.tela.chave == "campo:comprimento"
    textos = [w.text() for w in b.findChildren(QLabel)]
    assert any("Comprimento do painel" in t for t in textos)
    assert any(t.startswith("Distância entre montantes") for t in textos)
    b.tela.t = 1.2
    b.tela.grab()                                              # desenha um quadro da animação
    assert b.tela.quadro == "comprimento"
    F.eventFilter(lb, QEvent(QEvent.Leave))
    assert F.balao is None and not F.espera.isActive()


def test_texto_do_balao_nao_corta(app):  # noqa: F811
    from interface.dica_animada import BalaoDemo
    for rot in list(DICAS)[:40] + ["Banzos — excentricidade (+ para fora da face)"]:
        anim, txt = dica(rot)
        b = BalaoDemo("campo:" + anim, rot, txt)
        b.adjustSize()
        for lb in b.findChildren(QLabel):
            if lb.wordWrap():
                assert lb.height() >= lb.heightForWidth(lb.width()), rot
            else:
                assert lb.width() >= lb.sizeHint().width(), rot
        b.fechar()


def test_animacao_de_todos_os_tipos(app):  # noqa: F811
    from interface import dica_animada as DA
    for tipo in TIPOS:
        for t in (0.0, 1.3, 2.7):
            tela = DA._Tela("campo:" + tipo)
            tela.t = t
            tela.grab()
            assert tela.quadro == tipo


def test_paineis_fixos_ligados_pela_pilha(j):  # noqa: F811
    j.pilha.setCurrentIndex(1)                                 # PropertyManager de fixação/cargas
    assert getattr(j.pm.cb_padrao, "_ofm_dica", None) is not None
