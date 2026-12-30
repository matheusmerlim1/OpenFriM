"""Compila docs/OpenFriM-Instalador.exe (raiz da página do projeto) com o csc.exe do .NET Framework que vem no
Windows. uso: python -P ferramentas/gerar_instalador.py
--teste=<url do zip>,<pasta> gera <pasta>/teste.exe, que baixa dessa url e não toca no registro nem nos atalhos de
verdade (usado por testes/test_instalador.py); --chave=<base64> troca a chave pública (só com --teste: par temporário
do teste).
A chave pública embutida vem de nucleo/seguranca/chave_publica.py; vazia, o instalador de produção não é compilado
(ele recusaria toda atualização)."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ / "ferramentas" / "instalador"
CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
SAIDA = RAIZ / "docs" / "OpenFriM-Instalador.exe"
sys.path.insert(0, str(RAIZ))
from nucleo.seguranca.chave_publica import CHAVE_PUBLICA  # noqa: E402

extra, chave, teste = [], CHAVE_PUBLICA.strip(), False
for a in sys.argv[1:]:
    if a.startswith("--chave="):
        chave = a[8:].strip()
    if a.startswith("--teste="):
        teste = True
        url, pasta = a[8:].split(",", 1)
        SAIDA = Path(pasta) / "teste.exe"
        cs = Path(pasta) / "Teste.cs"
        cs.write_text(f'static class Teste {{ public const string Url = @"{url}", Pasta = @"{pasta}"; }}', encoding="utf-8")
        extra = ["/define:TESTE", str(cs)]

if any(a.startswith("--chave=") for a in sys.argv[1:]) and not teste:
    sys.exit("--chave só vale com --teste (a de produção vem de nucleo/seguranca/chave_publica.py)")
if not chave and not teste:
    sys.exit("ERRO: nucleo/seguranca/chave_publica.py sem a chave pública (CHAVE_PUBLICA). Crie o par com "
             "python -P ferramentas/assinar_release.py --gerar-par e copie a pública para lá.")
if any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=" for c in chave):
    sys.exit("ERRO: chave pública inválida (base64)")
gerado = Path(tempfile.mkdtemp(prefix="openfrim-inst-"))
(gerado / "Chave.cs").write_text(f'static class ChavePublica {{ public const string Base64 = "{chave}"; }}',
                                 encoding="utf-8")
extra.append(str(gerado / "Chave.cs"))
cmd = [str(CSC), "/nologo", "/target:winexe", "/optimize+", "/codepage:65001", "/platform:anycpu", f"/out:{SAIDA}",
       f"/win32icon:{RAIZ / 'interface' / 'recursos' / 'openfrim.ico'}", f"/win32manifest:{FONTE / 'app.manifest'}",
       f"/resource:{FONTE / 'licenca_opensees.txt'},licenca.txt",
       "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", "/r:System.Core.dll", "/r:Microsoft.CSharp.dll",
       "/r:System.Numerics.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
       str(FONTE / "Instalador.cs"), *extra]
cod = subprocess.call(cmd)
(gerado / "Chave.cs").unlink(missing_ok=True)
gerado.rmdir()
if cod == 0:
    print(f"{SAIDA} ({SAIDA.stat().st_size // 1024} KB)")
sys.exit(cod)
