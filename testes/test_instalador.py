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

from nucleo.seguranca import release as REL

RAIZ = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="instalador do Windows")
Ed25519PrivateKey = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519").Ed25519PrivateKey
CHAVE = r"Software\OpenFriM-teste-instalador"


def _publica(k) -> str:
    import base64
    from cryptography.hazmat.primitives import serialization as S
    return base64.b64encode(k.public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)).decode()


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
        self.chave = Ed25519PrivateKey.generate()                         # par TEMPORÁRIO (a chave real fica fora)
        self.publicar("1")
        subprocess.check_call([sys.executable, "-P", str(RAIZ / "ferramentas" / "gerar_instalador.py"),
                               f"--teste=http://127.0.0.1:{porta}/app.zip,{base}", f"--chave={_publica(self.chave)}"],
                              stdout=subprocess.DEVNULL)
        self.exe = base / "teste.exe"

    def publicar(self, versao: str, estragado=False, chave=None, itens=None):
        """Pacote + .sig (assinado com a chave do teste; outra chave = versão não oficial; estragado = o .sig
        autentica outro SHA-256)."""
        arq = self.web / "app.zip"
        with zipfile.ZipFile(arq, "w") as z:
            for nome, txt in (itens or {"OpenFriM/OpenFriM.exe": "programa " + versao, "OpenFriM/versao.json": "{}",
                                        "OpenFriM/_internal/lib" + versao + ".dll": versao}).items():
                z.writestr(nome, txt)
        sha = "0" * 64 if estragado else hashlib.sha256(arq.read_bytes()).hexdigest()
        sig = (chave or self.chave).sign(REL.mensagem("app.zip", sha))
        (self.web / "app.zip.sig").write_text(REL.montar("app.zip", sha, sig), newline="\n")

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


def test_pacote_sem_assinatura_oficial_nao_e_instalado(caso):
    """Atualização assinada (r64): pacote assinado com outra chave, sem .sig ou com .sig de outro arquivo é recusado
    e a versão instalada fica."""
    assert caso.rodar()[0] == 0
    caso.publicar("2", chave=Ed25519PrivateKey.generate())
    cod, log = caso.rodar("/atualizar")
    assert cod == 1 and "não confere com a chave" in log and "Nada foi instalado" in log
    caso.publicar("2")
    txt = (caso.web / "app.zip.sig").read_text().replace("\napp.zip\n", "\noutro.zip\n")
    (caso.web / "app.zip.sig").write_text(txt, newline="\n")
    cod, log = caso.rodar("/atualizar")
    assert cod == 1 and "outro arquivo" in log
    (caso.web / "app.zip.sig").unlink()
    cod, log = caso.rodar("/atualizar")
    assert cod == 1 and "não tem assinatura" in log
    assert (caso.padrao / "OpenFriM.exe").read_text() == "programa 1"


def test_zip_com_caminho_para_fora_da_pasta_e_recusado(caso):
    """Zip-slip: mesmo assinado, item "..\\" não é extraído para fora do destino."""
    caso.publicar("1", itens={"OpenFriM/OpenFriM.exe": "programa 1", "OpenFriM/../../fora.txt": "x"})
    cod, log = caso.rodar()
    assert cod == 1 and "caminho inválido" in log
    assert not (caso.local / "Programs" / "fora.txt").exists() and not (caso.local / "fora.txt").exists()


def test_arquivo_preso_no_meio_da_troca_volta_tudo(caso):
    assert caso.rodar()[0] == 0
    caso.publicar("2")
    with open(caso.padrao / "_internal" / "lib1.dll", "rb"):             # aberto: a pasta _internal não se move
        cod, _ = caso.rodar("/atualizar")
    assert cod == 1 and (caso.padrao / "OpenFriM.exe").read_text() == "programa 1"
    assert (caso.padrao / "_internal" / "lib1.dll").exists()


def _publicar_motores(caso, msi=b"nao e um msi"):
    """PyNite = 2 wheels (zip) e Code_Aster = .msi, cada um com o .sha256 ao lado (o instalador de teste confere)."""
    for nome, arquivos in (("pynite.whl", {"Pynite/__init__.py": "", "Pynite/FEModel3D.py": ""}),
                           ("prettytable.whl", {"prettytable/__init__.py": ""})):
        arq = caso.web / nome
        with zipfile.ZipFile(arq, "w") as z:
            for k, v in arquivos.items():
                z.writestr(k, v)
    (caso.web / "aster.msi").write_bytes(msi)
    for nome in ("pynite.whl", "prettytable.whl", "aster.msi"):
        sha = hashlib.sha256((caso.web / nome).read_bytes()).hexdigest()
        (caso.web / (nome + ".sha256")).write_text(f"{sha}  {nome}\n")


def test_escolha_da_pagina_no_nome_do_arquivo_instala_o_pynite(caso):
    """Pedido (14/dez): a página escolhe os motores; a escolha vai no nome do instalador baixado."""
    _publicar_motores(caso)
    escolhido = caso.base / "OpenFriM-Instalador+pynite (1).exe"     # o navegador pode acrescentar " (1)"
    escolhido.write_bytes(caso.exe.read_bytes())
    caso.opensees.unlink()
    assert caso.rodar(exe=escolhido) == (0, "")
    pyn = caso.local / "Programs" / "PyNite"
    assert (pyn / "Pynite" / "FEModel3D.py").exists() and (pyn / "prettytable" / "__init__.py").exists()
    assert not caso.opensees.exists()                                    # não escolhido na página: não baixa
    from nucleo import motor_pynite as PN
    assert PN.PASTA.parts[-2:] == pyn.parts[-2:]                         # o programa procura no mesmo lugar
    assert caso.rodar("/desinstalar", "/compynite", exe=caso.copia) == (0, "")
    assert not pyn.exists()


def test_motor_que_falha_nao_desfaz_o_openfrim(caso):
    _publicar_motores(caso, msi=b"pacote estragado")
    cod, log = caso.rodar("/comcodeaster")
    assert cod == 0 and (caso.padrao / "OpenFriM.exe").exists()
    assert "Code_Aster" in log and "msiexec" in log
    assert not (caso.local / "Programs" / "code_aster").exists()
    assert not (caso.local / "Programs" / "code_aster.novo").exists()


@pytest.mark.skipif(not os.environ.get("OPENFRIM_TESTE_ASTER_MSI"), reason="defina OPENFRIM_TESTE_ASTER_MSI = caminho do "
                    "code-aster_v2025_std.msi (398 MB; extrai ~2,6 GB)")
def test_code_aster_real_extraido_e_preparado_em_pasta_com_espaco(caso):
    """Pacote real da simulease: msiexec /a + post_install.bat (que usa %~dp0 sem aspas → roda pelo nome curto 8.3;
    a pasta do teste tem espaço e &, como 'C:\\Users\\João Silva'). Depois o run_aster tem de rodar."""
    _publicar_motores(caso)
    (caso.web / "aster.msi").unlink()
    os.link(os.environ["OPENFRIM_TESTE_ASTER_MSI"], caso.web / "aster.msi")
    sha = hashlib.sha256((caso.web / "aster.msi").read_bytes()).hexdigest()
    (caso.web / "aster.msi.sha256").write_text(f"{sha}  aster.msi\n")
    cod, log = caso.rodar("/comcodeaster")
    assert (cod, log) == (0, "")
    raiz = caso.local / "Programs" / "code_aster"
    run = max(raiz.glob("code_aster/*/*/bin/run_aster.bat"))
    assert (run.parents[1] / "Python311").exists()                  # junção do post_install
    p = subprocess.run([str(run), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=300)
    assert "17" in p.stdout + p.stderr
    r = caso.rodar("/desinstalar", "/comcodeaster", exe=caso.copia)
    assert r == (0, ""), r[1][:3000]
    assert not raiz.exists()


def test_pacotes_que_a_pagina_baixou_junto_sao_usados_sem_baixar_de_novo(caso):
    """Pedido (14/dez): a página baixa os pacotes junto; o instalador acha na pasta dele (com o " (1)" do navegador) e
    só usa o que confere com o SHA-256 publicado — um arquivo estragado com o mesmo nome é ignorado."""
    _publicar_motores(caso)
    for nome in ("pynite.whl", "prettytable.whl"):
        (caso.base / nome).write_bytes((caso.web / nome).read_bytes())
        (caso.web / nome).unlink()                                       # o servidor não tem mais: só a cópia local
    (caso.base / "app (1).zip").write_bytes((caso.web / "app.zip").read_bytes())
    (caso.web / "app.zip").unlink()
    (caso.base / "app.zip").write_bytes(b"baixado pela metade")          # mais novo, mas não confere
    (caso.base / "app-outro.zip").write_bytes(b"x")                      # outro arquivo: nem é olhado
    assert caso.rodar("/compynite") == (0, "")
    assert (caso.padrao / "OpenFriM.exe").read_text() == "programa 1"
    assert (caso.local / "Programs" / "PyNite" / "Pynite" / "FEModel3D.py").exists()


def test_mesmo_pacote_ja_instalado_nao_e_baixado_nem_instalado_de_novo(caso):
    assert caso.rodar() == (0, "")
    exe = caso.padrao / "OpenFriM.exe"
    exe.write_text("instalado")                                          # marca: se reinstalar, volta a "programa 1"
    (caso.web / "app.zip").rename(caso.web / "guardado.zip")             # sem o pacote no servidor: nem tenta baixar
    assert caso.rodar() == (0, "")
    assert exe.read_text() == "instalado"
    (caso.web / "guardado.zip").rename(caso.web / "app.zip")
    caso.publicar("2")                                                   # versão nova: instala
    assert caso.rodar() == (0, "")
    assert exe.read_text() == "programa 2"
