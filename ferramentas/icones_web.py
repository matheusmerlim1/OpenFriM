"""Ícones da versão web = os mesmos do programa: desenha com o QPainter de interface/icones*.py e grava PNG em
docs/app/icones/ (a página fica com a cara do OpenFriM de Windows). Rodar quando mudar um ícone.
uso: python -P ferramentas/icones_web.py"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PASTA = RAIZ / "docs" / "app" / "icones"
TAM = 48
DO_PROGRAMA = ("membro", "estr_perfil", "secao", "rodar", "res_desloc", "res_esforco", "norma", "razao", "tabela",
               "legenda", "valores", "combinacao", "fixacao", "forca", "ok", "cancelar", "plano", "vista_iso", "vista_xy",
               "vista_xz", "vista_yz", "relatorio", "diagrama", "opcoes_grafico", "normal", "material", "padrao")
DA_BARRA = ("novo", "abrir", "inicio")


def gerar(pasta: Path = PASTA) -> list[Path]:
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface.icones import icone
    from interface.icones_arquivo import icone_arquivo
    pasta.mkdir(parents=True, exist_ok=True)
    out = []
    for nome in DO_PROGRAMA:
        p = pasta / f"{nome}.png"
        icone(nome, TAM).pixmap(TAM, TAM).save(str(p))
        out.append(p)
    for nome in DA_BARRA:
        p = pasta / f"{nome}.png"
        icone_arquivo(nome).pixmap(TAM, TAM).save(str(p))
        out.append(p)
    from PySide6.QtWidgets import QStyle                  # pasta dos grupos da árvore (Materiais, Cargas externas…)
    p = pasta / "pasta.png"
    QApplication.instance().style().standardIcon(QStyle.SP_DirIcon).pixmap(TAM, TAM).save(str(p))
    out.append(p)
    return out


if __name__ == "__main__":
    print(f"{len(gerar())} ícones em {PASTA.relative_to(RAIZ)}")
