"""Empacota o núcleo para a versão web: docs/app/nucleo.zip (lido pelo Pyodide) e o ?v= dos arquivos da página, que
fura o cache do GitHub Pages. Rodar sempre que mexer em nucleo/ ou em docs/app (testes/test_web.py confere).
uso: python -P ferramentas/gerar_web.py"""
import hashlib
import io
import re
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "docs" / "app"


def _texto(p: Path) -> bytes:
    return p.read_bytes().replace(b"\r\n", b"\n")          # mesmo pacote com o git em CRLF ou LF


def arquivos() -> dict[str, bytes]:
    nucleo = RAIZ / "nucleo"
    return {p.relative_to(RAIZ).as_posix(): _texto(p) for p in sorted(nucleo.rglob("*"))
            if p.suffix in (".py", ".json") and "__pycache__" not in p.parts
            and not (p.suffix == ".json" and p.parent.name == "idioma")}    # web em português: sem os dicionários


def pacote() -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for nome, dados in arquivos().items():
            z.writestr(zipfile.ZipInfo(nome, (2026, 1, 1, 0, 0, 0)), dados, zipfile.ZIP_DEFLATED)
    return b.getvalue()


def versao() -> str:
    h = hashlib.sha256()
    for nome, dados in arquivos().items():
        h.update(nome.encode() + b"\0" + dados)
    for nome in ("app.css", "app.js", "desenho.js", "painel.js", "trabalhador.js"):
        h.update(_texto(APP / nome))
    return h.hexdigest()[:10]


if __name__ == "__main__":
    (APP / "nucleo.zip").write_bytes(pacote())
    pag = APP / "index.html"
    pag.write_text(re.sub(r"\?v=\w+", f"?v={versao()}", pag.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print(f"docs/app/nucleo.zip ({(APP / 'nucleo.zip').stat().st_size // 1024} KB), v={versao()}")
