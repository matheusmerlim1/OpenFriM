"""Olho da árvore pintado de cima para baixo (rodada 8 de tempo, 23/dez — arvore_olho.pintar): o mesmo ícone, dica,
caixa dos padrões e texto cinza da versão de antes (copiada aqui), com e sem itens ocultos (pasta, item, padrão),
e voltando a mostrar (o cinza que ele pôs sai, o vermelho do erro fica)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QBrush, QColor  # noqa: E402

from interface.estudo_pm import arvore_olho as OL  # noqa: E402
from nucleo import visibilidade as V  # noqa: E402
from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)
from testes.test_visibilidade import _membro, _portico  # noqa: E402


def _pintar_antigo(arv):
    m = arv.m
    for it in arv._todos():
        ch = it.data(0, Qt.UserRole)
        if not ch:
            continue
        oc = V.oculto(m, ch) if V.ocultavel(ch) else False
        if OL._ocultavel(ch):
            it.setIcon(OL.COLUNA, OL.icone_olho(not oc))
            it.setToolTip(OL.COLUNA, OL.DICA)
        if ch[0] == "padrao":
            it.setCheckState(0, Qt.Unchecked if oc else Qt.Checked)
        pai = it.parent()
        herdado = pai is not None and V.ocultavel(pai.data(0, Qt.UserRole) or ()) and \
            V.oculto(m, pai.data(0, Qt.UserRole))
        if oc or herdado:
            it.setForeground(0, QBrush(QColor(OL.CINZA)))
            it.setData(OL.COLUNA, OL._CINZA_ROLE, True)
        elif it.data(OL.COLUNA, OL._CINZA_ROLE):
            it.setForeground(0, QBrush())
            it.setData(OL.COLUNA, OL._CINZA_ROLE, False)


def _estado(arv):
    out = []
    for it in arv._todos():
        ic = it.icon(OL.COLUNA)
        out.append((it.data(0, Qt.UserRole), None if ic.isNull() else ic.cacheKey(), it.toolTip(OL.COLUNA),
                    it.checkState(0) if it.flags() & Qt.ItemIsUserCheckable else None,
                    it.foreground(0).color().name(), it.foreground(0).style(), it.data(OL.COLUNA, OL._CINZA_ROLE)))
    return out


def _comparar(j):
    arv = j.arvore
    arv.carregar(j.proj.sap)
    _pintar_antigo(arv)
    antes = _estado(arv)
    arv.carregar(j.proj.sap)                       # carregar já chama o pintar novo
    assert _estado(arv) == antes
    return antes


def test_mesmo_olho_e_cinza_que_antes(j):
    m = _portico(j)
    _comparar(j)                                                   # nada oculto
    V.definir(m, ("grupo_pecas",), True)                           # pasta oculta: filhos cinza
    V.definir(m, ("padrao", "DEAD"), True)                         # padrão: a caixa desmarcada
    estado = _comparar(j)
    assert any(e[0] == ("grupo_pecas",) and e[6] for e in estado)
    assert any(e[0] and e[0][0] == "membro" and e[6] for e in estado)
    V.definir(m, ("grupo_pecas",), False)
    V.definir(m, _membro(m), True)                                 # só um item
    _comparar(j)


def test_mostrar_de_novo_tira_o_cinza_sem_recarregar(j):
    m = _portico(j)
    V.definir(m, ("grupo_pecas",), True)
    j.arvore.carregar(m)
    it = j.arvore.item_de(_membro(m))
    assert it.data(OL.COLUNA, OL._CINZA_ROLE)
    V.definir(m, ("grupo_pecas",), False)
    OL.pintar(j.arvore)
    assert not it.data(OL.COLUNA, OL._CINZA_ROLE) and it.foreground(0).style() == Qt.NoBrush
