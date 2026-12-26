"""Usuários simulados — campos, listas suspensas, caixas de marcar, botões, ✓, listas e teclas (mixin do Usuario).

r43 de tempo/organização: saiu de testes/usuarios/motor.py (397 linhas), sem mudar nada. Os métodos usam a
infraestrutura do Usuario (achar, _rolar_ate, _clicar, _registrar, antes, achado, pe, _com_vigia)."""
from __future__ import annotations

import time

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication, QCheckBox, QComboBox,
                               QDialogButtonBox, QLineEdit, QListWidget, QRadioButton, QWidget)

from testes.usuarios import localizar as L
from testes.usuarios import vista as V


class NaoAchou(LookupError):
    """O usuário não achou o controle pelo texto que lê na tela (achado de usabilidade, não falha do motor)."""


def digitar(w: QWidget, txt: str):
    """Tecla a tecla. QTest.keyClicks derruba o processo com caractere fora do ASCII (—, ç, ã): esses vão como
    evento de tecla com o texto, como o teclado do sistema manda."""
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    for ch in txt:
        if ord(ch) < 128:
            QTest.keyClicks(w, ch)
        else:
            for tipo in (QEvent.KeyPress, QEvent.KeyRelease):
                QApplication.sendEvent(w, QKeyEvent(tipo, 0, Qt.NoModifier, ch))


class Campos:
    """Ações de preenchimento do usuário simulado (cada uma vira um passo gravado)."""

    def campo(self, rotulo: str, valor, idx: int = 0, raiz=None, tab: bool = True):
        """Clica no campo, seleciona tudo, digita, Tab (o foco vai para o próximo — anotado p/ ordem do Tab)."""
        w = self.achar(rotulo, (QLineEdit, QAbstractSpinBox, QComboBox), raiz, idx)
        rol = self._rolar_ate(w)
        txt = str(valor)
        t = time.perf_counter()
        alvo = w
        if isinstance(w, QComboBox) and w.isEditable():
            alvo = w.lineEdit()
        self._clicar(alvo)
        QTest.keyClick(alvo, Qt.Key_A, Qt.ControlModifier)
        digitar(alvo, txt)
        foco_ant = QApplication.focusWidget()
        if tab:
            QTest.keyClick(alvo, Qt.Key_Tab)
        self.pe()
        if isinstance(w, QAbstractSpinBox) and QApplication.focusWidget() is foco_ant:
            w.editingFinished.emit()                       # janela sem foco do sistema: o Tab não saiu do campo
        V.conferir_valor(self, w, txt, rotulo)
        prox = QApplication.focusWidget()
        chave = f"{L.norm(rotulo)}={txt}"
        self._digitados.setdefault(L.norm(txt), []).append((len(self.passos) + 1, rotulo, self._etapa))
        return self._registrar("campo", w, rotulo if not idx else f"{rotulo}[{idx}]",
                               (time.perf_counter() - t) * 1000, cliques=1 + rol, teclas=len(txt) + 1 + int(tab),
                               rolagens=rol, valor=txt, chave=chave,
                               tab_para=L.rotulo(prox) if prox is not None and prox is not w else "",
                               tab_geo=L.geometria(prox) if prox is not None and prox is not w else None)

    def escolher(self, rotulo: str, item: str, idx: int = 0, raiz=None):
        """Lista suspensa: clica, escolhe o item (Hick: nº de itens)."""
        w = self.achar(rotulo, (QComboBox,), raiz, idx)
        rol = self._rolar_ate(w)
        t = time.perf_counter()
        k = next((i for i in range(w.count()) if L.norm(w.itemText(i)).startswith(L.norm(item))), -1)
        if k < 0:
            raise NaoAchou(f"{rotulo}: {item} (itens: {[w.itemText(i) for i in range(w.count())][:12]})")
        self._clicar(w)
        w.hidePopup()
        self._com_vigia(lambda: w.setCurrentIndex(k))
        w.activated.emit(k)
        self.pe()
        return self._registrar("escolher", w, f"{rotulo}: {item}", (time.perf_counter() - t) * 1000,
                               cliques=2 + rol, rolagens=rol, opcoes_lista=w.count())

    def marcar(self, rotulo: str, ligado: bool = True, raiz=None):
        w = self.achar(rotulo, (QCheckBox, QRadioButton), raiz)
        if w.isChecked() == ligado:
            return None
        return self.botao(rotulo, raiz=raiz, w=w)

    def botao(self, rotulo: str, raiz=None, w: QWidget | None = None, acao: str = "botao"):
        w = w or self.achar(rotulo, (QAbstractButton,), raiz)
        rol = self._rolar_ate(w)
        pre = self.antes(w)
        pos = None
        if isinstance(w, (QCheckBox, QRadioButton)) and not w.text().strip():
            pos = QPoint(7, w.height() // 2)                   # só a caixinha é clicável: o rótulo fica à parte
            x, y = pre["geo"][:2]
            pre["geo"] = (x, y + w.height() // 2 - 7, 14, 14)
            self.achado("rotulo_nao_clicavel", f"'{rotulo}': caixa de marcar sem texto próprio — clicar no rótulo "
                                               "não marca; alvo de 14 px")
        t = time.perf_counter()
        self._com_vigia(lambda: self._clicar(w, pos))
        self.pe()
        return self._registrar(acao, w, rotulo, (time.perf_counter() - t) * 1000, cliques=1 + rol, rolagens=rol,
                               pre=pre)

    def ok(self, raiz=None):
        """✓ do PropertyManager (botão 'OK (Enter)' no cabeçalho do painel aberto) ou OK do diálogo."""
        r = raiz or self.raiz_dialogo or self.j.pilha.currentWidget()
        hist = len(getattr(self.j.esb, "historico", []) or [])
        bb = r.findChild(QDialogButtonBox) if r.isWindow() else None
        b = next((x for x in bb.buttons() if bb.buttonRole(x) in (QDialogButtonBox.AcceptRole,
                                                                   QDialogButtonBox.YesRole)), None) if bb else None
        p = self.botao(b.text() if b is not None else "OK", raiz=r, w=b, acao="ok")
        if self.raiz_dialogo is None and len(getattr(self.j.esb, "historico", []) or []) == hist:
            self.achado("sem_desfazer", f"✓ em '{p['painel']}' não criou ponto de desfazer (Ctrl+Z não volta)")
        return p

    def item_lista(self, lista: str, texto: str, raiz=None, duplo: bool = False):
        lw = self.achar(lista, (QListWidget,), raiz)
        it = next((lw.item(i) for i in range(lw.count()) if L.norm(lw.item(i).text()).startswith(L.norm(texto))),
                  None)
        if it is None:
            raise NaoAchou(f"{lista}: {texto}")
        r = lw.visualItemRect(it)
        t = time.perf_counter()
        fn = QTest.mouseDClick if duplo else QTest.mouseClick
        self._com_vigia(lambda: fn(lw.viewport(), Qt.LeftButton, Qt.NoModifier, r.center()))
        self.pe()
        g = lw.viewport().mapToGlobal(r.topLeft())
        return self._registrar("item_lista", lw, f"{lista}: {texto}", (time.perf_counter() - t) * 1000,
                               cliques=2 if duplo else 1, geo=(g.x(), g.y(), r.width(), r.height()),
                               opcoes=lw.count())

    def tecla(self, tecla, alvo: QWidget | None = None, nome: str = ""):
        w = alvo or QApplication.focusWidget() or self.j
        t = time.perf_counter()
        self._com_vigia(lambda: QTest.keyClick(w, tecla))
        self.pe()
        return self._registrar("tecla", w, nome or str(tecla), (time.perf_counter() - t) * 1000, teclas=1)
