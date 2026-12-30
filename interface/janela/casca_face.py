""""Face da casca" também na aba 7 Resultados (casca-4, 29/dez: "no SOLIDWORKS dá para ver a parte de baixo, a de
cima e a do meio da casca" — o combo existia só no painel Exibição e o usuário não achou). Só aparece no modelo de
análise Cascas; é o mesmo valor do combo do painel (os dois andam juntos e ficam nas configurações)."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox

from interface.janela.cascas import FACES_CASCA

DICA = ("Face da casca onde se lê a tensão, como o Topo/Fundo do SOLIDWORKS Simulation: superior (topo), inferior "
        "(fundo), meio da espessura (só membrana) ou a pior das duas faces")


def combo_resultados(j, p) -> None:
    """Combo "Face da casca" na faixa da aba 7 (coluna própria, escondida em Barras)."""
    cb = j.cb_face_res = QComboBox(toolTip=DICA)
    cb.addItems(list(FACES_CASCA))
    cb.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    cb.setCurrentText(str(j.cfg.value("vista/face_casca", "Pior das faces")))
    cb.currentTextChanged.connect(lambda t: escolher(j, t))
    j.col_face_casca = p.widget(cb, "Face da casca")
    from interface.dica_campos import instalar
    instalar(j.col_face_casca)                          # balão animado no rótulo (interface.dica_campo_casca)
    modelo = getattr(j, "cb_modelo", None)
    j.col_face_casca.setVisible(modelo is not None and modelo.currentData() in ("cascas", "inteligente"))


def escolher(j, face: str) -> None:
    """Uma face escolhida (na faixa ou no painel): os dois combos mostram a mesma, grava e redesenha uma vez."""
    if face not in FACES_CASCA:
        return
    for nome in ("cb_face", "cb_face_res"):
        cb = getattr(j, nome, None)
        if cb is not None and cb.currentText() != face:
            cb.blockSignals(True)
            cb.setCurrentText(face)
            cb.blockSignals(False)
    j.cfg.setValue("vista/face_casca", face)
    if getattr(j, "proj", None) is not None:
        j.desenhar()


def mostrar(j, em_cascas: bool) -> bool:
    """Coluna visível só em Cascas; devolve se mudou (a faixa recompacta)."""
    col = getattr(j, "col_face_casca", None)
    if col is None or col.isVisibleTo(col.parentWidget()) == em_cascas:
        return False
    col.setVisible(em_cascas)
    return True
