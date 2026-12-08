"""Gera dist/opensees-interface/opensees-interface.exe (pasta única; o OpenSees.exe NÃO vai junto — o usuário instala
e aponta em Arquivo › Configurar OpenSees). uso: python -P ferramentas/gerar_exe.py"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DIST = sys.argv[1] if len(sys.argv) > 1 else str(RAIZ / "dist")
cmd = [sys.executable, "-P", "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", DIST, "--windowed", "--onedir",
       "--name", "opensees-interface", "--add-data", f"{RAIZ / 'nucleo' / 'dados'};nucleo/dados",
       "--collect-submodules", "vtkmodules", "--collect-data", "pyvista",
       "--exclude-module", "tkinter", "--exclude-module", "IPython", "--exclude-module", "jupyter",
       "--exclude-module", "PyQt5", "--exclude-module", "PyQt6",
       str(RAIZ / "opensees_interface.py")]
sys.exit(subprocess.call(cmd, cwd=RAIZ))
