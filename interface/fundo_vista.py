"""Fundo da vista 3D escolhido pelo usuário (⚙ Configurações › Fundo da vista, pedido de 16/dez): o do tema, branco,
degradê como o do SOLIDWORKS, cinza, escuro ou uma cor qualquer. Fica salvo em "vista/fundo" (e "vista/fundo_cor").
Vale só para as vistas da janela; as figuras exportadas continuam no fundo do tema claro."""
from __future__ import annotations

# chave → (nome no menu, cor de baixo, cor de cima ou None = cor única)
FUNDOS = {
    "tema": ("Do tema", None, None),
    "branco": ("Branco", "#ffffff", None),
    "solidworks": ("Degradê (SOLIDWORKS)", "#ffffff", "#b4c3d6"),
    "cinza": ("Cinza claro", "#d9dce1", None),
    "escuro": ("Escuro", "#1e2023", "#3a3e44"),
    "cor": ("Outra cor…", None, None),
}


def escolha(cfg) -> tuple[str, str | None, str | None]:
    """(chave, cor de baixo, cor de cima) salvos; chave desconhecida volta para "tema"."""
    k = str(cfg.value("vista/fundo", "tema"))
    if k not in FUNDOS:
        k = "tema"
    if k == "cor":
        return k, str(cfg.value("vista/fundo_cor", "#ffffff")), None
    return k, FUNDOS[k][1], FUNDOS[k][2]


def pintar(pl, cfg, tema: str) -> None:
    """Fundo de UMA vista conforme a escolha salva (ou o do tema)."""
    from interface import tema as T
    k, baixo, cima = escolha(cfg)
    if k == "tema" or baixo is None:
        T.fundo_vista(pl, tema)
    elif cima:
        pl.set_background(baixo, top=cima)
    else:
        pl.set_background(baixo)


def aplicar(j) -> None:
    """Pinta o fundo de todas as vistas da janela conforme a escolha (ou o do tema)."""
    for pl in (j._vistas() if hasattr(j, "_vistas") else [j.vista]):
        pintar(pl, j.cfg, j.tema)
        try:
            pl.render()
        except Exception:                                   # fora da tela não há janela para redesenhar
            pass


def definir(j, chave: str, cor: str | None = None) -> None:
    """Grava a escolha e aplica. chave "cor" usa a cor dada (ou abre o seletor de cor)."""
    if chave == "cor" and cor is None:
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(str(j.cfg.value("vista/fundo_cor", "#ffffff"))), j, "Cor do fundo da vista")
        if not c.isValid():
            return
        cor = c.name()
    j.cfg.setValue("vista/fundo", chave if chave in FUNDOS else "tema")
    if cor is not None:
        j.cfg.setValue("vista/fundo_cor", cor)
    aplicar(j)


def menu(j, m) -> None:
    """Submenu "Fundo da vista" no menu m, com a escolha atual marcada."""
    from PySide6.QtGui import QActionGroup
    sub = m.addMenu("Fundo da vista")
    grupo = QActionGroup(sub)
    atual = escolha(j.cfg)[0]
    for k, (nome, _, _) in FUNDOS.items():
        a = sub.addAction(nome)
        a.setCheckable(True)
        a.setChecked(k == atual)
        grupo.addAction(a)
        a.triggered.connect(lambda _=False, k=k: definir(j, k))
    return sub
