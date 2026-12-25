"""Registro de erros na interface: gancho que anota todo erro não tratado (inclusive dentro de botões/slots do Qt) e
avisa sem travar o trabalho; janela ⚙ › Registro de erros, que lista os erros agrupados, com o detalhe para corrigir."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
                               QPushButton, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from nucleo import registro_erros as R
from interface.temporizador import depois


class _Ponte(QObject):
    """O erro pode vir de uma thread: o aviso vai para a thread da janela por sinal."""
    houve = Signal(dict)


class Aviso:
    """Depois de anotar, avisa na janela: mensagem na barra de estado sempre; caixa só na 1ª vez de cada defeito
    na sessão (o mesmo erro repetido não vira enxurrada de janelas)."""

    def __init__(self, janela):
        self.j = janela
        self.vistos: set[str] = set()
        self.ponte = _Ponte()
        self.ponte.houve.connect(self._mostrar)
        self.caixas = os.environ.get("QT_QPA_PLATFORM") != "offscreen"     # testes: sem caixa modal

    def __call__(self, reg: dict | None):
        if reg:
            self.ponte.houve.emit(reg)

    def _mostrar(self, reg: dict):
        j = self.j
        txt = f"Erro registrado ({reg.get('tipo')}: {reg.get('mensagem', '')[:120]}) — ⚙ › Registro de erros"
        try:
            j.txt_log.appendPlainText(txt)
            j.statusBar().showMessage(txt, 30000)
        except Exception:  # noqa: BLE001 — janela já fechando
            return
        a = reg.get("assinatura")
        if a in self.vistos or not self.caixas:
            self.vistos.add(a)
            return
        self.vistos.add(a)
        depois(0, j, lambda: self._caixa(reg))   # preso à janela

    def _caixa(self, reg: dict):
        cx = QMessageBox(QMessageBox.Warning, "Erro no OpenFriM",
                         f"Aconteceu um erro e ele foi anotado no registro para ser corrigido:\n\n"
                         f"{reg.get('tipo')}: {reg.get('mensagem', '')[:400]}\n\nO programa continua; se algo ficou "
                         f"estranho, salve com outro nome e reabra.", parent=self.j)
        ver = cx.addButton("Ver registro…", QMessageBox.ActionRole)
        cx.addButton(QMessageBox.Ok)
        cx.exec()
        if cx.clickedButton() is ver:
            DialogoErros(self.j).exec()


_avisos: list = []          # referências fracas aos avisos das janelas abertas (a mais nova por último)


def instalar(janela) -> Aviso:
    """Liga o registro global (nucleo) e o aviso na janela. Chamado uma vez, ao abrir a janela.

    Um gancho só no processo (r33, 25/dez): antes cada janela punha um gancho novo que guardava o aviso dela (e a
    janela) e o gancho anterior em _anterior — uma corrente que segurava TODA janela já aberta, com modelo,
    resultados e objetos do VTK, até o fim do processo (a suíte de testes chegava a ~2,8 GB e caía no teto do
    limitador). Agora o gancho guarda os avisos por referência fraca e avisa a janela mais nova ainda viva, como
    antes (o gancho da janela mais nova era o único chamado)."""
    import weakref
    aviso = Aviso(janela)
    _avisos[:] = [r for r in _avisos if r() is not None] + [weakref.ref(aviso)]
    if not getattr(sys.excepthook, "_openfrim", False):
        R.instalar()
        sys.excepthook = _gancho
    return aviso


def _gancho(tipo, exc, tb):
    """sys.excepthook do OpenFriM: registra, mostra no console e avisa a janela mais nova ainda aberta."""
    if issubclass(tipo, KeyboardInterrupt):
        return sys.__excepthook__(tipo, exc, tb)
    reg = R.registrar(exc, "não tratado", tb=tb)
    sys.__excepthook__(tipo, exc, tb)                 # também no console (quem roda pelo python vê)
    aviso = next((a for a in (r() for r in reversed(_avisos)) if a is not None), None)
    if aviso is not None:
        aviso(reg)


_gancho._openfrim = True


class DialogoErros(QDialog):
    """Lista dos erros anotados: um por defeito (com quantas vezes ocorreu), detalhe com traceback e últimas ações."""

    def __init__(self, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Registro de erros — OpenFriM")
        self.resize(900, 560)
        lay = QVBoxLayout(self)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        lay.addWidget(self.lb)
        sp = QSplitter()
        self.lista = QTreeWidget()
        self.lista.setHeaderLabels(["Vezes", "Erro", "Última", "Origem"])
        self.lista.setRootIsDecorated(False)
        self.lista.currentItemChanged.connect(lambda it, _=None: self._detalhe(it))
        sp.addWidget(self.lista)
        self.det = QPlainTextEdit()
        self.det.setReadOnly(True)
        sp.addWidget(self.det)
        sp.setSizes([420, 480])
        lay.addWidget(sp, 1)
        h = QHBoxLayout()
        for rot, f in (("Copiar relatório", self.copiar), ("Abrir pasta", self.abrir_pasta),
                       ("Limpar registro…", self.limpar)):
            b = QPushButton(rot)
            b.clicked.connect(lambda *_, f=f: f())
            h.addWidget(b)
        h.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        h.addWidget(bb)
        lay.addLayout(h)
        self.carregar()

    def carregar(self):
        self.grupos = R.agrupar()
        self.lista.clear()
        for g in self.grupos:
            it = QTreeWidgetItem([str(g.vezes), f"{g.tipo}: {g.mensagem}"[:160], g.ultima.replace("T", " "), g.origem])
            it.setToolTip(1, f"{g.tipo}: {g.mensagem}")
            self.lista.addTopLevelItem(it)
        for c in (0, 2, 3):
            self.lista.resizeColumnToContents(c)
        n = sum(g.vezes for g in self.grupos)
        self.lb.setText(f"{len(self.grupos)} erro(s) diferente(s), {n} ocorrência(s). Arquivo: {R.caminho()}"
                        if self.grupos else f"Nenhum erro registrado. Arquivo: {R.caminho()}")
        if self.grupos:
            self.lista.setCurrentItem(self.lista.topLevelItem(0))
        else:
            self.det.setPlainText("")

    def _detalhe(self, it):
        if it is None:
            return
        g = self.grupos[self.lista.indexOfTopLevelItem(it)]
        self.det.setPlainText(R.relatorio([g]).split("\n", 1)[1].lstrip())

    def copiar(self):
        QGuiApplication.clipboard().setText(R.relatorio(self.grupos))

    def abrir_pasta(self):
        R.pasta().mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(R.pasta())))

    def limpar(self, confirmar: bool = True):
        if confirmar and QMessageBox.question(self, "Limpar registro",
                                              "Apagar todos os erros anotados (use depois de corrigidos)?") \
                != QMessageBox.Yes:
            return
        R.limpar()
        self.carregar()
