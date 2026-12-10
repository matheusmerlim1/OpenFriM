"""Gera dist/opensees-interface/opensees-interface.exe (pasta única; o OpenSees.exe NÃO vai junto — o usuário instala
e aponta em Arquivo › Configurar OpenSees). uso: python -P ferramentas/gerar_exe.py"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ICONE = RAIZ / "interface" / "recursos" / "openfrim.ico"
if not ICONE.exists():                         # ícone do .exe: mesmo desenho de interface/icone_app.py
    subprocess.check_call([sys.executable, "-P", str(RAIZ / "ferramentas" / "gerar_icone.py")], cwd=RAIZ)
DIST = sys.argv[1] if len(sys.argv) > 1 else str(RAIZ / "dist")
cmd = [sys.executable, "-P", "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", DIST, "--windowed", "--onedir",
       "--name", "opensees-interface", "--icon", str(ICONE),
       "--add-data", f"{RAIZ / 'nucleo' / 'dados'};nucleo/dados",
       "--collect-submodules", "vtkmodules", "--collect-data", "pyvista",
       "--exclude-module", "tkinter", "--exclude-module", "IPython", "--exclude-module", "jupyter",
       "--exclude-module", "PyQt5", "--exclude-module", "PyQt6",
       str(RAIZ / "opensees_interface.py")]
cod = subprocess.call(cmd, cwd=RAIZ)
if cod == 0:                                   # commit de onde o exe saiu → o programa sabe se há versão nova no GitHub
    sys.path.insert(0, str(RAIZ))
    from nucleo.atualizacao import gravar_versao
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    data = subprocess.run(["git", "log", "-1", "--format=%cs"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    print("versão:", gravar_versao(Path(DIST) / "opensees-interface", sha, data))
sys.exit(cod)
