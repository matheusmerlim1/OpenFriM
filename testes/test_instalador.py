"""Instalador (ferramentas/instalador/Instalador.cs) de ponta a ponta no modo silencioso: compilado com TESTE, baixa um
pacote falso de um servidor local e usa pastas, atalhos e chave do registro só do teste. O OpenSees é simulado."""
import functools
import hashlib
import http.server
import os
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="instalador do Windows")
CHAVE = r"Software\OpenFriM-teste-instalador"


class _Quieto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Caso:
    def __init__(self, base: Path, porta: int):
        self.base, self.web = base, base / "web"
        self.local = base / "Usuário & Cia" / "Local"
        self.padrao = self.local / "Programs" / "OpenFriM"
        self.dados = self.local / "OpenFriM"
        self.copia = self.dados / "OpenFriM-Instalador.exe"
        self.menu, self.mesa = base / "Programs", base / "DesktopDirectory"
        self.local.mkdir(parents=True)
        (self.local / "Programs" / "OpenSees3.8.0" / "bin").mkdir(parents=True)
        self.opensees = self.local / "Programs" / "OpenSees3.8.0" / "bin" / "OpenSees.exe"
        self.opensees.write_bytes(b"")
        self.publicar("1")
        subprocess.check_call([sys.executable, "-P", str(RAIZ / "ferramentas" / "gerar_instalador.py"),
                               f"--teste=http://127.0.0.1:{porta}/app.zip,{base}"], stdout=subprocess.DEVNULL)
        self.exe = base / "teste.exe"

    def publicar(self, versao: str, estragado=False):
        arq = self.web / "app.zip"
        with zipfile.ZipFile(arq, "w") as z:
            z.writestr("OpenFriM/OpenFriM.exe", "programa " + versao)
            z.writestr("OpenFriM/versao.json", "{}")
            z.writestr("OpenFriM/_internal/lib" + versao + ".dll", versao)
        sha = "0" * 64 if estragado else hashlib.sha256(arq.read_bytes()).hexdigest()
        (self.web / "app.zip.sha256").write_text(f"{sha}  app.zip\n")

    def rodar(self, *args, exe=None) -> tuple[int, str]:
        tmp = self.base / "tmp"
        tmp.mkdir(exist_ok=True)
        log = tmp / "OpenFriM-Instalador.log"
        log.unlink(missing_ok=True)
        env = {**os.environ, "LOCALAPPDATA": str(self.local), "TEMP": str(tmp), "TMP": str(tmp)}
        cod = subprocess.run([str(exe or self.exe), "/silencioso", *args], env=env, timeout=120).returncode
        return cod, log.read_text(encoding="utf-8") if log.exists() else ""


@pytest.fixture()
def caso(tmp_path):
    (tmp_path / "web").mkdir()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quieto, directory=str(tmp_path / "web")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield Caso(tmp_path, srv.server_port)
    srv.shutdown()
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, CHAVE)
    except FileNotFoundError:
        pass


def _registro(nome):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE) as k:
        return winreg.QueryValueEx(k, nome)[0]


def _sumiu(p: Path, segundos=20) -> bool:
    for _ in range(segundos * 5):
        if not p.exists():
            return True
        time.sleep(0.2)
    return False


def test_pasta_escolhida_atualiza_no_lugar_e_desinstala_sem_levar_arquivos_do_usuario(caso):
    destino = caso.base / "Meus Programas" / "OpenFriM"
    assert caso.rodar(f"/pasta:{destino.parent}") == (0, "")             # escolhe a pasta de cima: entra numa subpasta
    assert (destino / "OpenFriM.exe").read_text() == "programa 1" and not caso.padrao.exists()
    assert Path(_registro("InstallLocation")) == destino
    assert {p.name for p in caso.menu.iterdir()} == {"OpenFriM.lnk", "Desinstalar OpenFriM.lnk"}
    from nucleo import atualizacao as A
    antes = os.environ["LOCALAPPDATA"]
    os.environ["LOCALAPPDATA"] = str(caso.local)
    try:
        assert A.instalado_pelo_instalador(destino)                      # o programa reconhece a pasta escolhida
    finally:
        os.environ["LOCALAPPDATA"] = antes
    meu = destino / "meu modelo.$2k"
    meu.write_text("x")

    caso.publicar("2")
    assert caso.rodar("/atualizar", exe=caso.copia) == (0, "")           # sem dizer a pasta, como o programa faz
    assert (destino / "OpenFriM.exe").read_text() == "programa 2" and meu.exists() and not caso.padrao.exists()
    assert [p.name for p in (destino / "_internal").iterdir()] == ["lib2.dll"]
    assert {p.name for p in destino.iterdir()} == {"OpenFriM.exe", "versao.json", "_internal", meu.name}

    assert caso.rodar("/desinstalar", exe=caso.copia) == (0, "")
    assert [p.name for p in destino.iterdir()] == [meu.name]
    assert not list(caso.menu.iterdir()) and not list(caso.mesa.iterdir())
    assert caso.opensees.exists()                                        # só sai se pedirem
    assert _sumiu(caso.copia) and _sumiu(caso.dados)
    with pytest.raises(FileNotFoundError):
        _registro("InstallLocation")


def test_desinstalar_com_opensees_preserva_o_registro_de_erros(caso):
    assert caso.rodar() == (0, "") and (caso.padrao / "OpenFriM.exe").exists()
    erros = caso.dados / "erros"
    erros.mkdir()
    (erros / "erros.jsonl").write_text("{}")
    assert caso.rodar("/desinstalar", "/comopensees", exe=caso.copia) == (0, "")
    assert not caso.padrao.exists() and not caso.opensees.parent.parent.exists()
    assert _sumiu(caso.copia) and (erros / "erros.jsonl").exists()


def test_mudar_de_pasta_tira_a_instalacao_antiga(caso):
    assert caso.rodar()[0] == 0
    destino = caso.base / "outra" / "OpenFriM"
    assert caso.rodar(f"/pasta:{destino}") == (0, "")
    assert (destino / "OpenFriM.exe").exists() and not caso.padrao.exists()


def test_recusa_pasta_com_outros_arquivos_e_pasta_invalida(caso):
    ocupada = caso.base / "OpenFriM"
    ocupada.mkdir()
    (ocupada / "foto.jpg").write_text("x")
    cod, log = caso.rodar(f"/pasta:{ocupada}")
    assert cod == 1 and "outros arquivos" in log and [p.name for p in ocupada.iterdir()] == ["foto.jpg"]
    cod, log = caso.rodar("/pasta:relativa")
    assert cod == 1 and "pasta completa" in log


def test_recusa_pasta_sem_permissao(caso):
    trancada = caso.base / "trancada"
    trancada.mkdir()
    usuario = f"{os.environ['USERDOMAIN']}\\{os.environ['USERNAME']}"
    subprocess.check_call(["icacls", str(trancada), "/deny", f"{usuario}:(W)"], stdout=subprocess.DEVNULL)
    try:
        cod, log = caso.rodar(f"/pasta:{trancada}")
    finally:
        subprocess.check_call(["icacls", str(trancada), "/remove:d", usuario], stdout=subprocess.DEVNULL)
    assert cod == 1 and "sem permissão" in log and not list(trancada.iterdir())


def test_download_que_nao_confere_mantem_a_versao_instalada(caso):
    assert caso.rodar()[0] == 0
    caso.publicar("2", estragado=True)
    cod, log = caso.rodar("/atualizar")
    assert cod == 1 and "SHA-256" in log and (caso.padrao / "OpenFriM.exe").read_text() == "programa 1"


def test_arquivo_preso_no_meio_da_troca_volta_tudo(caso):
    assert caso.rodar()[0] == 0
    caso.publicar("2")
    with open(caso.padrao / "_internal" / "lib1.dll", "rb"):             # aberto: a pasta _internal não se move
        cod, _ = caso.rodar("/atualizar")
    assert cod == 1 and (caso.padrao / "OpenFriM.exe").read_text() == "programa 1"
    assert (caso.padrao / "_internal" / "lib1.dll").exists()
