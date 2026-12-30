"""Balão animado nos campos de configuração (pedido de 22/dez: "gere aquela animação para se caso o mouse ficar
parado em alguma configuração de perfil, treliça, qualquer configuração — igual fez com a barra de cima").

Parando o mouse no rótulo (ou na caixa ao lado dele) de um campo com texto em interface.dicas_campos_textos, abre o
mesmo balão dos botões da faixa (interface.dica_animada.BalaoDemo): título = o rótulo, uma mini animação do que o
parâmetro faz (interface.dica_campo_anim) e a explicação (traduzida). Sair, clicar ou esconder fecha.

Instalação genérica: instalar(raiz) percorre os QFormLayout (rótulo → campo) e os QLabel/QCheckBox/QRadioButton
soltos de um painel e liga só os que têm texto no dicionário (idempotente: pode chamar de novo depois de recriar as
linhas). ligar_pilha(pilha) chama instalar() em cada página do PropertyManager quando ela aparece."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QCheckBox, QFormLayout, QLabel, QRadioButton

from interface.dicas_campos_textos import dica

ESPERA_MS = 650                                  # o mesmo tempo dos botões da faixa (interface.dica_animada)


def _rotulo(w) -> str:
    src = getattr(w, "_ofm_dica", None)
    try:
        return src.text() if src is not None else ""
    except RuntimeError:                         # rótulo já apagado (linhas recriadas)
        return ""


CONTEXTOS = (("interface.sapata", "sapata"), ("interface.janela.sapata", "sapata"),
             ("interface.cargas_pre", "cargas_pre"), ("interface.concreto", "concreto"),
             ("interface.casca_config_ui", "casca"), ("interface.casca_controle_ui", "casca"),
             ("interface.casca_inteligente_ui", "casca"))


def contexto(w) -> str | None:
    """Ferramenta do painel do widget (pelo módulo da janela/painel que o contém): o mesmo rótulo pode estar em
    duas ferramentas com animações diferentes (ex.: "Cobrimento inferior" na viga de concreto e na sapata)."""
    try:
        while w is not None:
            mod = type(w).__module__
            for pref, nome in CONTEXTOS:
                if mod.startswith(pref):
                    return nome
            w = w.parent()
    except RuntimeError:
        return None
    return None


def _dica_no_contexto(rot: str, ctx: str | None):
    if ctx is not None:
        from interface.dicas_campos_cargas_pre import DICAS_CARGAS_PRE
        from interface.dicas_campos_concreto import DICAS_CONCRETO
        from interface.dicas_campos_casca import DICAS_CASCA
        from interface.dicas_campos_sapata import DICAS_SAPATA
        d = {"sapata": DICAS_SAPATA, "cargas_pre": DICAS_CARGAS_PRE, "concreto": DICAS_CONCRETO,
             "casca": DICAS_CASCA}[ctx]
        r = " ".join(str(rot or "").replace("&", "").split()).rstrip(":").strip()
        if r in d:
            return d[r]
    return dica(rot)


def conteudo(w) -> tuple[str, str, str] | None:
    """(título, animação, explicação) traduzidos do rótulo do widget; None sem dica."""
    from nucleo import idioma as I
    rot = _rotulo(w)
    d = _dica_no_contexto(rot, contexto(w))
    if d is None:
        return None
    anim, texto = d
    titulo = " ".join(rot.replace("&", "").split()).rstrip(":")
    return I.texto(titulo), anim, I.t(texto)


class FechaBalao:
    """fechar() dos filtros de dica (FiltroCampo e dica_animada.FiltroDica — eram cópias iguais, rodada 21): para a
    espera (a não ser que o mouse continue no alvo) e fecha o balão aberto."""

    def fechar(self, manter_alvo: bool = False):
        if not manter_alvo:
            self.espera.stop()
        if self.balao is not None:
            self.balao.fechar()
            self.balao = None


class FiltroCampo(FechaBalao, QObject):
    """Event filter dos rótulos/caixas: espera o mouse parar, abre o balão; sai, clica ou esconde, fecha."""

    def __init__(self):
        super().__init__()
        self.balao = None
        self.alvo = None
        self.espera = QTimer(self)
        self.espera.setSingleShot(True)
        self.espera.timeout.connect(self.abrir)

    def eventFilter(self, w, ev):
        t = ev.type()
        if t == QEvent.Enter:
            self.alvo = w
            self.espera.start(ESPERA_MS)
        elif t in (QEvent.Leave, QEvent.MouseButtonPress, QEvent.Hide, QEvent.FocusIn, QEvent.KeyPress):
            self.fechar()
        elif t == QEvent.ToolTip and conteudo(w):
            return True                          # o balão já explica (e traz a dica própria do campo)
        return False

    def abrir(self, forcar: bool = False):
        w = self.alvo
        if w is None:
            return None
        try:
            if not forcar and (not w.isVisible() or not w.underMouse()):
                return None
        except RuntimeError:
            return None
        c = conteudo(w)
        if c is None:
            return None
        from interface.dica_animada import BalaoDemo
        self.fechar(manter_alvo=True)
        titulo, anim, texto = c
        extra = w.toolTip() if not isinstance(w, QLabel) else ""
        if extra and extra not in texto:          # a dica própria do campo (ex.: formatos de perfil) vem junto
            texto = f"{texto}\n\n{extra}"
        self.balao = BalaoDemo("campo:" + anim, titulo, texto)
        self.balao.mostrar_perto(w)
        return self.balao


_FILTRO: FiltroCampo | None = None


def filtro() -> FiltroCampo:
    global _FILTRO
    if _FILTRO is None:
        _FILTRO = FiltroCampo()
    return _FILTRO


def _ligar(w, rotulo) -> int:
    if w is None or getattr(w, "_ofm_dica", None) is rotulo:
        return 0
    w._ofm_dica = rotulo
    w.installEventFilter(filtro())
    return 1


def instalar(raiz) -> int:
    """Liga o balão nos rótulos com dica (e no campo ao lado, nos formulários). Devolve quantos widgets ligou."""
    if raiz is None:
        return 0
    n = 0
    forms = ([raiz.layout()] if isinstance(raiz.layout(), QFormLayout) else []) + raiz.findChildren(QFormLayout)
    for f in forms:
        for r in range(f.rowCount()):
            it_l, it_c = f.itemAt(r, QFormLayout.LabelRole), f.itemAt(r, QFormLayout.FieldRole)
            lb = it_l.widget() if it_l is not None else None
            if isinstance(lb, QLabel) and dica(lb.text()) is not None:
                n += _ligar(lb, lb)
                n += _ligar(it_c.widget() if it_c is not None else None, lb)
    for w in raiz.findChildren(QLabel) + raiz.findChildren(QCheckBox) + raiz.findChildren(QRadioButton):
        if getattr(w, "_ofm_dica", None) is None and dica(w.text()) is not None:
            n += _ligar(w, w)
    return n


def ligar_pilha(pilha) -> None:
    """Cada página do PropertyManager ganha os balões quando aparece (painéis criados depois também)."""
    pilha.currentChanged.connect(lambda i: instalar(pilha.widget(i)))
    for i in range(pilha.count()):
        instalar(pilha.widget(i))
