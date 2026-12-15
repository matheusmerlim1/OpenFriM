"""Dois cliques no modelo abrem o OpenFriM (pedido de 15/dez): associação .$2k/.s2k em HKCU — numa chave de teste,
sem mexer no registro de verdade."""
import sys

import pytest

from interface import associacao as A

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="registro do Windows")
RAIZ = r"Software\OpenFriM-teste-associacao\Classes"


def _ler(sub, nome=""):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{RAIZ}\{sub}") as k:
        return winreg.QueryValueEx(k, nome)[0]


@pytest.fixture()
def raiz():
    yield RAIZ
    import winreg

    def apagar(c):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, c) as k:
                filhos = []
                while True:
                    try:
                        filhos.append(winreg.EnumKey(k, len(filhos)))
                    except OSError:
                        break
            for f in filhos:
                apagar(rf"{c}\{f}")
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, c)
        except FileNotFoundError:
            pass
    apagar(r"Software\OpenFriM-teste-associacao")


def test_registra_abre_com_o_exe_e_remove(raiz):
    import winreg
    exe = r"C:\Programas\OpenFriM\OpenFriM.exe"
    assert A.registrar(exe, raiz) == {".$2k": True, ".s2k": True}
    assert _ler(r"OpenFriM.Modelo\shell\open\command") == f'"{exe}" "%1"'
    assert _ler(r"OpenFriM.Modelo\DefaultIcon") == f'"{exe}",0'
    assert _ler(".$2k") == A.PROGID and _ler(r".s2k\OpenWithProgids", A.PROGID) is None
    assert A.registrar(exe + "2", raiz)[".$2k"]                          # de novo: atualiza o caminho
    assert _ler(r"OpenFriM.Modelo\shell\open\command").startswith(f'"{exe}2"')
    A.remover(raiz)
    with pytest.raises(FileNotFoundError):
        _ler(r"OpenFriM.Modelo\shell\open\command")
    with pytest.raises(FileNotFoundError):
        _ler(".$2k")                                                     # o padrão era nosso: sai
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{raiz}\.$2k\OpenWithProgids") as k:
        with pytest.raises(FileNotFoundError):
            winreg.QueryValueEx(k, A.PROGID)


def test_nao_toma_extensao_de_outro_programa(raiz):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{raiz}\.s2k") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "SAP2000.Model")
    assert A.registrar(r"C:\x\OpenFriM.exe", raiz) == {".$2k": True, ".s2k": False}
    assert _ler(".s2k") == "SAP2000.Model" and _ler(r".s2k\OpenWithProgids", A.PROGID) is None   # no "Abrir com"
    A.remover(raiz)
    assert _ler(".s2k") == "SAP2000.Model"


def test_so_o_executavel_instalado_registra(monkeypatch):
    chamado = []
    monkeypatch.setattr(A, "registrar", lambda exe, *a: chamado.append(exe))
    monkeypatch.delattr(sys, "frozen", raising=False)
    A.no_inicio()
    assert chamado == []                                                 # rodando pelo python: não mexe
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    A.no_inicio()
    assert chamado == [sys.executable]
