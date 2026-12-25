"""Rodada 33 de tempo — janela fechada solta a memória: cada Janela punha um sys.excepthook novo que guardava o aviso
dela (e a janela) e o gancho anterior (_anterior) — uma corrente que segurava toda janela já aberta no processo, com
modelo, rodadas e objetos do VTK (num lote de 66 arquivos de teste: 38 janelas e 40 projetos vivos no fim, ~2,4 GB
reservados; a suíte caía no teto do limitador sem mensagem). Agora há um gancho só, com os avisos por referência
fraca; o erro continua indo para a janela mais nova aberta.

Outras duas correntes do mesmo tipo: (1) QTimer.singleShot(ms, contexto, função) com o contexto apagado antes do
disparo — o PySide 6.12 nunca solta a função (a janela da análise F5 ficava presa pelo ajuste das docas, 0 ms);
agora interface.temporizador.depois (temporizador filho do contexto); (2) painéis do esboço postos na pilha só
quando abertos (escolher plano, Plano, ferramentas de soldagem, Chapa) ficavam sem dono, com lambdas que seguravam
o controle do esboço e a janela — apagados junto com a janela."""
import ast
import gc
import os
import sys
import weakref

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _apagar(j):
    from PySide6.QtCore import QCoreApplication, QEvent
    j.modificado = False
    j.close()
    j.deleteLater()
    for _ in range(2):                                             # 2ª passada: painéis soltos apagados com a janela
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def test_janela_fechada_nao_fica_presa_no_gancho(app):
    from interface.app import Janela
    j1 = Janela(fora_da_tela=True)
    gancho = sys.excepthook
    j2 = Janela(fora_da_tela=True)
    assert sys.excepthook is gancho and getattr(gancho, "_openfrim", False)     # um gancho só
    ref = weakref.ref(j1)
    _apagar(j1)
    del j1
    gc.collect()
    assert ref() is None, [type(r).__name__ for r in gc.get_referrers(ref())]
    _apagar(j2)


def test_erro_vai_para_a_janela_mais_nova(app, monkeypatch):
    from interface import erros_ui
    from interface.app import Janela
    from nucleo import registro_erros as R
    j1 = Janela(fora_da_tela=True)
    j2 = Janela(fora_da_tela=True)
    avisados = []
    monkeypatch.setattr(erros_ui.Aviso, "__call__", lambda self, reg: avisados.append(id(self.j)))
    monkeypatch.setattr(R, "registrar", lambda *a, **k: {"tipo": "ValueError"})
    monkeypatch.setattr(sys, "__excepthook__", lambda *a: None)
    try:
        raise ValueError("x")
    except ValueError as e:
        sys.excepthook(type(e), e, e.__traceback__)
    assert avisados == [id(j2)]
    _apagar(j2)
    del j2
    gc.collect()
    try:
        raise ValueError("y")
    except ValueError as e:
        sys.excepthook(type(e), e, e.__traceback__)
    assert avisados[-1] == id(j1)                                 # a mais nova ainda viva
    _apagar(j1)


def test_depois_solta_a_funcao_com_o_contexto_apagado(app):
    from PySide6.QtCore import QCoreApplication, QEvent, QObject, QTimer
    from interface.temporizador import depois

    class Peso:
        pass

    def caso(agendar):
        o, peso = QObject(), Peso()
        ref = weakref.ref(peso)
        agendar(o, (lambda x: (lambda: x))(peso))
        del peso
        o.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        for _ in range(3):
            app.processEvents()
        gc.collect()
        return ref() is None
    assert caso(lambda o, f: depois(0, o, f))
    assert not caso(lambda o, f: QTimer.singleShot(0, o, f))      # o defeito do PySide (se mudar, o teste avisa)
    chamou = []
    o = QObject()
    depois(0, o, lambda: chamou.append(1))
    for _ in range(3):
        app.processEvents()
    assert chamou == [1] and o.findChildren(QTimer) == []          # dispara uma vez e o temporizador some


def test_nenhum_singleshot_com_contexto():
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    achados = []
    for pasta in ("interface", "nucleo"):
        for dp, _, arqs in os.walk(os.path.join(raiz, pasta)):
            for a in (x for x in arqs if x.endswith(".py")):
                p = os.path.join(dp, a)
                for n in ast.walk(ast.parse(open(p, encoding="utf-8").read())):
                    if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                            and n.func.attr == "singleShot" and len(n.args) == 3):
                        achados.append(f"{os.path.relpath(p, raiz)}:{n.lineno}")
    assert achados == [], "use interface.temporizador.depois"


def test_janela_com_analise_e_esboco_e_solta(app, tmp_path):
    from interface.app import Janela
    from nucleo import modelos_prontos as MP
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    j._em_segundo_plano = lambda f, fim, *a, **kw: fim(f(*a, **kw))
    sap = MP.gerar("portico", {})
    j._carregar(Projeto(tmp_path / "p.$2k", tmp_path / "t", sap))

    def escolher(d):
        d.marcar(d.nomes()[:1])
        d.cb_motor.setCurrentIndex(d.cb_motor.findData("interno"))
        d._ok()
        return True
    assert j.rodar(escolher)                                       # F5: docas da direita (temporizador de 0 ms)
    ref = weakref.ref(j)
    _apagar(j)
    del j
    gc.collect()
    assert ref() is None


def test_suite_com_openblas_limitado_como_o_programa():
    """conftest chama blas_threads.limitar() antes do 1º numpy (o programa faz o mesmo em interface/app.py): com 20
    núcleos o numpy e o scipy comprometiam ~1,3 GB sem uso, metade do teto do limitador da suíte."""
    from nucleo import blas_threads as BT
    n = os.environ.get(BT.VARIAVEL)
    assert n is not None if (os.cpu_count() or 1) > BT.TETO else True
    assert n is None or int(n) <= max(BT.TETO, os.cpu_count() or 1)
