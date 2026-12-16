"""Título no alto da vista 3D editável (pedido de 16/dez: "permita dar um duplo clique nos textos aqui e editar o que
está escrito"). Duplo clique no título abre um campo sobre ele: Enter grava, Esc cancela, texto vazio (ou igual ao
automático) volta ao automático; botão direito no título › "Voltar ao título automático".

O título digitado substitui o automático NAQUELA vista e vale também no Print da janela, nas figuras e no relatório
(todos usam o cabeçalho que o desenhar escreve). Fica guardado NO MODELO (m.titulos_vista, gravado no projeto —
nucleo/titulos_vista.py; arquivo antigo abre sem títulos; editar marca o projeto como modificado), com a
chave (o que se mostra, combinação) — a combinação só entra quando o título automático a cita (ex. "Cargas — DEAD"):
"Modelo — cor por perfil" vale para qualquer combinação; "Cargas — DEAD" editado não aparece em "Cargas — LIVE"."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QLineEdit, QMenu


class EditorTitulo(QLineEdit):
    """Campo sobre o título: Enter = gravar; Esc = cancelar; perder o foco = gravar."""
    gravar = Signal(str)
    cancelar = Signal()

    def __init__(self, pai):
        super().__init__(pai)
        self.setObjectName("editor_titulo_vista")
        self.setToolTip("Enter grava · Esc cancela · apague tudo e dê Enter para voltar ao título automático")
        self._fechado = True

    def abrir(self, texto: str, x: int, y: int, largura_max: int):
        """Mostra com o texto selecionado no ponto (x, y) do pai; a largura cabe o texto inteiro (até largura_max)."""
        self._fechado = False
        self.setText(texto)
        fm = self.fontMetrics()
        self.resize(int(max(260, min(largura_max, fm.horizontalAdvance(texto) + 28))), fm.height() + 10)
        self.move(x, y)
        self.show()
        self.raise_()
        self.setFocus(Qt.MouseFocusReason)
        self.selectAll()

    def _fechar(self, gravar: bool):
        if self._fechado:
            return
        self._fechado = True
        self.hide()
        if gravar:
            self.gravar.emit(self.text())
        else:
            self.cancelar.emit()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            return self._fechar(False)
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
            return self._fechar(True)
        super().keyPressEvent(ev)

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        self._fechar(True)


class TituloVistaMixin:
    """Título da vista: substituição pelo texto do usuário, duplo clique, menu do botão direito (parte de Janela)."""

    def _titulos(self) -> dict:
        """Títulos editados do modelo aberto (sem modelo: dicionário da sessão)."""
        proj = getattr(self, "proj", None)
        if proj is not None and getattr(proj, "sap", None) is not None:
            from nucleo.titulos_vista import titulos
            return titulos(proj.sap)
        if not hasattr(self, "_titulos_sessao"):
            self._titulos_sessao = {}
        return self._titulos_sessao

    def _chave_titulo(self, auto: str) -> tuple:
        combo = self.cb_combo.currentText()
        return self.cb_vista.currentText(), (combo if combo and combo in (auto or "") else "")

    def titulo_vista(self, cab: str, pl=None) -> str:
        """O título que vai para o alto da vista: o do usuário, se houver para esta vista, senão o automático."""
        if pl is None or pl is self.vista:
            self._cab_auto = cab
        if not cab:                                              # esboço: o alto da vista fica vazio (SW)
            return cab
        return self._titulos().get(self._chave_titulo(cab)) or cab

    def titulo_personalizado(self) -> str | None:
        """Texto do usuário da vista atual (None = automático)."""
        return self._titulos().get(self._chave_titulo(getattr(self, "_cab_auto", "")))

    def _caixa_titulo(self) -> tuple | None:
        """(x0, x1, y0, y1) do título na vista, em pixels do VTK (origem embaixo), ou None sem título."""
        ator = self.vista.renderer.actors.get("cabecalho")
        if ator is None or not getattr(self, "_cab_atual", ""):
            return None
        ren = self.vista.renderer
        bb = [0.0] * 4
        ator.GetBoundingBox(ren, bb)                             # relativa ao ponto de ancoragem do texto
        ax, ay = ator.GetPositionCoordinate().GetComputedDisplayValue(ren)
        return (ax + bb[0], ax + bb[1], ay + bb[2], ay + bb[3]) if bb[1] > bb[0] and bb[3] > bb[2] else None

    def titulo_sob(self, x, y, folga: float = 4.0) -> bool:
        """O ponto (pixels do VTK) está sobre o título da vista?"""
        bb = self._caixa_titulo()
        return bb is not None and bb[0] - folga <= x <= bb[1] + folga and bb[2] - folga <= y <= bb[3] + folga

    def clique_titulo(self, obj) -> bool:
        """Clique da vista (observador do VTK): sobre o título, o clique é dele (não gira nem seleciona barra) e o
        duplo clique abre a edição. Fora do título devolve False e o clique segue como antes."""
        x, y = obj.GetEventPosition()
        if not self.titulo_sob(x, y):
            return False
        if getattr(obj, "GetRepeatCount", lambda: 0)():
            self.editar_titulo_vista()
        return True

    def editar_titulo_vista(self) -> EditorTitulo | None:
        """Abre o campo de edição sobre o título (texto atual selecionado)."""
        bb = self._caixa_titulo()
        if bb is None:
            return None
        ed = getattr(self, "ed_titulo", None)
        if ed is None:
            ed = self.ed_titulo = EditorTitulo(self.vista)
            ed.gravar.connect(self.gravar_titulo_vista)
            ed.cancelar.connect(lambda: self.log("Título da vista: edição cancelada."))
        v = self.vista
        dpr = v.devicePixelRatioF() or 1.0
        x, y = int(bb[0] / dpr), int(max(0.0, v.height() - bb[3] / dpr - 4))
        ed.abrir(self._cab_atual, x, y, max(260, v.width() - x - 8))
        return ed

    def gravar_titulo_vista(self, texto: str):
        """Texto do usuário para a vista atual; vazio ou igual ao automático = volta ao automático."""
        auto = getattr(self, "_cab_auto", "") or ""
        texto = " ".join(texto.split())
        if not texto or texto == auto:
            return self.titulo_automatico()
        self._titulos()[self._chave_titulo(auto)] = texto
        self._titulo_mudou()
        self.log(f"Título da vista: \"{texto}\" (botão direito no título › Voltar ao título automático).")
        self.desenhar()

    def titulo_automatico(self):
        """Volta a vista atual ao título gerado pelo programa."""
        if self._titulos().pop(self._chave_titulo(getattr(self, "_cab_auto", "")), None):
            self.log("Título da vista: automático.")
            self._titulo_mudou()
        self.desenhar()

    def _titulo_mudou(self):
        """O título vai no projeto: marca como modificado (Salvar grava)."""
        self.modificado = True
        if hasattr(self, "_titulo"):
            self._titulo()

    def menu_titulo(self) -> QMenu:
        """Menu do botão direito sobre o título."""
        m = QMenu(self)
        m.addAction("Editar título…", self.editar_titulo_vista)
        a = m.addAction("Voltar ao título automático", self.titulo_automatico)
        a.setEnabled(self.titulo_personalizado() is not None)
        return m

    def direito_no_titulo(self, x, y) -> bool:
        """Botão direito solto sobre o título: abre o menu dele."""
        if not self.titulo_sob(x, y):
            return False
        self.menu_titulo().popup(QCursor.pos())
        return True
