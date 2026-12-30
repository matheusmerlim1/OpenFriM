import os

# OpenBLAS com até 8 threads como no programa (interface/app.py, nucleo/blas_threads) — antes de qualquer numpy: com
# 20 núcleos o numpy e o scipy reservavam ~1,3 GB de memória comprometida sem uso, metade do teto do limitador da
# suíte (r33: o lote caía sem mensagem na casa de 2,7 GB com ~1 GB de working set).
from nucleo import blas_threads  # noqa: E402
blas_threads.limitar()

# A suíte não abre o SAP2000 por conta própria (leitura de vento automático etc.); os testes que o usam ligam
# TESTE_SAP2000=1 e apagam esta variável.
if os.environ.get("TESTE_SAP2000") != "1":
    os.environ["OPENSEES_SEM_SAP"] = "1"
# a biblioteca de perfis do SOLIDWORKS importada nesta máquina não entra nos testes (resultado igual em toda máquina)
# r50: testes sem anti-aliasing — com MSAA (8 no programa; também 2 e 4, menos) cada desenho da mesma cena varia ±1 nos
# pixels de borda (interface/msaa.py); sem ele duas renderizações iguais dão PNG iguais byte a byte
os.environ.setdefault("OPENFRIM_MSAA_AMOSTRAS", "0")
os.environ["OPENFRIM_PERFIS_SW"] = os.path.join(os.path.dirname(__file__), "_sem_perfis_sw")
# configurações da janela (QSettings) num .ini temporário — os testes não gravam no registro do usuário
# r43: as três numa pasta só da sessão, com o PID, apagada na saída; antes eram três pastas por sessão que nunca
# saíam de %TEMP% (~11 000 em uma semana). As de sessões mortas (> 1 h) são apagadas em 2º plano.
import tempfile  # noqa: E402
import threading  # noqa: E402

from nucleo import temporarios_calculo as _TC  # noqa: E402
_SESSAO = _TC.nova(prefixo="openfrim_teste_")
os.environ["OPENFRIM_CONFIG"] = str(_SESSAO / "config.ini")
# pastas de trabalho (figuras/relatórios) numa temporária, nunca em %LOCALAPPDATA%\OpenFriM do usuário
os.environ["OPENFRIM_TRABALHO"] = str(_SESSAO / "trabalho")
# registro de erros dos testes fica numa pasta temporária, nunca no registro real do usuário
os.environ["OPENFRIM_ERROS"] = str(_SESSAO / "erros")
# erros-44: assinatura com senha e preferências do detalhamento numa pasta da sessão — os testes nunca leem (nem
# tentam abrir) a assinatura real do usuário nem os textos padrão do carimbo dele
os.environ["OPENFRIM_ASSINATURA"] = str(_SESSAO / "assinatura")
os.environ["OPENFRIM_DETALHE_PREFS"] = str(_SESSAO / "detalhamento.json")
os.environ["OPENFRIM_CHAVE_LOCAL"] = str(_SESSAO / "chave_cache")     # r64: selo HMAC dos caches (seguranca/selo)
for _p in ("trabalho", "erros"):
    (_SESSAO / _p).mkdir()


def _soltar_graves():
    """Fecha o falhas_graves.log (registro_erros o deixa aberto para o faulthandler): aberto, o Windows não deixa
    apagar a pasta erros/ da sessão. Registrado depois da pasta: roda antes do rmtree dela (atexit é LIFO)."""
    import faulthandler
    import sys
    RE = sys.modules.get("nucleo.registro_erros")
    g = getattr(RE, "_graves", None)
    if g is not None:
        faulthandler.disable()
        g.close()
        RE._graves = None


import atexit  # noqa: E402
atexit.register(_soltar_graves)
_ANTIGOS = ("openfrim_teste_", "openfrim_trabalho_", "openfrim_erros_", "openfrim_config_")
threading.Thread(target=_TC.limpar_orfas, kwargs=dict(idade_s=3600.0, prefixos=_ANTIGOS), daemon=True).start()
# QT_QPA_PLATFORM=offscreen não acha fonte nenhuma sozinho: o texto saía com a métrica de reserva (~70 % mais largo
# que a Segoe UI) e os testes de "texto cortado"/"compacto" mediam uma tela que não existe (18/dez). Com a pasta de
# fontes do sistema, a janela fora da tela usa a mesma fonte da tela do usuário (interface.app.aplicar_estilo).
_FONTES = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
if "QT_QPA_FONTDIR" not in os.environ and os.path.isdir(_FONTES):     # a plataforma do Windows não usa a variável
    os.environ["QT_QPA_FONTDIR"] = _FONTES


import pytest  # noqa: E402


CHAVE_REAL = r"Software\opensees-interface"       # QSettings("opensees-interface", ...) do usuário (registro)


def config_real() -> dict:
    """Tudo o que está gravado nas configurações REAIS do usuário (registro do Windows, só leitura; {} fora dele)."""
    try:
        import winreg
    except ImportError:
        return {}
    out = {}

    def ler(caminho):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, caminho) as k:
                n_sub, n_val, _ = winreg.QueryInfoKey(k)
                for i in range(n_val):
                    nome, valor, _ = winreg.EnumValue(k, i)
                    out[caminho + "\\" + nome] = valor
                subs = [winreg.EnumKey(k, i) for i in range(n_sub)]
        except OSError:
            return
        for sub in subs:
            ler(caminho + "\\" + sub)
    ler(CHAVE_REAL)
    return out


@pytest.fixture(autouse=True)
def _esquecer_flambagem_guardada():
    """Tempo r56: a flambagem guardada na memória por assinatura (nucleo.flambagem_memoria) vale para o processo todo
    — um teste que troca o solver (monkeypatch) e roda o mesmo modelo não pode receber a do teste anterior."""
    from nucleo import flambagem_memoria
    flambagem_memoria.limpar()
    yield


@pytest.fixture(autouse=True)
def _soltar_fatoracoes():
    """Tempo r65: estrutura, cascas e fatorações guardadas (solver_lote, solver_casca_cache) saem no fim de cada
    teste — o guardado do último modelo (centenas de MB no andaime/galpão de teste) ficava até o próximo modelo
    grande e somava aos picos dos testes seguintes na sessão inteira do pytest. Só os módulos já carregados."""
    yield
    import sys
    for nome in ("nucleo.solver_lote", "nucleo.solver_casca_cache"):
        m = sys.modules.get(nome)
        if m is not None:
            m.limpar()
    sd = sys.modules.get("nucleo.superlu_dono")
    if sd is not None:
        sd.esperar()                                     # as donas soltam as fatorações já mandadas


@pytest.fixture(autouse=True)
def _nao_tocar_config_real():
    """Nenhum teste pode mudar as configurações reais do usuário (19/dez: a lista de recentes REAL tinha arquivos
    de pastas temporárias). O teste que mudar falha aqui, com as chaves alteradas — nada é desfeito nem apagado."""
    antes = config_real()
    yield
    depois = config_real()
    if depois == antes:
        return
    mudou = sorted(k for k in set(antes) | set(depois) if antes.get(k) != depois.get(k))
    # o OpenFriM do usuário, aberto ao mesmo tempo, também grava ali: só é do teste o que cita pasta temporária
    temp = {os.path.normcase(p) for p in (tempfile.gettempdir(), os.path.realpath(tempfile.gettempdir()))}

    def novas(k):                                    # linhas novas do valor (a lista de recentes é 1 por linha)
        return set(str(depois.get(k, "")).splitlines()) - set(str(antes.get(k, "")).splitlines())
    do_teste = [k for k in mudou if any(t in os.path.normcase(x) for x in novas(k) for t in temp)]
    if do_teste:
        pytest.fail(f"o teste gravou nas configurações REAIS do usuário (QSettings opensees-interface): {do_teste}")
    import warnings
    warnings.warn(f"configurações reais mudaram durante o teste (OpenFriM aberto?): {mudou}")


@pytest.fixture(autouse=True)
def _esquecer_estilo_grafico():
    """O .ini de teste vale para a sessão toda: o que um teste grava nas configurações não pode passar para o
    seguinte (22/dez: a figura da memória herdava "escala até 80 % do limite"; erros 17: "Estrutura: linhas" deixava
    a janela seguinte sem os sólidos). Declarada antes de _fechar_janelas_abertas para limpar depois que as janelas
    fecham (e gravam). Tempo r46: TODAS as chaves voltam ao que eram no início do teste (antes só grafico/opcoes,
    vista/perfis e vista/perfis_res) — test_diagrama termina com o botão Diagrama desligado (vista/diagrama = 0) e o
    test_erro_relatorio_segundo_plano, logo depois, comparava figuras de C1 e C2 sem o diagrama: iguais a menos do
    ruído do renderizador, e o Word (que guarda uma imagem repetida uma vez só) dava o nome de outra figura."""
    from interface import config_janela
    cfg = config_janela.abrir()
    antes = {k: cfg.value(k) for k in cfg.allKeys()}
    yield
    _restaurar_config(config_janela.abrir(), antes)


def _restaurar_config(cfg, antes: dict) -> None:
    """Configurações de volta a `antes` (chaves novas apagadas, mudadas regravadas)."""
    for k in cfg.allKeys():
        if k not in antes:
            cfg.remove(k)
        elif cfg.value(k) != antes[k]:
            cfg.setValue(k, antes[k])
    for k, v in antes.items():
        if not cfg.contains(k):
            cfg.setValue(k, v)
    cfg.sync()


def _app_qt():
    """A QApplication, se o Qt já foi importado e ela existe (o conftest não importa o Qt por conta própria)."""
    import sys
    qw = sys.modules.get("PySide6.QtWidgets")
    return qw.QApplication.instance() if qw is not None else None


def _popup_de_completer(w) -> bool:
    """A lista suspensa de um QCompleter: sem pai (janela Popup), mas o completer é o dono e a apaga ele mesmo."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractItemView
    return isinstance(w, QAbstractItemView) and w.windowType() == Qt.Popup


@pytest.fixture(autouse=True)
def _fechar_janelas_abertas():
    """Fecha e APAGA (no fim do teste, na thread principal, com o objeto Python ainda vivo) toda janela do programa
    que o teste deixou (cada uma segura um render do VTK; acumuladas, o Python caía ao sair — código 139). Só fechar
    não bastava (24/dez): as janelas fechadas ficavam com o apagamento adiado pendente e eram todas destruídas de uma
    vez no fim da sessão (sendPostedEvents em pytest_sessionfinish), já sem o objeto Python — access violation em
    ~2 de cada 3 execuções do lote 01 da suíte, depois de todos os testes passarem. Janela de fixture de módulo
    (_ofm_fixture_modulo = True): só fecha aqui; a fixture dela apaga no fim (testes/janela_modulo.apagar).
    Tempo r44: também apaga os widgets SEM PAI que o teste criou (editor, painéis, diálogos feitos soltos no teste):
    ficavam vivos a sessão toda — ~1 000 por lote — e tudo que percorre os widgets da aplicação (tema, ajuste de
    largura, idioma) ficava mais lento a cada teste (criar uma janela: 0,15 s isolada, 0,8 s no fim do lote).
    Tempo r45: menos a lista suspensa de um QCompleter (_popup_de_completer) — ela não tem pai, mas é do completer,
    que a apaga quando é destruído: apagada aqui também, o Python caía ao sair (código 139, test_busca_perfil;
    a metade final do lote 00 da suíte não rodava)."""
    app = _app_qt()
    antes = {id(w) for w in app.topLevelWidgets()} if app is not None else set()
    yield
    app = _app_qt()
    if app is None:
        return
    from interface.app import Janela
    for w in app.topLevelWidgets():
        if isinstance(w, Janela):
            w.modificado = False
            w.close()
            if not getattr(w, "_ofm_fixture_modulo", False):     # janela de fixture de módulo: apaga no fim dela
                w.deleteLater()
        elif id(w) not in antes and w.parent() is None and not getattr(w, "_ofm_fixture_modulo", False) \
                and not _popup_de_completer(w):
            w.close()
            w.deleteLater()
    from PySide6.QtCore import QCoreApplication, QEvent
    for _ in range(2):                    # 2ª passada: painéis sem dono que a janela apaga quando é destruída (r33)
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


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
            if not _popup_de_completer(w):         # r45: o completer dono a apaga
                w.deleteLater()
        except RuntimeError:
            pass
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    gc.collect()


@pytest.fixture
def folhas_separadas(monkeypatch):
    """Detalhamento: testes das folhas automáticas separadas (conjunto, vistas, geral) — sem a folha única, que
    entraria no lugar delas nos modelos pequenos de teste (nucleo/detalhe/unica.AUTOMATICA)."""
    from nucleo.detalhe import unica
    monkeypatch.setattr(unica, "AUTOMATICA", False)
