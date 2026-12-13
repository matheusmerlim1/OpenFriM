"""Compila docs/OpenFriM-Instalador.exe (raiz da página do projeto) com o csc.exe do .NET Framework que vem no
Windows. uso: python -P ferramentas/gerar_instalador.py"""
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ / "ferramentas" / "instalador"
CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
SAIDA = RAIZ / "docs" / "OpenFriM-Instalador.exe"

cmd = [str(CSC), "/nologo", "/target:winexe", "/optimize+", "/codepage:65001", "/platform:anycpu", f"/out:{SAIDA}",
       f"/win32icon:{RAIZ / 'interface' / 'recursos' / 'openfrim.ico'}", f"/win32manifest:{FONTE / 'app.manifest'}",
       f"/resource:{FONTE / 'licenca_opensees.txt'},licenca.txt",
       "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", "/r:System.Core.dll", "/r:Microsoft.CSharp.dll",
       "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll", str(FONTE / "Instalador.cs")]
cod = subprocess.call(cmd)
if cod == 0:
    print(f"{SAIDA} ({SAIDA.stat().st_size // 1024} KB)")
sys.exit(cod)
