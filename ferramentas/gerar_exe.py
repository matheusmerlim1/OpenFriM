"""Gera dist/OpenFriM/OpenFriM.exe (pasta única; o OpenSees.exe NÃO vai junto: o instalador da página
o baixa do site oficial) e o pacote do release, dist/OpenFriM-windows.zip + .sig (assinatura Ed25519, a única que o
instalador aceita) + .sha256 (instaladores antigos), e o manifesto assinado dos arquivos do programa
(nucleo/seguranca/integridade.py). A chave privada vem de fora do repositório (ferramentas/assinar_release.py); sem
ela o pacote sai SEM assinatura e o instalador recusa.
uso: python -P ferramentas/gerar_exe.py"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
NOME = "OpenFriM"
ICONE = RAIZ / "interface" / "recursos" / "openfrim.ico"
if not ICONE.exists():                         # ícone do .exe: mesmo desenho de interface/icone_app.py
    subprocess.check_call([sys.executable, "-P", str(RAIZ / "ferramentas" / "gerar_icone.py")], cwd=RAIZ)


def em_uso(exe: Path) -> bool:
    """OpenFriM.exe aberto (pelo usuário) fica travado para escrita: o PyInstaller apagaria a pasta pela metade."""
    if not exe.exists():
        return False
    try:
        with open(exe, "ab"):
            return False
    except PermissionError:
        return True


DIST = sys.argv[1] if len(sys.argv) > 1 else str(RAIZ / "dist")
if em_uso(Path(DIST) / NOME / f"{NOME}.exe"):
    DIST = str(RAIZ / "dist_novo")
    print(f"{NOME}.exe está aberto: gerando em {DIST} (troque a pasta depois de fechar o programa)")
cmd = [sys.executable, "-P", "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", DIST, "--windowed", "--onedir",
       "--name", NOME, "--icon", str(ICONE),
       "--add-data", f"{RAIZ / 'nucleo' / 'dados'};nucleo/dados",
       "--add-data", f"{RAIZ / 'nucleo' / 'idioma' / '*.json'};nucleo/idioma",     # dicionários en_/es_ (⚙ › Idioma)
       "--collect-submodules", "vtkmodules", "--collect-data", "pyvista",
       # todo módulo do programa entra, mesmo carregado por __import__("...") (16/dez: faltou interface.busca_perfil)
       "--collect-submodules", "interface", "--collect-submodules", "nucleo",
       # PyNite fica FORA do .exe: o instalador baixa se o usuário marcar (o programa só lista motor instalado)
       "--exclude-module", "Pynite", "--exclude-module", "prettytable",
       "--exclude-module", "tkinter", "--exclude-module", "IPython", "--exclude-module", "jupyter",
       "--exclude-module", "PyQt5", "--exclude-module", "PyQt6",
       # opcionais de dependências, sem uso no programa (18/dez: −28 MB na pasta que se copia da rede)
       "--exclude-module", "pandas", "--exclude-module", "cryptography",
       # pkg_resources/setuptools traziam um gancho de início (pyi_rth_pkgres) que carregava ssl/asyncio antes do
       # programa; pytest/pygments só entram por módulos de teste das bibliotecas
       "--exclude-module", "pkg_resources", "--exclude-module", "setuptools", "--exclude-module", "_distutils_hack",
       "--exclude-module", "pytest", "--exclude-module", "_pytest", "--exclude-module", "pygments",
       str(RAIZ / "opensees_interface.py")]
cod = subprocess.call(cmd, cwd=RAIZ)
if cod == 0:                                   # commit de onde o exe saiu → o programa sabe se há versão nova no GitHub
    sys.path.insert(0, str(RAIZ))
    from nucleo.atualizacao import gravar_versao
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    data = subprocess.run(["git", "log", "-1", "--format=%cI"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    print("versão:", gravar_versao(Path(DIST) / NOME, sha, data))
    shutil.copy2(RAIZ / "docs" / "OpenFriM-Instalador.exe", Path(DIST) / NOME)    # renova o instalador na atualização
    sys.path.insert(0, str(RAIZ / "ferramentas"))
    import assinar_release as AR
    try:
        chave = AR.carregar_privada()
    except AR.SemChave as e:
        chave = None
        print(f"AVISO: {e} — pacote e manifesto SEM assinatura (o instalador vai recusar esta versão)")
    if chave is not None:
        print("manifesto:", AR.manifesto(Path(DIST) / NOME, chave))
    pacote = Path(shutil.make_archive(str(Path(DIST) / f"{NOME}-windows"), "zip", DIST, NOME))
    resumo = hashlib.sha256(pacote.read_bytes()).hexdigest()
    Path(f"{pacote}.sha256").write_text(f"{resumo}  {pacote.name}\n", encoding="ascii", newline="\n")
    if chave is not None:
        print("assinatura:", AR.assinar(pacote, chave))
    print(f"pacote: {pacote} ({pacote.stat().st_size / 1e6:.0f} MB)")
sys.exit(cod)
