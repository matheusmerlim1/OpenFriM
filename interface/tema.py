"""Tema claro / escuro: janelas do Qt (esquema de cores do sistema) e a vista 3D (fundo, textos, rótulos).

O escuro segue o SOLIDWORKS: painéis escuros e a vista com degradê cinza (escuro embaixo), onde as arestas
escuras dos perfis ainda aparecem. Figuras exportadas (relatório, PowerPoint) saem sempre no claro.
O "caesar" imita as cores do CAESAR II (pedido 14/dez): janelas no esquema claro, barra de status verde, vista 3D
branca e barras azul-aço (como os tubos). Não fixa paleta nem estilo na aplicação: paleta fixada "gruda" nos
widgets ocultos e o escuro seguinte sai pela metade.
"""
from __future__ import annotations

TEMAS = {
    "claro": {"nome": "Claro", "fundo": "white", "fundo_topo": None, "texto": "black", "rotulo_fundo": "white",
              "texto_rgb": (0.0, 0.0, 0.0), "barra": "#1565c0"},
    "escuro": {"nome": "Escuro", "fundo": "#33393f", "fundo_topo": "#69737d", "texto": "#f2f2f2",
               "rotulo_fundo": "#2b2f33", "texto_rgb": (0.95, 0.95, 0.95), "barra": "#1565c0"},
    "caesar": {"nome": "CAESAR II", "fundo": "white", "fundo_topo": None, "texto": "black", "rotulo_fundo": "white",
               "texto_rgb": (0.0, 0.0, 0.0), "barra": "#7b9cc2", "barra_perfil": "#8eaacb"},
}
# texto de ajuda dos painéis (UX A08/A09, 25/dez): #555 fixo dava 1,85:1 no escuro e #8a949c/#9aa5ad 2,3–2,8:1 no
# claro; estas cores dão ≥ 4,5:1 (WCAG AA) nos fundos de janela de cada tema (test_ux_contraste)
AJUDA = {"claro": "#56606a", "escuro": "#b4bdc3"}
ESTILO_STATUS_CAESAR = "QStatusBar { background: #8dc63f; color: white; } QStatusBar QLabel { color: white; }"
PADRAO = "claro"


def valido(nome) -> str:
    return nome if nome in TEMAS else PADRAO


def cores(nome) -> dict:
    return TEMAS[valido(nome)]


def aplicar_qt(app, nome) -> None:
    """Esquema de cores das janelas. O estilo 'windows11' e o 'fusion' seguem o esquema; o 'windowsvista' não
    tem escuro — nele o escuro troca para o fusion."""
    from PySide6.QtCore import Qt
    nome = valido(nome)
    if app is None:
        return
    if nome == "escuro" and app.style().name().lower() not in ("windows11", "fusion"):
        app.setStyle("fusion")
    alvo = Qt.ColorScheme.Dark if nome == "escuro" else Qt.ColorScheme.Light
    dicas = app.styleHints()
    if hasattr(dicas, "setColorScheme"):
        dicas.setColorScheme(alvo)
    segue = hasattr(dicas, "setColorScheme") and dicas.colorScheme() == alvo
    if getattr(app, "_paleta_tema", False) or not segue:
        # a plataforma não seguiu o esquema (Qt antigo, 'offscreen'…): paleta montada à mão
        app.setPalette(paleta_escura() if nome == "escuro" else app.style().standardPalette())
        app._paleta_tema = nome == "escuro"
    refazer_paleta(app)


def refazer_paleta(app) -> None:
    """Widget criado num tema e ainda não mostrado ficava com as cores do outro (15/dez: textos brancos no claro,
    no painel de propriedades do gráfico): o Qt não refaz a paleta dele. O aviso de paleta nova vai a todos."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtWidgets import QApplication
    app.processEvents()
    for w in app.allWidgets():
        if not w.testAttribute(Qt.WidgetAttribute.WA_SetPalette):
            QApplication.sendEvent(w, QEvent(QEvent.Type.ApplicationPaletteChange))
    repintar_ajudas(app)


def cor_ajuda(app=None) -> str:
    """Cor do texto de ajuda para o tema que está na tela."""
    from PySide6.QtWidgets import QApplication
    app = app or QApplication.instance()
    return AJUDA["escuro" if app is not None and escuro_na_tela(app) else "claro"]


def ajuda(lb, extra: str = ""):
    """Rótulo de ajuda na cor do tema (refeita ao trocar de tema). 'extra' = mais estilo (ex. 'font-size: 8pt;')."""
    lb.setProperty("ajuda_tema", extra)
    lb.setStyleSheet(f"color: {cor_ajuda()}; {extra}".strip())
    return lb


def repintar_ajudas(app) -> None:
    """Rótulos marcados por ajuda() com a cor do tema atual."""
    cor = cor_ajuda(app)
    for w in app.allWidgets():
        extra = w.property("ajuda_tema")
        if extra is not None:
            w.setStyleSheet(f"color: {cor}; {extra}".strip())


def paleta_escura():
    from PySide6.QtGui import QColor, QPalette
    p = QPalette()
    R = QPalette.ColorRole
    for papel, cor in ((R.Window, "#2b2d30"), (R.WindowText, "#e8e8e8"), (R.Base, "#1e1f22"),
                       (R.AlternateBase, "#2b2d30"), (R.ToolTipBase, "#3c3f41"), (R.ToolTipText, "#e8e8e8"),
                       (R.Text, "#e8e8e8"), (R.Button, "#3c3f41"), (R.ButtonText, "#e8e8e8"),
                       (R.BrightText, "#ff5252"), (R.Link, "#64b5f6"), (R.Highlight, "#2f65ca"),
                       (R.HighlightedText, "#ffffff"), (R.PlaceholderText, "#8c8c8c"), (R.Mid, "#45484b"),
                       (R.Dark, "#1b1c1e"), (R.Light, "#505356"), (R.Midlight, "#45484b"), (R.Shadow, "#111111")):
        p.setColor(papel, QColor(cor))
    for papel in (R.WindowText, R.Text, R.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, papel, QColor("#7a7a7a"))
    return p


def aplicar_status(barra, nome) -> None:
    """Barra de status verde no tema CAESAR (folha de estilo só nela, não na aplicação). Fora dele fica uma folha
    neutra: limpar a folha faz o Qt devolver à barra a paleta de quando ela foi aplicada (e o escuro não pegaria)."""
    barra.setStyleSheet(ESTILO_STATUS_CAESAR if valido(nome) == "caesar" else "QStatusBar { }")


def escuro_na_tela(app) -> bool:
    """A janela está escura? (esquema do Qt ou paleta montada à mão)."""
    return app.palette().window().color().lightness() < 128


def fundo_vista(pl, nome) -> None:
    c = cores(nome)
    if c["fundo_topo"]:
        pl.set_background(c["fundo"], top=c["fundo_topo"])
    else:
        pl.set_background(c["fundo"])
