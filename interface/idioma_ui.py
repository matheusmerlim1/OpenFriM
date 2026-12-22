"""⚙ Configurações › Idioma / Language / Idioma: Português, English, Español.

Grava "geral/idioma" nas configurações; a troca vale ao reiniciar (os ganchos do Qt são instalados antes de criar a
janela — interface/idioma_qt.py). Oferece reiniciar na hora."""
from __future__ import annotations

import sys
from pathlib import Path

from nucleo import idioma as I
from interface.idioma_qt import CHAVE, escolhido

TITULO = "Idioma / Language / Idioma"
AVISO = {"pt": "O idioma muda ao reiniciar o programa. Reiniciar agora?",
         "en": "The language changes when the program restarts. Restart now?",
         "es": "El idioma cambia al reiniciar el programa. ¿Reiniciar ahora?"}


def menu(j, m):
    """Submenu do idioma no menu ⚙ (marca o gravado)."""
    from PySide6.QtGui import QActionGroup
    sub = m.addMenu(TITULO)
    grupo = QActionGroup(sub)
    atual = escolhido(j.cfg)
    for cod, nome in I.IDIOMAS.items():
        a = sub.addAction(nome)
        a.setCheckable(True)
        a.setChecked(cod == atual)
        a.setProperty("idioma", cod)
        grupo.addAction(a)
        a.triggered.connect(lambda _=False, c=cod: definir(j, c))
    return sub


def definir(j, cod: str, perguntar: bool = True) -> bool:
    """Grava o idioma escolhido; devolve True se mudou. Pergunta se reinicia (no idioma novo)."""
    cod = I._valido(cod)
    if cod == escolhido(j.cfg) and str(j.cfg.value(CHAVE, "")) == cod:
        return False
    j.cfg.setValue(CHAVE, cod)
    j.cfg.sync()
    j.log(f"Idioma: {I.IDIOMAS[cod]} — vale ao reiniciar o programa.")
    if not perguntar or j.vista.iren is None:            # fora da tela (testes, scripts): só grava
        return True
    from PySide6.QtWidgets import QMessageBox
    r = QMessageBox.question(j, TITULO, AVISO[cod], QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
    if r == QMessageBox.Yes:
        reiniciar(j)
    return True


def comando() -> tuple[str, list[str]]:
    """Programa e argumentos para abrir o OpenFriM de novo (executável ou fontes)."""
    if getattr(sys, "frozen", False):
        return sys.executable, sys.argv[1:]
    raiz = Path(__file__).resolve().parent.parent
    return sys.executable, ["-P", str(raiz / "opensees_interface.py"), *sys.argv[1:]]


def reiniciar(j) -> bool:
    """Fecha a janela (pergunta se salva) e abre o programa de novo com o modelo atual."""
    proj = getattr(j, "proj", None)
    arq = str(proj.arquivo) if proj is not None and getattr(proj, "arquivo", None) and Path(
        str(proj.arquivo)).is_file() else None
    if not j.close():
        return False
    from PySide6.QtCore import QProcess
    from PySide6.QtWidgets import QApplication
    prog, args = comando()
    if arq and arq not in args:
        args = [a for a in args if not Path(a).is_file()] + [arq]
    QProcess.startDetached(prog, args)
    QApplication.quit()
    return True
