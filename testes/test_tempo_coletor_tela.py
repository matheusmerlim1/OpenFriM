"""Tempo r36: travamento do relatório na plataforma nativa — o coletor de lixo cíclico rodava na linha de fundo dos
documentos e soltava objetos do VTK/Qt da tela, cujo destrutor esperava a tela (parada no Render da vista, esperando
o GIL da linha de fundo). Agora (interface.coletor_tela, como o GarbageCollector do pyqtgraph) a coleta automática
fica desligada e um QTimer coleta na linha da tela: lixo feito por uma linha de fundo que aloca muito NÃO é solto
nela; a tela o solta; fases sem coletor (nucleo.sem_gc), em qualquer linha, continuam sem coleta."""
import gc
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from interface import coletor_tela as CT
from nucleo.sem_gc import parado, sem_gc
from testes.test_simulacoes import app  # noqa: F401


class _Lixo:
    """Ciclo que anota em que linha foi solto."""

    def __init__(self, onde: list):
        self.onde, self.eu = onde, self

    def __del__(self):
        self.onde.append(threading.current_thread() is threading.main_thread())


@pytest.fixture
def coletor(app):  # noqa: F811
    antes = gc.isenabled()
    c = CT.instalar(app)
    try:
        yield c
    finally:
        CT.soltar(app)
        assert gc.isenabled() == antes


def _esperar(cond, s=5.0):
    fim = time.perf_counter() + s
    while not cond() and time.perf_counter() < fim:
        QApplication.processEvents()
        time.sleep(0.01)
    return cond()


def test_lixo_da_linha_de_fundo_e_solto_na_tela(coletor):
    assert not gc.isenabled() and CT.instalar(QApplication.instance()) is coletor   # uma vez por aplicação
    onde: list = []

    def fundo():
        for _ in range(50):
            _Lixo(onde)
        for _ in range(200_000):                     # aloca muito: com o coletor automático ele rodaria aqui
            a, b = [], []
            a.append(b)
            b.append(a)
    th = threading.Thread(target=fundo)
    th.start()
    th.join()
    assert onde == []                                # nada solto na linha de fundo
    assert _esperar(lambda: len(onde) >= 50)
    assert all(onde) and sum(coletor.coletas) > 0


def test_estilo_do_vtk_trocado_na_tela_e_solto_na_tela(coletor):
    """O caso do travamento: o estilo de interação trocado (lixo cíclico com o objeto do VTK) não é solto pela
    linha de fundo que aloca muito (no relatório: o python-pptx), e sim pela tela."""
    import weakref
    import pyvista as pv
    pl = pv.Plotter(off_screen=True)
    try:
        pl.enable_rubber_band_style()
        onde: list = []
        r = weakref.ref(pl.iren.style, lambda _r: onde.append(threading.current_thread() is threading.main_thread()))
        pl.enable_trackball_style()                  # o anterior vira lixo cíclico
        assert r() is not None

        def fundo():
            for _ in range(200_000):
                a, b = [], []
                a.append(b)
                b.append(a)
        th = threading.Thread(target=fundo)
        th.start()
        th.join()
        assert onde == [] and r() is not None
        assert _esperar(lambda: r() is None) and onde == [True]
    finally:
        pl.close()


def test_fase_sem_coletor_em_outra_linha_segura_a_coleta(coletor):
    dentro, sair = threading.Event(), threading.Event()

    def fase():
        with sem_gc():
            dentro.set()
            sair.wait(5)
    th = threading.Thread(target=fase)
    th.start()
    dentro.wait(5)
    try:
        assert parado()
        for _ in range(5000):
            _Lixo([])
        assert coletor.coletar() == 0               # fase aberta: não coleta
    finally:
        sair.set()
        th.join()
    assert not parado() and not gc.isenabled()       # a fase não religou o automático
    assert coletor.coletar() > 0


def test_coleta_completa_espacada(coletor):
    coletor.ultima_completa = time.perf_counter() - 100
    gc.collect()

    def rodada():
        for _ in range(coletor.limiares[0] + 10):
            _Lixo([])
        coletor.coletar()
    for _ in range(2000):                            # até as gerações 1 e 2 passarem dos limiares
        rodada()
        if coletor.coletas[2]:
            break
    assert coletor.coletas[2] == 1 and coletor.coletas[1] >= 1
    for _ in range(300):                             # logo depois: a completa espera o intervalo (≥ 2 s)
        rodada()
    assert coletor.coletas[2] == 1


def test_programa_e_usuario_simulado_instalam():
    raiz = Path(__file__).resolve().parent.parent
    assert "coletor_tela.instalar(app)" in (raiz / "interface" / "app.py").read_text(encoding="utf-8")
    ex = (raiz / "testes" / "usuarios" / "executar.py").read_text(encoding="utf-8")
    assert "coletor_tela.instalar(app)" in ex and "coletor_tela.soltar(app)" in ex
