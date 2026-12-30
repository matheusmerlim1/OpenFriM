"""Ao abrir o executável: confere em 2º plano o manifesto assinado dos arquivos do programa
(nucleo/seguranca/integridade.py). Arquivo alterado ou manifesto sem assinatura válida → aviso na janela e no log
(o programa continua: o aviso pede reinstalar pela página oficial). Rodando do clone do git: nada a conferir."""
from __future__ import annotations

import sys
import threading

from PySide6.QtCore import QObject, Signal, Slot


class Conferidor(QObject):
    """Sem pai (como o Procurador da atualização): a thread segura o objeto até emitir."""
    terminou = Signal(object)

    def iniciar(self, raiz, conferir=None):
        from nucleo.seguranca import integridade as INT
        conferir = conferir or INT.conferir
        threading.Thread(target=self._rodar, args=(conferir, raiz), daemon=True).start()

    def _rodar(self, conferir, raiz):
        res = conferir(raiz)
        try:
            self.terminou.emit(res)
        except RuntimeError:
            pass


class _Receptor(QObject):
    """Filho da janela: o Qt desliga o sinal quando ela é apagada (nada de aviso sobre janela destruída)."""

    def __init__(self, j, mostrar_caixa: bool):
        super().__init__(j)
        self.j, self.caixa = j, mostrar_caixa

    @Slot(object)
    def receber(self, res):
        if res.ok or getattr(self.j, "_fechada", False):
            return
        from nucleo.idioma import formatar
        txt = formatar("Arquivos do OpenFriM alterados ou corrompidos ({}). Reinstale pela página oficial do "
                       "programa.", "; ".join(res.problemas[:5]))
        if hasattr(self.j, "log"):
            self.j.log(txt)
        if self.caixa:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self.j, "OpenFriM", txt)


def instalar(j, raiz=None, conferir=None, mostrar_caixa: bool = True):
    """Começa a conferência (só no executável, ou com raiz dada). Devolve o Conferidor (testes) ou None."""
    if raiz is None:
        if not getattr(sys, "frozen", False):
            return None
        from nucleo.atualizacao import raiz_programa
        raiz = raiz_programa()
    rec = _Receptor(j, mostrar_caixa)
    c = Conferidor()
    c.terminou.connect(rec.receber)
    j._integridade = (c, rec)
    c.iniciar(raiz, conferir)
    return c
