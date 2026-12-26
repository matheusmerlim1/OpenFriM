"""Coletor de lixo cíclico só na linha da tela (rodada 36 de tempo, 25/dez).

Travamento do relatório na plataforma nativa (usuário simulado andaime, 1 em ~27 rodadas): os documentos em 2º plano
(interface/janela/relatorio_fundo) alocam muito e o coletor automático do Python rodava NA LINHA DE FUNDO. Ele solta
lixo cíclico de qualquer linha — no relatório, objetos do VTK/Qt da vista (ex.: o estilo de interação trocado,
InteractorStyleRubberBandPick) — e o destrutor deles, feito fora da linha da tela, espera a tela, que estava no
Render da vista (temporizador do pyvistaqt) esperando o GIL da linha de fundo: as duas paradas, CPU em 0, .pptx
nunca gravado (pilhas do faulthandler: fundo dentro do import do python-pptx, tela em pyvista render()).

Como no pyqtgraph (GarbageCollector): a coleta automática fica desligada e um QTimer da linha da tela coleta pelas
mesmas regras do Python (limiares de cada geração, gc.get_count continua contando com o coletor desligado). A
coleta completa (geração 2) espera um intervalo proporcional ao tempo da última — no automático o Python também a
adia (só com 25 % de objetos novos). Fases que pararam o coletor (nucleo.sem_gc) continuam sem coleta: o timer não
coleta enquanto alguma está aberta (em qualquer linha). Nada muda no que o programa calcula."""
from __future__ import annotations

import gc
import time

from PySide6.QtCore import QObject, QTimer

INTERVALO_MS = 250            # a tela parada coleta 4× por segundo (o automático coleta a cada ~700 alocações)
FATOR_COMPLETA = 20.0         # coleta completa no máximo a cada 20× a duração da anterior (≥ MIN_COMPLETA_S)
MIN_COMPLETA_S = 2.0


class ColetorTela(QObject):
    """Coleta do lixo cíclico pelo QTimer (linha da tela); gc automático desligado enquanto existir."""

    def __init__(self, pai, intervalo_ms: int = INTERVALO_MS):
        super().__init__(pai)
        self.ligado_antes = gc.isenabled()
        self.limiares = gc.get_threshold()
        self.ultima_completa, self.dur_completa = time.perf_counter(), 0.0
        self.coletas = [0, 0, 0]                       # por geração (conferência nos testes)
        gc.disable()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.coletar)
        self.timer.start(intervalo_ms)

    def coletar(self) -> int:
        """As gerações que o Python coletaria agora (limiares); devolve quantos objetos soltou."""
        from nucleo.sem_gc import parado
        if parado():                                   # fase pesada em curso (nucleo.sem_gc): como antes, sem coleta
            return 0
        t0, t1, t2 = self.limiares
        n0, n1, n2 = gc.get_count()
        if t0 <= 0 or n0 <= t0:                        # como o automático: só depois de t0 alocações
            return 0
        agora = time.perf_counter()
        if n2 > t2 and agora - self.ultima_completa >= max(MIN_COMPLETA_S, FATOR_COMPLETA * self.dur_completa):
            n = gc.collect(2)
            fim = time.perf_counter()
            self.ultima_completa, self.dur_completa = fim, fim - agora
            self.coletas[2] += 1
            return n
        g = 1 if n1 > t1 else 0
        self.coletas[g] += 1
        return gc.collect(g)

    def soltar(self) -> None:
        """Para o timer e devolve o coletor automático como estava."""
        self.timer.stop()
        if self.ligado_antes:
            gc.enable()


def instalar(app) -> ColetorTela:
    """Uma vez por aplicação (QApplication): o coletor passa para a linha da tela. Devolve o já instalado."""
    c = getattr(app, "_coletor_tela", None)
    if c is None:
        c = ColetorTela(app)
        app._coletor_tela = c
    return c


def soltar(app) -> None:
    """Desfaz instalar (usuários simulados na suíte de testes: o processo continua depois da janela)."""
    c = app.__dict__.pop("_coletor_tela", None) if hasattr(app, "__dict__") else None
    if c is not None:
        c.soltar()
