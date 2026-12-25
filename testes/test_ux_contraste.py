"""UX A08/A09 (25/dez): texto de ajuda dos painéis com contraste WCAG AA (≥ 4,5:1) nos dois temas — o #555 fixo dava
1,85:1 no tema escuro e #8a949c / #9aa5ad 2,78 / 2,26:1 no claro. A razão é calculada das cores definidas."""
import re
from pathlib import Path

from PySide6.QtWidgets import QApplication, QLabel

from interface import tema as T

RAIZ = Path(__file__).resolve().parent.parent
FUNDOS = {"claro": ["#ffffff", "#f0f0f0", "#f3f3f3", "#e6e6e6"],          # janela/base do Windows 11 e do fusion
          "escuro": ["#202020", "#2b2b2b", "#2b2d30", "#1e1f22", "#33393f", "#3c3f41"]}


def luminancia(cor: str) -> float:
    h = cor.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def razao(a: str, b: str) -> float:
    la, lb = luminancia(a), luminancia(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_formula_wcag():
    assert round(razao("#000000", "#ffffff"), 1) == 21.0 and round(razao("#767676", "#ffffff"), 2) == 4.54


def test_ajuda_aa_nos_dois_temas():
    for nome, fundos in FUNDOS.items():
        for f in fundos:
            assert razao(T.AJUDA[nome], f) >= 4.5, (nome, T.AJUDA[nome], f, round(razao(T.AJUDA[nome], f), 2))


def test_nenhuma_ajuda_com_cor_fixa_antiga():
    rx = re.compile(r'setStyleSheet\("color: #(?:555|8a949c|9aa5ad)[;"]')
    achados = [f"{p.relative_to(RAIZ)}:{i}" for p in (RAIZ / "interface").rglob("*.py")
               for i, linha in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if rx.search(linha)]
    assert achados == []


def test_rotulo_de_ajuda_troca_com_o_tema():
    app = QApplication.instance() or QApplication([])
    lb = T.ajuda(QLabel("ajuda"), "font-size: 8pt;")
    try:
        T.aplicar_qt(app, "escuro")
        assert T.AJUDA["escuro"] in lb.styleSheet() and "font-size: 8pt" in lb.styleSheet()
        T.aplicar_qt(app, "claro")
        assert T.AJUDA["claro"] in lb.styleSheet()
    finally:
        T.aplicar_qt(app, "claro")
