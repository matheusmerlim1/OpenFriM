"""Botão "Valores das cargas" na barra de cima (pedido de 16/dez): mostra ou esconde os números das cargas
(kN/m, kN, kN·m) junto das setas, à parte do "Mostrar valores" dos resultados. Lembrado entre as sessões."""
from __future__ import annotations

from PySide6.QtGui import QAction

from interface.icones import icone

CHAVE = "vista/valores_cargas"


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
