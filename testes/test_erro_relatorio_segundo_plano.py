"""Erro de 25/dez (usuários simulados): o botão Relatório gerava tudo na linha da tela (interface/janela/relatorio.py)
— no andaime a janela ficava parada 20–22 s, sem progresso. Agora (interface/janela/relatorio_fundo): as figuras do
VTK na tela com a barra de progresso; os documentos em 2º plano (Rodar/editor desligados, como na análise); a figura
adiada que o Word pede é desenhada na linha da tela; fechar a janela no meio não trava (esperar_trabalhos). O .docx
sai igual ao do modo síncrono."""
import threading
import time
import zipfile

from PySide6.QtWidgets import QApplication

from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, combinacao, j  # noqa: F401

DADOS = {"titulo": "T", "verificar": True, "data": "24/12/2026"}


def _preparar(j):  # noqa: F811
    portico(j, "AISC 360-16")
    combinacao(j, "C2")
    from testes.test_simulacoes import analisar
    analisar(j, ["C1", "C2"])


def _esperar(j, limite=120.0):  # noqa: F811
    t = time.perf_counter()
    while any(th.isRunning() for th, _ in j._threads) and time.perf_counter() - t < limite:
        QApplication.processEvents()
        time.sleep(0.01)
    QApplication.processEvents()
    assert not any(th.isRunning() for th, _ in j._threads)


def _xml(arq) -> bytes:
    with zipfile.ZipFile(arq) as z:
        return z.read("word/document.xml")


def test_relatorio_em_segundo_plano_igual_ao_sincrono(j, tmp_path, monkeypatch):  # noqa: F811
    _preparar(j)
    linhas = []
    orig = type(j).imagem_analise
    monkeypatch.setattr(type(j), "imagem_analise", lambda self, *a, **k: (
        linhas.append(threading.current_thread() is threading.main_thread()), orig(self, *a, **k))[1])
    combos, vistas = ["C1", "C2"], ["Deformada", "Esforço M3"]
    j.gerar_relatorio({"word": tmp_path / "a" / "mc.docx"}, combos, vistas, dict(DADOS))
    n_sinc = len(linhas)
    log = []
    monkeypatch.setattr(j, "log", lambda t: log.append(t))
    assert j.gerar_relatorio({"word": tmp_path / "b" / "mc.docx"}, combos, vistas, dict(DADOS), fundo=True) == {}
    assert any(th.isRunning() for th, _ in j._threads)            # documentos em 2º plano
    assert not j.ac_rodar.isEnabled()
    prog = j._progresso()
    assert prog.chamadas and any("figura" in e for _, e in prog.chamadas)
    _esperar(j)
    assert (tmp_path / "b" / "mc.docx").exists() and _xml(tmp_path / "a" / "mc.docx") == _xml(tmp_path / "b" / "mc.docx")
    assert any(t.startswith("Relatório word:") for t in log) and "Relatório pronto." in log
    assert all(linhas) and len(linhas) == 2 * n_sinc               # todo desenho do VTK na linha da tela
    assert j.ac_rodar.isEnabled() and "imagem_analise" not in j.__dict__ and not prog.barra.isVisible()
    assert QApplication.overrideCursor() is None


def test_fechar_no_meio_nao_trava(j, tmp_path):  # noqa: F811
    _preparar(j)
    j.gerar_relatorio({"word": tmp_path / "mc.docx"}, ["C1", "C2"], ["Deformada"], dict(DADOS), fundo=True)
    j._fechada = True
    t = time.perf_counter()
    j.esperar_trabalhos()                                          # como o closeEvent
    assert time.perf_counter() - t < 60
    QApplication.processEvents()
    j._fechada = False


def test_botao_relatorio_usa_o_segundo_plano(j, monkeypatch):  # noqa: F811
    from interface.janela import relatorio_fundo as RF
    chamados = []
    monkeypatch.setattr(RF, "em_segundo_plano", lambda *a: chamados.append(a))
    _preparar(j)
    from interface.relatorio_ui import DialogoRelatorio
    monkeypatch.setattr(DialogoRelatorio, "exec", lambda self: 1)
    assert j.relatorio(("word",)) == {} and len(chamados) == 1
