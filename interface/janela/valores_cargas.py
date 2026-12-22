"""Botões da barra de cima lembrados entre as sessões: "Valores das cargas" (16/dez) mostra ou esconde os números
das cargas (kN/m, kN, kN·m) junto das setas, à parte do "Mostrar valores" dos resultados; "Legenda" (22/dez) mostra
ou esconde a legenda dos perfis / materiais na vista (as figuras do relatório continuam com legenda)."""
from __future__ import annotations

from PySide6.QtGui import QAction

from interface.icones import icone

CHAVE = "vista/valores_cargas"
CHAVE_LEGENDA = "vista/legenda_perfis"


def acao_valores_cargas(j) -> QAction:
    """Cria j.ac_valores_cargas (marcável, ligado por padrão) e redesenha a vista ao trocar."""
    a = QAction(icone("valores_cargas"), "Valores das cargas", j)
    a.setCheckable(True)
    a.setChecked(str(j.cfg.value(CHAVE, "1")) != "0")
    a.setToolTip("Mostrar / esconder os valores das cargas aplicadas (kN/m, kN, kN·m) junto das setas")

    def trocar(on: bool):
        j.cfg.setValue(CHAVE, "1" if on else "0")
        if getattr(j, "proj", None):
            j.desenhar()
    a.toggled.connect(trocar)
    j.ac_valores_cargas = a
    return a


def mostrar(j) -> bool:
    """Os números das cargas aparecem? (sem o botão, como antes: segue o "Mostrar valores")."""
    a = getattr(j, "ac_valores_cargas", None)
    return a.isChecked() if a is not None else j.ck_valores.isChecked()


def acao_legenda_perfis(j) -> QAction:
    """Cria j.ac_legenda_perfis (marcável, ligado por padrão) e redesenha a vista ao trocar."""
    a = QAction(icone("legenda"), "Legenda", j)
    a.setCheckable(True)
    a.setChecked(str(j.cfg.value(CHAVE_LEGENDA, "1")) != "0")
    a.setToolTip("Mostrar / esconder a legenda dos perfis (ou materiais) na vista — as figuras do relatório "
                 "continuam com legenda")

    def trocar(on: bool):
        j.cfg.setValue(CHAVE_LEGENDA, "1" if on else "0")
        if getattr(j, "proj", None):
            j.desenhar()
    a.toggled.connect(trocar)
    j.ac_legenda_perfis = a
    return a


def legenda_perfis(j, pl) -> bool:
    """A legenda dos perfis aparece neste desenho? Na vista segue o botão; em figuras (relatório, print) sempre."""
    a = getattr(j, "ac_legenda_perfis", None)
    return a is None or pl is not getattr(j, "vista", None) or a.isChecked()
