"""Usuários simulados — achar controles na tela como uma pessoa acha: pelo TEXTO que ela lê (rótulo ao lado, texto
do botão, título da caixa, dica, texto de exemplo), nunca por posição fixa nem pelo índice da aba. Assim os roteiros
sobrevivem a mudanças de ordem das abas, da faixa e dos campos.

    controles(raiz)            → controles interativos visíveis (o que o usuário "vê" para decidir: Miller/Hick)
    achar(raiz, texto, tipos)  → o controle cujo rótulo/texto/dica bate com o texto (ou None)
    rotulo(w)                  → o texto que identifica o controle para quem lê a tela
    geometria(w)               → (x, y, largura, altura) global, em px
"""
from __future__ import annotations

import re
import unicodedata

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractSpinBox, QComboBox, QFormLayout,
                               QGroupBox, QLabel, QLineEdit, QTabBar, QWidget)

INTERATIVOS = (QAbstractButton, QLineEdit, QComboBox, QAbstractSpinBox, QAbstractItemView, QTabBar)


def norm(t: str) -> str:
    """Texto comparável: sem acento, sem &, sem quebra, minúsculo, espaços simples, sem reticências finais."""
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn")
    t = t.replace("&", "").replace("\n", " ").replace("-\n", "")
    t = re.sub(r"\s+", " ", t).strip().lower()
    return t.rstrip(".: ").replace("...", "")


def visivel(w: QWidget) -> bool:
    return w.isVisible() and w.width() > 2 and w.height() > 2


def geometria(w: QWidget) -> tuple[int, int, int, int]:
    p = w.mapToGlobal(QPoint(0, 0))
    return p.x(), p.y(), w.width(), w.height()


def centro(w: QWidget) -> tuple[float, float]:
    x, y, lw, lh = geometria(w)
    return x + lw / 2, y + lh / 2


def _rotulo_do_layout(w: QWidget) -> str:
    """Rótulo à esquerda na mesma linha do QFormLayout (ou o QLabel imediatamente antes no mesmo layout)."""
    pai = w.parentWidget()
    while pai is not None:
        lay = pai.layout()
        if isinstance(lay, QFormLayout):
            for r in range(lay.rowCount()):
                campo = lay.itemAt(r, QFormLayout.FieldRole)
                lab = lay.itemAt(r, QFormLayout.LabelRole)
                if campo is None or lab is None or lab.widget() is None:
                    continue
                cw = campo.widget()
                dentro = cw is w or (cw is not None and cw.isAncestorOf(w))
                if not dentro and campo.layout() is not None:
                    dentro = any(campo.layout().itemAt(i).widget() is w for i in range(campo.layout().count()))
                if dentro and isinstance(lab.widget(), QLabel):
                    return lab.widget().text()
        if pai.isWindow():
            break
        pai = pai.parentWidget()
    lay = w.parentWidget().layout() if w.parentWidget() is not None else None
    anterior = ""
    if lay is not None:
        itens = [lay.itemAt(i).widget() for i in range(lay.count())]
        for i, x in enumerate(itens):
            if x is w and i > 0 and isinstance(itens[i - 1], QLabel):
                anterior = itens[i - 1].text()
    return anterior


def _rotulo_buddy(w: QWidget) -> str:
    raiz = w.window()
    for lb in raiz.findChildren(QLabel):
        if lb.buddy() is w:
            return lb.text()
    return ""


def rotulo(w: QWidget) -> str:
    """O que identifica o controle: texto do botão, rótulo ao lado, texto de exemplo, dica, nome do objeto."""
    if isinstance(w, QAbstractButton):
        t = w.text()
        if not t and getattr(w, "defaultAction", None) and w.defaultAction() is not None:
            t = w.defaultAction().text()
        return t or w.toolTip().split("(")[0].strip() or w.objectName()
    for t in (_rotulo_do_layout(w), _rotulo_buddy(w)):
        if t:
            return t
    if isinstance(w, QLineEdit) and w.placeholderText():
        return w.placeholderText()
    g = w.parentWidget()
    if isinstance(g, QGroupBox):
        return g.title()
    return w.toolTip()[:60] or w.accessibleName() or w.objectName()


def controles(raiz: QWidget, habilitados: bool = True) -> list[QWidget]:
    """Controles interativos visíveis dentro de raiz (os que o usuário vê na hora de decidir)."""
    out = []
    for w in raiz.findChildren(QWidget):
        if not isinstance(w, INTERATIVOS) or not visivel(w):
            continue
        if habilitados and not w.isEnabled():
            continue
        if isinstance(w, QLineEdit) and isinstance(w.parentWidget(), (QComboBox, QAbstractSpinBox)):
            continue                                            # editor interno do combo/spin: é o mesmo controle
        out.append(w)
    return out


def _candidatos(w: QWidget) -> list[str]:
    c = [rotulo(w), w.toolTip(), w.objectName(), w.accessibleName()]
    if isinstance(w, QLineEdit):
        c.append(w.placeholderText())
    if isinstance(w, QAbstractButton):
        c.append(w.text())
    g = w.parentWidget()
    if isinstance(g, QGroupBox):
        c.append(g.title() + " " + rotulo(w))
    return [norm(x) for x in c if x]


def achar(raiz: QWidget, texto: str, tipos=INTERATIVOS, exato: bool = False, todos: bool = False):
    """Controle visível cujo texto bate: 1º igual, depois começa com, depois contém. todos=True devolve a lista."""
    alvo = norm(texto)
    ws = [w for w in controles(raiz, habilitados=False) if isinstance(w, tipos)]
    nivel = {0: [], 1: [], 2: []}
    for w in ws:
        cs = _candidatos(w)
        if alvo in cs:
            nivel[0].append(w)
        elif not exato and any(c.startswith(alvo) for c in cs):
            nivel[1].append(w)
        elif not exato and any(alvo in c for c in cs):
            nivel[2].append(w)
    for k in (0, 1, 2):
        if nivel[k]:
            return nivel[k] if todos else nivel[k][0]
    return [] if todos else None


def escondido(raiz: QWidget, texto: str):
    """Controle que existe mas não está visível (caixa recolhida, aba de trás): achado 'campo sem caminho'."""
    alvo = norm(texto)
    for w in raiz.findChildren(QWidget):
        if isinstance(w, INTERATIVOS) and not visivel(w) and alvo in " ".join(_candidatos(w)):
            return w
    return None


def na_linha(raiz: QWidget, texto: str) -> list[QWidget]:
    """Controles na MESMA LINHA, à direita do rótulo (QLabel) com esse texto — como se lê 'Início u, v: [u] [v] ▶'."""
    alvo = norm(texto)
    lbs = [lb for lb in raiz.findChildren(QLabel) if visivel(lb) and norm(lb.text()) == alvo] or \
          [lb for lb in raiz.findChildren(QLabel) if visivel(lb) and norm(lb.text()).startswith(alvo)]
    if not lbs:
        return []
    lx, ly, lw, lh = geometria(lbs[0])
    cy = ly + lh / 2
    todos = controles(raiz, habilitados=False)
    ws = [w for w in todos if abs(centro(w)[1] - cy) <= max(10, lh / 2) and geometria(w)[0] >= lx + lw - 2]
    if not ws:                                                  # dock estreito: rótulo EM CIMA do campo
        ws = [w for w in todos if 0 <= geometria(w)[1] - (ly + lh) <= 12 and geometria(w)[0] < lx + lw
              and geometria(w)[0] + geometria(w)[2] > lx]
    return sorted(ws, key=lambda w: geometria(w)[0])
