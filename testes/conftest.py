import os

# A suíte não abre o SAP2000 por conta própria (leitura de vento automático etc.); os testes que o usam ligam
# TESTE_SAP2000=1 e apagam esta variável.
if os.environ.get("TESTE_SAP2000") != "1":
    os.environ["OPENSEES_SEM_SAP"] = "1"
# a biblioteca de perfis do SOLIDWORKS importada nesta máquina não entra nos testes (resultado igual em toda máquina)
os.environ["OPENFRIM_PERFIS_SW"] = os.path.join(os.path.dirname(__file__), "_sem_perfis_sw")
# configurações da janela (QSettings) num .ini temporário — os testes não gravam no registro do usuário
import tempfile  # noqa: E402
os.environ["OPENFRIM_CONFIG"] = os.path.join(tempfile.mkdtemp(prefix="openfrim_teste_"), "config.ini")
# registro de erros dos testes fica numa pasta temporária, nunca no registro real do usuário
os.environ["OPENFRIM_ERROS"] = tempfile.mkdtemp(prefix="openfrim_erros_")
# QT_QPA_PLATFORM=offscreen não acha fonte nenhuma sozinho: o texto saía com a métrica de reserva (~70 % mais largo
# que a Segoe UI) e os testes de "texto cortado"/"compacto" mediam uma tela que não existe (18/dez). Com a pasta de
# fontes do sistema, a janela fora da tela usa a mesma fonte da tela do usuário (interface.app.aplicar_estilo).
_FONTES = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
if "QT_QPA_FONTDIR" not in os.environ and os.path.isdir(_FONTES):     # a plataforma do Windows não usa a variável
    os.environ["QT_QPA_FONTDIR"] = _FONTES


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _fechar_janelas_abertas():
    """Fecha toda janela do programa que o teste deixou aberta (cada uma segura um render do VTK; acumuladas, o
    Python caía ao sair — código 139)."""
    yield
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        return
    app = QApplication.instance()
    if app is None:
        return
    from interface.app import Janela
    for w in app.topLevelWidgets():
        if isinstance(w, Janela):
            w.modificado = False
            w.close()


def pytest_sessionfinish(session, exitstatus):
    """Destrói os widgets (e os renders do VTK) em ordem, antes do Python desmontar os módulos — sem isso o
    destrutor do Qt/VTK às vezes acessava memória já liberada ao sair (access violation, código 139)."""
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        return
    app = QApplication.instance()
    if app is None:
        return
    import gc
    for w in app.topLevelWidgets():
        try:
            w.close()
            w.deleteLater()
        except RuntimeError:
            pass
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    gc.collect()
