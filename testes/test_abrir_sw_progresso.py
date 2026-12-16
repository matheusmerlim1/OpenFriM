"""Barra de progresso ao abrir do SOLIDWORKS (pedido de 16/dez): percentual que só sobe até 100 %, etapa por extenso
sem corte, barra visível durante e escondida depois; erro no meio → barra escondida e erro no registro; ✗/Esc
cancela a leitura."""
import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import registro_erros as R  # noqa: E402
from testes.test_sldprt_sem_sw import _montagem, _peca  # noqa: E402


@pytest.fixture()
def j(monkeypatch):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    monkeypatch.setattr("nucleo.sw_com.disponivel", lambda: False)
    j = Janela(fora_da_tela=True)
    yield j
    j.modificado = False
    j.close()


def _espiar(j):
    """Guarda, a cada atualização da barra, (valor, visível, texto cabe)."""
    vistos = []
    pg = j._progresso()
    orig = pg.barra.atualizar

    def atualizar(frac, etapa):
        orig(frac, etapa)
        lb = pg.barra.lb
        vistos.append((pg.barra.valor, pg.barra.isVisibleTo(j),
                       lb.minimumWidth() >= lb.fontMetrics().horizontalAdvance(lb.text())))
    pg.barra.atualizar = atualizar
    return vistos


def test_barra_sobe_ate_100_e_some(j, tmp_path, monkeypatch):
    monkeypatch.setattr(j, "_em_segundo_plano", lambda f, fim, *a, **k: fim(f(*a, **k)))
    vistos = _espiar(j)
    j.importar_sw(str(_montagem(tmp_path)), novo=True, vertical="Z")
    assert len(j.proj.sap.barras) >= 2
    fr = [f for f, _ in j._prog.chamadas]
    assert fr and fr == sorted(fr) and fr[-1] == pytest.approx(1.0)
    etapas = [e for _, e in j._prog.chamadas]
    assert any(e.startswith("Lendo peças") for e in etapas) and any("Montando" in e for e in etapas)
    assert "Desenhando" in etapas
    assert vistos and all(v for _, v, _ in vistos) and all(c for *_, c in vistos)      # visível e sem corte
    assert [v for v, *_ in vistos] == sorted(v for v, *_ in vistos) and vistos[-1][0] == 1000
    assert not j._prog.barra.isVisibleTo(j)


def test_leitura_em_outra_thread_atualiza_a_barra(j, tmp_path):
    """Caminho real: leitura numa QThread; o progresso chega à tela por sinal."""
    vistos = _espiar(j)
    app = QtWidgets.QApplication.instance()
    j.importar_sw(str(_peca(tmp_path / "Viga.SLDPRT")), novo=True, vertical="Z")
    t0 = time.time()
    while (j._threads or len(j.proj.sap.barras) == 0) and time.time() - t0 < 30:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    assert len(j.proj.sap.barras) == 1
    assert vistos and vistos[-1][0] == 1000 and not j._prog.barra.isVisibleTo(j)


def test_erro_no_meio_esconde_a_barra_e_registra(j, tmp_path, monkeypatch):
    monkeypatch.setattr(j, "_em_segundo_plano", lambda f, fim, *a, **k: fim(f(*a, **k)))
    antes = len(R.ler())

    def falha(*a, **k):
        raise RuntimeError("falha de teste na montagem")
    monkeypatch.setattr("nucleo.leitor_sw.aplicar", falha)
    assert j.importar_sw(str(_peca(tmp_path / "Viga.SLDPRT")), novo=True, vertical="Z") is None
    assert not j._prog.barra.isVisibleTo(j)
    assert any(r.get("origem") == "abrir do SOLIDWORKS" and "falha de teste" in r.get("mensagem", "")
               for r in R.ler()[antes:])


def test_cancelar_na_leitura(j, tmp_path, monkeypatch):
    def segundo_plano(f, fim, *a, **k):
        j._prog.barra.bt.click()                     # ✗ durante a leitura
        fim(f(*a, **k))
    monkeypatch.setattr(j, "_em_segundo_plano", segundo_plano)
    j.importar_sw(str(_peca(tmp_path / "Viga.SLDPRT")), novo=True, vertical="Z")
    assert not j._prog.barra.isVisibleTo(j)
    assert "cancelada" in j.txt_log.toPlainText()
