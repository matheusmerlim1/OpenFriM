"""SOLIDWORKS próprio numa área de trabalho virtual separada (09/dez): a automação nunca usa o SOLIDWORKS do usuário."""
import pytest

from nucleo import sw_com, sw_proprio


@pytest.fixture
def registro(tmp_path, monkeypatch):
    monkeypatch.setattr(sw_proprio, "REGISTRO", tmp_path / "sw_proprio.json")
    return tmp_path / "sw_proprio.json"


def test_meus_confere_inicio_do_processo(registro, monkeypatch):
    """PID reaproveitado pelo Windows (outro início de processo) não é mais meu."""
    sw_proprio.gravar_registro({100: 50.0, 200: 70.0, 300: 90.0})
    vivos = {100: (50.0, 1), 200: (999.0, 1)}                         # 200 = outro processo; 300 morreu
    monkeypatch.setattr(sw_proprio, "processo", lambda pid: vivos.get(pid))
    assert sw_proprio.meus() == {100}


def test_conectar_sem_pid_nunca_usa_o_solidworks_do_usuario(registro, monkeypatch):
    """Antes (09/dez) conectar() sem PID fazia GetActiveObject e pegava o SOLIDWORKS em que o usuário trabalhava."""
    usuario, proprio = object(), object()
    abertos = {11: usuario}

    def abrir(espera=300.0, log=lambda t: None):
        abertos[22] = proprio
        sw_proprio.gravar_registro({22: 5.0})
        return 22
    monkeypatch.setattr(sw_proprio, "_rot", lambda pids=None: dict(abertos))
    monkeypatch.setattr(sw_proprio, "processo", lambda pid: (5.0, 1) if pid == 22 else (1.0, 1))
    monkeypatch.setattr(sw_proprio, "abrir", abrir)
    monkeypatch.setattr(sw_proprio, "vigiar", lambda pid: None)
    sw, pid, criado = sw_proprio.conectar()
    assert (sw, pid, criado) == (proprio, 22, True)
    assert sw_proprio.conectar() == (proprio, 22, False)               # reaproveita a própria, não abre outra
    monkeypatch.setattr(sw_com, "instancias", lambda pids=None: dict(abertos))
    assert sw_com.conectar() is proprio


def test_fechar_so_a_instancia_registrada(registro, monkeypatch):
    fechadas = []

    class SW:
        def __init__(self, pid):
            self.pid = pid

        def CloseAllDocuments(self, _):
            pass

        def ExitApp(self):
            fechadas.append(self.pid)
    monkeypatch.setattr(sw_proprio, "_rot", lambda pids=None: {11: SW(11), 22: SW(22)})
    monkeypatch.setattr(sw_proprio, "processo", lambda pid: (5.0, 1))
    sw_proprio.gravar_registro({22: 5.0})
    encerrados = []
    monkeypatch.setattr(sw_proprio, "ESPERA_SAIDA", 0.0)
    monkeypatch.setattr(sw_proprio, "_encerrar", encerrados.append)
    assert not sw_proprio.fechar(11)                                   # a do usuário: nunca
    assert sw_proprio.fechar(22)
    assert fechadas == [22] and sw_proprio.ler_registro() == {}
    assert encerrados == [22]                  # ExitApp não terminou o processo (14/dez): a própria é encerrada


def test_fechar_nao_encerra_quem_ja_saiu(registro, monkeypatch):
    encerrados, saiu = [], []

    class SW:
        def CloseAllDocuments(self, _):
            pass

        def ExitApp(self):
            saiu.append(True)
    monkeypatch.setattr(sw_proprio, "_rot", lambda pids=None: {22: SW()})
    monkeypatch.setattr(sw_proprio, "processo", lambda pid: None if saiu else (5.0, 1))
    monkeypatch.setattr(sw_proprio, "_encerrar", encerrados.append)
    sw_proprio.gravar_registro({22: 5.0})
    assert sw_proprio.fechar(22) and encerrados == []


def test_area_padrao_e_quatro():
    assert sw_proprio.AREA == 4
