"""Idioma da interface: em inglês/espanhol, ganchos nos métodos do Qt (e do pyvista) que mostram texto.

O código continua escrevendo e comparando textos em português. Fora do português, iniciar() (chamado antes de
criar a janela) troca os métodos de classe do PySide6 que RECEBEM texto (setText, addItem, QAction(...),
QMessageBox.information…) por versões que traduzem (nucleo.idioma.texto) e guardam o original no objeto; os que
DEVOLVEM texto (currentText, text, itemText, tabText…) devolvem o ORIGINAL em português — a lógica que compara
com constantes ("Offshore", "Tensão de von Mises") continua igual. Sinais que passam o texto exibido
(currentTextChanged, textActivated, textHighlighted) também entregam o original. Caixas de texto do usuário
(QLineEdit.setText/text) não são tocadas. Em português NADA é instalado (custo zero).

A troca de idioma (⚙ Configurações › Idioma) vale ao reiniciar. desinstalar() desfaz tudo (testes)."""
from __future__ import annotations

import os

from nucleo import idioma as I

CHAVE = "geral/idioma"
_originais: dict = {}                # (classe, nome) → método original (trocar() instala uma vez por processo)
_ligado = [False]                    # ganchos ativos (desinstalar() só desliga)
SINAIS_TEXTO = ("currentTextChanged(", "textActivated(", "textHighlighted(")


def escolhido(cfg=None) -> str:
    """Idioma gravado nas configurações (OPENFRIM_IDIOMA tem prioridade)."""
    if os.environ.get("OPENFRIM_IDIOMA"):
        return I._valido(os.environ["OPENFRIM_IDIOMA"])
    if cfg is None:
        from interface import config_janela
        cfg = config_janela.abrir()
    return I._valido(str(cfg.value(CHAVE, "pt") or "pt"))


def instalado() -> bool:
    """True com os ganchos ligados (fora do português)."""
    return _ligado[0]


def iniciar(cfg=None, app=None) -> str:
    """Lê o idioma e, fora do português, instala os ganchos (uma vez). Devolve o código do idioma."""
    cod = escolhido(cfg)
    I.definir(cod)
    if cod != "pt":
        os.environ.setdefault("OPENFRIM_IDIOMA", cod)      # processos filhos (relatório em 2º plano) herdam
        if not _originais:
            from interface import idioma_qt_ganchos as G
            G.instalar(trocar)
            _pyvista()
            _sinais()
        _ligado[0] = True
        _tradutor_qt(app, cod)
    return cod


def desinstalar():
    """Desliga os ganchos e volta ao português (testes). Os métodos trocados ficam no lugar, só repassando ao
    original: tirar e pôr de novo atributos dos tipos do PySide6 deixava o cache de métodos do Python apontando
    para a função errada (_Modelo.headerData chamando QTreeWidget.setHeaderLabel) e o processo caía."""
    _ligado[0] = False
    I.definir("pt")
    _tradutor_qt(None, "pt")


def trocar(cls, nome: str, fabrica):
    """cls.nome = fabrica(original), só enquanto ligado (desligado: o original direto)."""
    if not hasattr(cls, nome) or (cls, nome) in _originais:
        return
    orig = getattr(cls, nome)
    _originais[(cls, nome)] = orig
    novo = fabrica(orig)
    estatico = isinstance(novo, staticmethod)
    f = novo.__func__ if estatico else novo

    def chave(*a, **k):
        return f(*a, **k) if _ligado[0] else orig(*a, **k)
    chave.__name__ = getattr(orig, "__name__", nome)
    setattr(cls, nome, staticmethod(chave) if estatico else chave)


def exibido(obj, nome: str, *a):
    """O texto que está NA TELA (método original do Qt, sem voltar ao português) — testes e diagnóstico."""
    for cls in type(obj).__mro__:
        f = _originais.get((cls, nome))
        if f is not None:
            return f(obj, *a)
    return getattr(obj, nome)(*a)


# ---- texto exibido ↔ original ----------------------------------------------------------------------------------
def mostrar(obj, s):
    """Texto traduzido para mostrar; o original fica guardado no objeto (para os getters)."""
    if not isinstance(s, str) or not s:
        return s
    r = I.texto(s)
    if obj is not None:              # também sem tradução: "33.5" digitado não pode voltar como "33,5" (mapa geral)
        try:
            d = obj.__dict__.setdefault("_idioma_pt", {})
            d[r] = s
        except (AttributeError, TypeError):
            pass
    return r


def exibir(obj, nome: str, tela: str, original: str):
    """Põe 'tela' (já traduzido e formatado) pelo método original do Qt, sem traduzir de novo, e guarda 'original'
    para o getter (UX A02: rótulo da faixa quebrado em 2 linhas ANTES de traduzir saía traduzido por linha —
    "Cota\ninteligente" → "Dimension\ninteligente")."""
    for cls in type(obj).__mro__:
        f = _originais.get((cls, nome))
        if f is not None:
            break
    else:
        f = getattr(type(obj), nome)
    f(obj, tela)
    try:
        obj.__dict__.setdefault("_idioma_pt", {})[tela] = original
    except (AttributeError, TypeError):
        pass


def voltar(obj, s):
    """Texto exibido → original em português (do objeto; senão o mapa geral)."""
    if not isinstance(s, str) or not s:
        return s
    d = getattr(obj, "__dict__", {}).get("_idioma_pt") if obj is not None else None
    if d and s in d:
        return d[s]
    return I.original(s)


def _tradutor_qt(app, cod: str):
    """Botões padrão do Qt (OK/Cancel…) no idioma (interface/tradutor_qt.py)."""
    try:
        from PySide6.QtWidgets import QApplication
        from interface import tradutor_qt
        tradutor_qt.instalar(app or QApplication.instance(), cod)
    except Exception:  # noqa: BLE001 — só os botões padrão do Qt
        pass


# ---- sinais que passam o texto exibido -----------------------------------------------------------------------
def _aridade(slot) -> int | None:
    """Nº de argumentos posicionais que o slot aceita (None = qualquer/não sabe)."""
    import inspect
    try:
        sig = inspect.signature(slot)
    except (TypeError, ValueError):
        return None
    n = 0
    for p in sig.parameters.values():
        if p.kind == p.VAR_POSITIONAL:
            return None
        if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD):
            n += 1
    return n


def _embrulhar(real):
    """Slot que recebe o texto exibido → recebe o original (e não roda se o dono já foi destruído)."""
    dono = getattr(real, "__self__", None)

    def slot(*args):
        if dono is not None:
            import shiboken6
            try:
                if not shiboken6.isValid(dono):
                    return None
            except TypeError:
                pass
        return real(*[voltar(None, x) if isinstance(x, str) else x for x in args])
    return slot


def _sinais():
    from PySide6.QtCore import SignalInstance

    def fabrica(orig):
        def connect(self, slot, *a, **k):
            if callable(slot) and any(s in repr(self) for s in SINAIS_TEXTO) and _aridade(slot) != 0:
                slot = _embrulhar(slot)
            return orig(self, slot, *a, **k)
        return connect
    trocar(SignalInstance, "connect", fabrica)


# ---- vista 3D (pyvista) ----------------------------------------------------------------------------------------
def _pyvista():
    try:
        from pyvista.plotting.plotter import BasePlotter
    except ImportError:
        return

    def legenda(orig):
        def add_legend(self, labels=None, *a, **k):
            if isinstance(labels, dict):
                labels = {I.texto(n) if isinstance(n, str) else n: c for n, c in labels.items()}
            elif isinstance(labels, (list, tuple)):
                labels = [[I.texto(e[0]), *e[1:]] if isinstance(e, (list, tuple)) and e and isinstance(e[0], str)
                          else e for e in labels]
            return orig(self, labels, *a, **k)
        return add_legend

    def texto(orig):
        def add_text(self, text, *a, **k):
            return orig(self, I.texto(text) if isinstance(text, str) else text, *a, **k)
        return add_text

    def rotulos(orig):
        def add_point_labels(self, points, labels, *a, **k):
            if isinstance(labels, (list, tuple)):
                labels = [I.texto(x) if isinstance(x, str) else x for x in labels]
            return orig(self, points, labels, *a, **k)
        return add_point_labels

    def barra(orig):
        def add_scalar_bar(self, title="", *a, **k):
            return orig(self, I.texto(title) if isinstance(title, str) else title, *a, **k)
        return add_scalar_bar
    for nome, fab in (("add_legend", legenda), ("add_text", texto), ("add_point_labels", rotulos),
                      ("add_scalar_bar", barra)):
        trocar(BasePlotter, nome, fab)
