"""Registro de erros (pedido de 10/dez: "caso o programa venha a dar erro, esse erro é adicionado a um log para
ficar registrado e depois ser corrigido"): anotação em arquivo, agrupamento por defeito, gancho global, janela."""
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from nucleo import registro_erros as R

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture()
def pasta(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_ERROS", str(tmp_path))
    R.acoes.clear()
    return tmp_path


def _falha(n):
    return 1 / n


def test_registra_com_traceback_acoes_e_assinatura(pasta):
    R.anotar_acao("Abrindo modelo.$2k")
    R.anotar_acao("Rodar análise")
    try:
        _falha(0)
    except ZeroDivisionError:
        reg = R.anotar("análise", "combinação COMB1")
    assert reg["tipo"] == "ZeroDivisionError" and reg["origem"] == "análise" and reg["contexto"] == "combinação COMB1"
    assert "_falha" in reg["traceback"] and len(reg["assinatura"]) == 10
    assert [a.split(" ", 1)[1] for a in reg["acoes"]] == ["Abrindo modelo.$2k", "Rodar análise"]
    assert (pasta / R.ARQUIVO).exists() and R.ler()[0]["mensagem"] == "division by zero"


def test_mesmo_defeito_agrupa_e_conta(pasta):
    for _ in range(3):
        try:
            _falha(0)
        except ZeroDivisionError:
            R.anotar("desenho")
    try:
        {}["x"]
    except KeyError:
        R.anotar("outro")
    g = R.agrupar()
    assert len(g) == 2
    assert {x.tipo: x.vezes for x in g} == {"ZeroDivisionError": 3, "KeyError": 1}
    txt = R.relatorio()
    assert "2 erro(s) diferente(s), 4 ocorrência(s)" in txt and "3×" in txt


def test_linha_corrompida_e_pulada_e_limpar(pasta):
    try:
        _falha(0)
    except ZeroDivisionError:
        R.anotar("x")
    with open(R.caminho(), "a", encoding="utf-8") as f:
        f.write("{lixo\n")
    assert len(R.ler()) == 1
    R.limpar()
    assert R.ler() == [] and R.relatorio() == "Nenhum erro registrado."


def test_rodizio_quando_o_arquivo_cresce(pasta, monkeypatch):
    monkeypatch.setattr(R, "LIMITE_BYTES", 300)
    for _ in range(4):
        try:
            _falha(0)
        except ZeroDivisionError:
            R.anotar("x")
    assert (pasta / "erros.1.jsonl").exists()
    assert 1 <= len(R.ler()) <= 4


def test_registro_nunca_levanta_excecao(pasta, monkeypatch):
    monkeypatch.setattr(R, "caminho", lambda: (_ for _ in ()).throw(OSError("disco cheio")))
    assert R.registrar(ValueError("x"), "teste") is None


def test_traceback_de_thread_de_analise(pasta):
    tb = 'Traceback (most recent call last):\n  File "projeto.py", line 10, in rodar\nValueError: matriz singular\n'
    reg = R.registrar_texto(tb, "análise")
    assert reg["tipo"] == "ValueError" and reg["mensagem"] == "matriz singular"
    assert R.registrar_texto(tb, "análise")["assinatura"] == reg["assinatura"]


def test_excecao_nao_tratada_e_de_thread_vao_para_o_arquivo(tmp_path):
    """Processo à parte: o gancho global anota o erro que derruba o programa e o de uma thread."""
    cod = ("import threading\nfrom nucleo import registro_erros as R\nR.instalar()\n"
           "t = threading.Thread(target=lambda: 1/0, name='calc'); t.start(); t.join()\n"
           "raise RuntimeError('caiu')\n")
    env = dict(os.environ, OPENFRIM_ERROS=str(tmp_path), PYTHONPATH=str(RAIZ))
    r = subprocess.run([sys.executable, "-P", "-c", cod], cwd=RAIZ, env=env, capture_output=True, text=True,
                       timeout=60)
    assert r.returncode != 0
    regs = [__import__("json").loads(ln) for ln in (tmp_path / R.ARQUIVO).read_text(encoding="utf-8").splitlines()]
    assert {(x["tipo"], x["origem"]) for x in regs} == {("ZeroDivisionError", "thread calc"),
                                                         ("RuntimeError", "não tratado")}
    assert (tmp_path / R.GRAVES).exists()                    # faulthandler ligado (queda do VTK/Qt)


def test_erro_num_botao_da_janela_e_anotado_e_avisado(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("OPENFRIM_ERROS", str(tmp_path))
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    try:
        j.log("clicou no botão quebrado")
        try:
            raise LookupError("perfil sumiu")
        except LookupError as e:
            sys.excepthook(type(e), e, e.__traceback__)         # o que o Qt faz com erro dentro de um slot
        app.processEvents()
        g = R.agrupar()
        assert g[0].tipo == "LookupError" and g[0].origem == "não tratado"
        assert any("clicou no botão quebrado" in a for a in g[0].exemplo["acoes"])
        assert "Erro registrado (LookupError" in j.txt_log.toPlainText()
        d = j.registro_erros(exec_=False)
        assert d.lista.topLevelItemCount() == 1 and "perfil sumiu" in d.det.toPlainText()
        d.copiar()
        assert "LookupError: perfil sumiu" in app.clipboard().text()
        d.limpar(confirmar=False)
        assert d.lista.topLevelItemCount() == 0 and R.ler() == []
        d.close()
    finally:
        j.modificado = False
        j.close()


def test_menu_tem_registro_de_erros():
    txt = (RAIZ / "interface" / "janela" / "menus.py").read_text(encoding="utf-8")
    assert txt.count('"Registro de erros…"') == 2                # ⚙ e Ajuda


def test_tamanho_da_vista_antes_da_primeira_pintura():
    """Achado pelo próprio registro (10/dez): renderer (0, 0) e QtInteractor sem .window_size derrubavam o cabeçalho."""
    from interface.janela.layout import tamanho_tela

    class Vista:                                     # como o QtInteractor: sem window_size
        renderer = type("Ren", (), {"GetSize": lambda self: (0, 0)})()
        ren_win = type("Win", (), {"GetSize": lambda self: (800, 600)})()
    assert tamanho_tela(Vista()) == (800, 600)
    Vista.renderer = type("Ren", (), {"GetSize": lambda self: (640, 480)})()
    assert tamanho_tela(Vista()) == (640, 480)
