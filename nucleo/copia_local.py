"""Executável aberto da rede (ex.: P:\\Matheus\\OpenFriM): roda de uma cópia local, refeita só quando a versão muda.

Medido em 18/dez: abrir o OpenFriM.exe direto da rede, na primeira vez do dia, levava ~10 min (611 s) — o Windows lê
pela rede, aos pedaços, as ~470 DLL/pyd que o programa carrega (~480 MB); da 2ª vez, 25 s; rodando do disco local, ~5 s.
Copiar a pasta inteira de uma vez (leitura sequencial) é bem mais rápido que isso e só acontece quando sai versão nova.

Como funciona (chamado por opensees_interface.py ANTES de importar a interface — só biblioteca padrão aqui):
  1. só no executável (PyInstaller) cuja pasta está numa unidade de rede ou caminho UNC;
  2. a cópia fica em %LOCALAPPDATA%\\OpenFriM\\rede\\<commit>; vale se o versao.json e o OpenFriM.exe (tamanho e
     data) forem iguais aos da rede e a cópia tiver terminado (marca `.copia_completa`; copia numa pasta temporária e renomeia no fim);
  3. abre o OpenFriM.exe local com os mesmos argumentos e OPENFRIM_ORIGEM = o exe da rede (a associação do .$2k e os
     atalhos continuam apontando para a rede, que é quem sabe da versão nova); com --print espera e devolve o código;
  4. versões antigas da pasta `rede` são apagadas se não estiverem abertas;
  5. qualquer falha (disco cheio, sem permissão…) → anotado em `rede\\erro.txt` e o programa roda direto da rede.
Desligar: OPENFRIM_COPIA_LOCAL=0. Forçar (testes): OPENFRIM_COPIA_LOCAL=1.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

VARIAVEL = "OPENFRIM_COPIA_LOCAL"
ORIGEM = "OPENFRIM_ORIGEM"                # no processo filho: o OpenFriM.exe da rede que o abriu
ITENS = ("OpenFriM.exe", "_internal", "versao.json")     # o que é do programa (ferramentas/gerar_exe.py)
MARCA = ".copia_completa"


def executavel_origem() -> str:
    """O exe que o usuário abriu: o da rede, quando este processo é a cópia local; senão o próprio."""
    return os.environ.get(ORIGEM) or sys.executable


def na_rede(pasta) -> bool:
    """Pasta numa unidade de rede (letra mapeada) ou caminho UNC (\\\\servidor\\…)."""
    p = str(pasta)
    if p.startswith(("\\\\", "//")):
        return True
    if sys.platform != "win32" or len(p) < 2 or p[1] != ":":
        return False
    try:
        import ctypes
        return ctypes.windll.kernel32.GetDriveTypeW(p[:2] + "\\") == 4          # DRIVE_REMOTE
    except (AttributeError, OSError):
        return False


def base_local() -> Path:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local) / "OpenFriM" / "rede"


def _nome(versao: bytes) -> str:
    try:
        commit = str(json.loads(versao.decode("utf-8")).get("commit") or "")
    except (ValueError, AttributeError):
        commit = ""
    if commit.isalnum():
        return commit[:12]
    import hashlib
    return "v" + hashlib.sha256(versao).hexdigest()[:12]


def _assinatura(exe: Path) -> tuple[int, int]:
    """Tamanho e data do OpenFriM.exe (o código vai dentro dele: exe regerado do mesmo commit também conta)."""
    st = exe.stat()
    return st.st_size, int(st.st_mtime)


def pronta(dest: Path, versao: bytes, origem: Path | None = None) -> bool:
    """A cópia local terminou, é desta versão e (com `origem`) do mesmo OpenFriM.exe (copy2 mantém a data)."""
    try:
        if not ((dest / MARCA).exists() and (dest / "versao.json").read_bytes() == versao):
            return False
        return origem is None or _assinatura(dest / "OpenFriM.exe") == _assinatura(origem / "OpenFriM.exe")
    except OSError:
        return False


def tamanho(pasta: Path) -> int:
    """Bytes dos ITENS (os.scandir: no Windows o tamanho vem com a listagem, sem abrir cada arquivo)."""
    tot = 0
    pilha = [pasta / i for i in ITENS]
    while pilha:
        p = pilha.pop()
        try:
            if p.is_dir():
                with os.scandir(p) as it:
                    for e in it:
                        if e.is_dir():
                            pilha.append(Path(e.path))
                        else:
                            tot += e.stat().st_size
            elif p.exists():
                tot += p.stat().st_size
        except OSError:
            pass
    return tot


def copiar(origem: Path, dest: Path, valida=None, progresso=None) -> Path:
    """Copia os ITENS de `origem` para `dest` (pasta temporária + renomear: outra instância nunca vê meia cópia).
    `valida(dest)`: a cópia que já está lá serve (outra instância aberta ao mesmo tempo terminou antes) → fica.
    `progresso(bytes copiados, total)` a cada arquivo (o aviso de nucleo/aviso_copia)."""
    tmp = dest.with_name(f"{dest.name}.tmp{os.getpid()}")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    total = tamanho(origem) if progresso else 0
    feito = [0]

    def copia(o, d):
        r = shutil.copy2(o, d)
        if progresso:
            try:
                feito[0] += os.path.getsize(d)
                progresso(feito[0], total)
            except OSError:
                pass
        return r
    try:
        for item in ITENS:
            o = origem / item
            if o.is_dir():
                shutil.copytree(o, tmp / item, copy_function=copia)
            else:
                copia(o, tmp / item)
        (tmp / MARCA).write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
        if dest.exists():
            if valida is not None and valida(dest):
                return dest
            _apagar_se_livre(dest)                 # cópia velha/incompleta com o mesmo nome
        try:
            os.replace(tmp, dest)
        except OSError:
            if not dest.exists():
                raise                              # senão: outra instância terminou a mesma cópia antes
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return dest


def _apagar_se_livre(pasta: Path) -> bool:
    """Apaga a pasta de uma versão se o OpenFriM.exe dela não estiver aberto (exe aberto não deixa renomear)."""
    exe = pasta / "OpenFriM.exe"
    if exe.exists():
        try:
            exe.rename(pasta / "OpenFriM.exe.apagar")
        except OSError:
            return False                           # em uso: fica para a próxima
    shutil.rmtree(pasta, ignore_errors=True)
    return not pasta.exists()


def limpar_antigas(base: Path, manter: Path) -> None:
    """Versões antigas (e temporárias abandonadas) que não estão abertas."""
    for p in base.iterdir() if base.exists() else ():
        if p.is_dir() and p.name != manter.name:
            _apagar_se_livre(p)


AVISO = "OpenFriM — 1ª abertura desta versão: copiando o programa da rede para este computador…"


def preparar(origem: Path, base: Path | None = None, aviso=None) -> Path | None:
    """Pasta local pronta com a mesma versão de `origem` (copia se preciso); None se não há versao.json.
    `aviso(texto)` = gerenciador de contexto com .andamento(copiados, total), aberto só quando há cópia a fazer
    (padrão nucleo.aviso_copia.Aviso: janela Win32 nativa, sem Qt — 18/dez: ~20 s sem retorno visual)."""
    try:
        versao = (origem / "versao.json").read_bytes()
    except OSError:
        return None
    base = base or base_local()
    dest = base / _nome(versao)
    if not pronta(dest, versao, origem):
        base.mkdir(parents=True, exist_ok=True)
        if aviso is None:
            from nucleo.aviso_copia import Aviso as aviso
        with aviso(AVISO) as av:
            copiar(origem, dest, lambda d: pronta(d, versao, origem), av.andamento)
        if not pronta(dest, versao, origem):
            raise OSError(f"cópia local incompleta: {dest}")
    try:
        limpar_antigas(base, dest)
    except OSError:
        pass
    return dest


def deve_copiar(exe: str, frozen: bool | None = None) -> bool:
    modo = os.environ.get(VARIAVEL, "")
    if modo == "0" or os.environ.get(ORIGEM):     # desligado, ou já é a cópia local
        return False
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    return frozen and (modo == "1" or na_rede(Path(exe).parent))


class _SemAviso:
    """Aviso que não mostra nada (linha de comando --print)."""

    def __init__(self, texto: str):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def andamento(self, copiados: int, total: int) -> None:
        pass


def lancar(argv: list[str], exe: str | None = None, frozen: bool | None = None, base: Path | None = None,
           abrir=subprocess.Popen, aviso=None) -> int | None:
    """Abre a cópia local. Devolve o código de saída (quem chamou termina) ou None = rodar aqui mesmo.
    aviso: ver preparar (--print: sem janela)."""
    exe = exe or sys.executable
    if not deve_copiar(exe, frozen):
        return None
    base = base or base_local()
    try:
        dest = preparar(Path(exe).resolve().parent, base, _SemAviso if "--print" in argv else aviso)
        if dest is None:
            return None
        env = dict(os.environ, **{ORIGEM: str(exe)})
        p = abrir([str(dest / "OpenFriM.exe"), *argv[1:]], env=env, cwd=os.getcwd())
    except Exception as e:  # noqa: BLE001 — qualquer falha: roda direto da rede, como antes
        try:
            base.mkdir(parents=True, exist_ok=True)
            (base / "erro.txt").write_text(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {exe}\n{e!r}\n", encoding="utf-8")
        except OSError:
            pass
        return None
    if "--print" in argv:                          # linha de comando: quem chamou espera a imagem e o código
        return p.wait()
    return 0
