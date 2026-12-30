"""Aviso de atualização: procura no GitHub em segundo plano ao abrir e, se houver versão nova, pergunta ao usuário
mostrando numa caixa de log todas as alterações (commits) da atualização."""
from __future__ import annotations

import subprocess
import sys
import threading

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout)

from nucleo import atualizacao as A


class Procurador(QObject):
    """Roda A.procurar() numa thread (a janela não trava sem rede) e devolve o Resultado pelo sinal.

    Sem pai (25/dez): filho da janela, ele era apagado junto com ela enquanto a thread ainda podia emitir (a resposta
    do GitHub chega segundos depois) — emitir num objeto que o Qt está destruindo em outra linha é acesso a memória
    liberada. A thread segura o objeto Python (e o C++, dono do Python) até emitir; quem recebe é um método da janela,
    que o Qt desliga quando ela é apagada."""
    achou = Signal(object)

    def iniciar(self, procurar=None):
        procurar = procurar or A.procurar
        threading.Thread(target=self._rodar, args=(procurar,), daemon=True).start()

    def _rodar(self, procurar):
        res = procurar()
        try:
            self.achou.emit(res)
        except RuntimeError:                         # objeto já destruído (fim do programa): ninguém espera a resposta
            pass


class DialogoAtualizacao(QDialog):
    ATUALIZAR, DEPOIS, IGNORAR = "atualizar", "depois", "ignorar"

    def __init__(self, pai, res: A.Resultado, clone: bool | None = None):
        super().__init__(pai)
        self.res = res
        self.clone = A.eh_clone() if clone is None else clone
        self.escolha = self.DEPOIS
        self.atualizou = False
        self.setWindowTitle("Atualização do OpenFriM")
        self.resize(720, 460)
        v = QVBoxLayout(self)
        n = len(res.alteracoes)
        self.lb = QLabel(f"<b>Há uma versão nova do OpenFriM</b> — {n} alteração(ões) desde a sua versão "
                         f"({(res.local or 'desconhecida')[:7]} → {(res.remoto or '')[:7]}).<br>"
                         "Deseja atualizar agora? Abaixo, tudo o que muda:")
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        self.log = QPlainTextEdit(A.texto_log(res.alteracoes))
        self.log.setReadOnly(True)
        self.log.setLineWrapMode(QPlainTextEdit.NoWrap)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        self.log.setFont(f)
        v.addWidget(self.log, 1)
        h = QHBoxLayout()
        self.bt_ignorar = QPushButton("Ignorar esta versão")
        self.bt_depois = QPushButton("Agora não")
        self.bt_atualizar = QPushButton("Atualizar agora" if self.clone or A.instalado_pelo_instalador()
                                        else "Baixar a versão nova")
        self.bt_reiniciar = QPushButton("Reiniciar o programa")
        self.bt_reiniciar.hide()
        self.bt_atualizar.setDefault(True)
        h.addWidget(self.bt_ignorar)
        h.addStretch(1)
        for b in (self.bt_depois, self.bt_atualizar, self.bt_reiniciar):
            h.addWidget(b)
        v.addLayout(h)
        self.bt_ignorar.clicked.connect(lambda: self._fim(self.IGNORAR))
        self.bt_depois.clicked.connect(lambda: self._fim(self.DEPOIS))
        self.bt_atualizar.clicked.connect(self.atualizar)
        self.bt_reiniciar.clicked.connect(self.reiniciar)

    def _fim(self, escolha):
        self.escolha = escolha
        self.accept() if escolha != self.DEPOIS else self.reject()

    def _assinatura_ok(self, conferir=None) -> bool:
        """Atualização assinada (r64): pacote sem a assinatura oficial não é instalado — avisa e fica como está."""
        motivo = (conferir or A.conferir_release)()
        if motivo is None:
            return True
        from PySide6.QtWidgets import QMessageBox
        from nucleo.idioma import formatar, t
        self.log.appendPlainText("\n" + formatar("Atualização recusada: {}. Nada foi instalado.", t(motivo)))
        if self.isVisible():
            QMessageBox.warning(self, "Atualização do OpenFriM",
                                formatar("Atualização recusada: {}. Nada foi instalado.", t(motivo)))
        return False

    def atualizar(self, aplicar=None, conferir=None):
        self.escolha = self.ATUALIZAR
        if not self.clone and A.instalado_pelo_instalador():
            pai = self.parent()
            if pai is not None and hasattr(pai, "_descartar_ok") and not pai._descartar_ok():
                return
            if not self._assinatura_ok(conferir):
                return
            if A.chamar_instalador():                          # ele espera o programa fechar, troca e abre de novo
                self.accept()
                if pai is not None:
                    pai.modificado = False
                    pai.close()
                return
        if not self.clone:
            QDesktopServices.openUrl(QUrl(A.DOWNLOAD))
            self.accept()
            return
        self.bt_atualizar.setEnabled(False)
        self.log.appendPlainText("\n" + "─" * 60 + "\nAtualizando (git pull)…")
        self.repaint()
        ok, saida = (aplicar or A.aplicar)()
        self.log.appendPlainText(saida)
        if ok:
            self.atualizou = True
            self.log.appendPlainText("\nAtualizado. Reinicie o programa para usar a versão nova "
                                     "(se requirements.txt mudou: pip install -r requirements.txt).")
            self.bt_reiniciar.show()
            self.bt_depois.setText("Fechar")
        else:
            self.log.appendPlainText("\nA atualização não foi aplicada (veja acima).")
            self.bt_atualizar.setEnabled(True)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def reiniciar(self):
        pai = self.parent()
        if pai is not None and hasattr(pai, "_descartar_ok") and not pai._descartar_ok():
            return
        subprocess.Popen([sys.executable, "-P", str(A.raiz_programa() / "opensees_interface.py")],
                         cwd=str(A.raiz_programa()))
        if pai is not None:
            pai.modificado = False
            pai.close()
        self.accept()


def mostrar_resultado(pai, res: A.Resultado, cfg=None, manual: bool = False, exec_=True):
    """Decide o que mostrar: nada (automático sem novidade/erro ou versão ignorada), aviso (manual) ou o diálogo."""
    from PySide6.QtWidgets import QMessageBox
    ignorada = cfg.value("atualizacao/ignorar", "") if cfg is not None else ""
    if not res.ha_nova or (not manual and res.remoto == ignorada):
        if manual:
            txt = res.erro or "Você já está na versão mais recente do OpenFriM."
            QMessageBox.information(pai, "Atualização do OpenFriM", txt)
        return None
    d = DialogoAtualizacao(pai, res)
    if exec_:
        d.exec()
        if d.escolha == d.IGNORAR and cfg is not None:
            cfg.setValue("atualizacao/ignorar", res.remoto)
    return d
