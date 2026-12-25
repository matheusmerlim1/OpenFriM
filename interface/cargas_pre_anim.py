"""Animações da janela Cargas pré-estabelecidas (pedido de 22/dez: "adicione animação, tudo tudo"): abrir/fechar
categorias (animação nativa da árvore), filtro da busca e cartão do item entrando em fade (150–250 ms, ease-out) e
aviso rápido ("toast") ao aplicar. Sem temporizador parado: cada animação roda uma vez e acaba.

Chave geral: configuração "geral/animacoes" (padrão ligada; outra tela pode criar o botão "Animações"). Testes:
INSTANTANEO = True (ou a variável OPENFRIM_SEM_ANIMACAO) termina tudo na hora, sem depender do tempo."""
from __future__ import annotations

import os

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel
from interface.temporizador import depois

CHAVE = "geral/animacoes"
INSTANTANEO = False                    # testes: termina as animações na hora
DURACAO = {"cartao": 220, "filtro": 160, "toast": 200}
TOAST_MS = 2600


def ligadas(cfg=None) -> bool:
    """Animações ligadas? Falso em INSTANTANEO, com OPENFRIM_SEM_ANIMACAO ou com "geral/animacoes" desligada."""
    if INSTANTANEO or os.environ.get("OPENFRIM_SEM_ANIMACAO"):
        return False
    if cfg is None:
        return True
    v = cfg.value(CHAVE, True)
    return str(v).strip().lower() not in ("false", "0", "no", "nao", "não", "")


def _fim(w):
    try:
        w.setGraphicsEffect(None)                       # sem efeito parado: desenho normal (e mais leve)
    except RuntimeError:
        pass
    w._ofm_anim = None


def aparecer(w, tipo: str = "cartao", cfg=None):
    """Fade-in do widget (opacidade 0 → 1, ease-out). Desligadas: só mostra."""
    if w is None:
        return None
    w.setVisible(True)
    ant = getattr(w, "_ofm_anim", None)
    if ant is not None:
        ant.stop()
        _fim(w)
    if not ligadas(cfg):
        return None
    ef = QGraphicsOpacityEffect(w)
    ef.setOpacity(0.0)
    w.setGraphicsEffect(ef)
    a = QPropertyAnimation(ef, b"opacity", w)
    a.setDuration(DURACAO.get(tipo, 200))
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.finished.connect(lambda: _fim(w))
    w._ofm_anim = a
    a.start()
    return a


def terminar(w) -> None:
    """Leva a animação do widget ao fim na hora (testes, fechar a janela)."""
    a = getattr(w, "_ofm_anim", None)
    if a is not None:
        a.setCurrentTime(a.duration())
        a.stop()
        _fim(w)


class Toast(QLabel):
    """Aviso curto por cima da janela (canto de baixo, centralizado); some sozinho."""

    def __init__(self, pai, texto: str):
        super().__init__(texto, pai)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignCenter)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setStyleSheet("QLabel { background: rgba(33, 33, 33, 225); color: #ffffff; border-radius: 8px; "
                           "padding: 8px 14px; font-weight: 600; }")
        larg = max(220, min(520, pai.width() - 40)) if pai.width() > 0 else 360
        self.setFixedWidth(larg)
        self.adjustSize()
        self.move(max(0, (pai.width() - self.width()) // 2), max(0, pai.height() - self.height() - 24))
        self.raise_()


def toast(pai, texto: str, cfg=None, ms: int = TOAST_MS):
    """Mostra o aviso; com animação ele entra em fade e sai em fade; sem, aparece e some no tempo."""
    if pai is None:
        return None
    t = Toast(pai, texto)
    t.show()
    aparecer(t, "toast", cfg)

    def sair():
        try:
            if not ligadas(cfg):
                t.deleteLater()
                return
            ef = QGraphicsOpacityEffect(t)
            t.setGraphicsEffect(ef)
            a = QPropertyAnimation(ef, b"opacity", t)
            a.setDuration(DURACAO["toast"])
            a.setStartValue(1.0)
            a.setEndValue(0.0)
            a.setEasingCurve(QEasingCurve.OutCubic)
            a.finished.connect(t.deleteLater)
            t._ofm_anim = a
            a.start()
        except RuntimeError:                                  # janela já fechada
            pass
    depois(ms, t, sair)
    return t
