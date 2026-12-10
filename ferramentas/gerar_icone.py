"""Gera interface/recursos/openfrim.ico (executável) e openfrim.png a partir do desenho de interface/icone_app.py.
uso: python -P ferramentas/gerar_icone.py"""
import io
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def gerar(pasta: Path = RAIZ / "interface" / "recursos") -> Path:
    from PIL import Image
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtWidgets import QApplication
    from interface.icone_app import TAMANHOS, desenhar
    _app = QApplication.instance() or QApplication([])  # noqa: F841 — QPixmap precisa da aplicação
    pasta.mkdir(parents=True, exist_ok=True)
    imagens = []
    for t in TAMANHOS:
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        desenhar(t).save(buf, "PNG")
        imagens.append(Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA"))
    imagens[-1].save(pasta / "openfrim.png")
    ico = pasta / "openfrim.ico"
    imagens[-1].save(ico, format="ICO", sizes=[(t, t) for t in TAMANHOS])
    return ico


if __name__ == "__main__":
    print(gerar())
