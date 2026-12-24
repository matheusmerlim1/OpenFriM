"""Figuras da memória guardadas em disco (nucleo/cache_disco, 20/dez): a mesma imagem não é desenhada de novo.

Chave = código do programa (nucleo + interface), modelo, parâmetros da imagem (combinação, vista, câmera, marcas,
tamanho, escala…), CONTEÚDO da rodada mostrada e da verificação (hash dos números), estado da tela (caixas, botões,
deslizadores da janela, atributos simples dela e as configurações de vista gravadas). Mudou qualquer coisa: desenha
de novo. Sem câmera explícita (a da tela) não guarda."""
from __future__ import annotations

from pathlib import Path

from nucleo import cache_disco as CD

# o que é resultado do último desenho/interação (não muda a figura seguinte) ou da sessão, fora da chave
VOLATEIS = {"modificado", "desenhando", "_cab_atual", "_cab_auto", "_faixa_atual", "_lim_camera", "_txt_deformacao",
            "_ponto_ini", "_tag_clique", "_tag_direito", "_procurador", "_w_legenda", "_aquecer", "_threads",
            "_i_pg", "ultima_imagem", "_cache_fig_usadas", "_faixa_fig", "_legenda_dados", "_cab_fig",
            "_plotters_lote", "_memo_lote", "_plotters_uso",
            "_solidos_base", "_solidos_conteudo", "_solidos_normais", "_solido_origem",
            "_solidos_fundidos"}   # guardados, nunca simples
CFG_FORA = ("arquivos/", "pasta", "relatorio/", "novo/", "janela/", "geometria", "estado", "sw/")
_memo: dict = {}                   # id(objeto) → (objeto, hash): rodada/verificação já hasheadas nesta sessão


def _hash_obj(obj, partes) -> str:
    m = _memo.get(id(obj))
    if m is None or m[0] is not obj:
        if len(_memo) > 400:
            _memo.clear()
        m = _memo[id(obj)] = (obj, CD.hash_conteudo(*partes))
    return m[1]


def _simples(v) -> bool:
    import numpy as np
    if v is None or isinstance(v, (bool, int, float, str, np.generic)):
        return True
    return isinstance(v, tuple) and all(_simples(x) for x in v)


def estado_tela(j) -> dict:
    """Estado da janela que muda o desenho: caixas, marcas, números e deslizadores (por nome do atributo ou
    objectName), atributos simples da janela e as configurações gravadas (menos pastas, recentes e a capa)."""
    from PySide6.QtWidgets import QAbstractButton, QAbstractSlider, QAbstractSpinBox, QComboBox, QWidget

    def valor(w):
        if isinstance(w, QComboBox):
            return w.currentText()
        if isinstance(w, QAbstractButton):
            return w.isChecked() if w.isCheckable() else None
        if isinstance(w, QAbstractSpinBox):
            return w.text()
        if isinstance(w, QAbstractSlider):
            return w.value()
        return None
    est = {}
    for k, v in vars(j).items():
        if isinstance(v, QWidget):
            x = valor(v)
            if x is not None:
                est["w:" + k] = x
        elif k not in VOLATEIS and _simples(v):
            est["a:" + k] = v
    def nomeados():
        return [(w.objectName(), w) for tipo in (QComboBox, QAbstractButton, QAbstractSpinBox, QAbstractSlider)
                for w in j.findChildren(tipo) if w.objectName() and not w.objectName().startswith("qt_")]
    from interface.janela import plotter_lote as PL        # r26: a lista de widgets 1× por lote (valores a cada figura)
    for nome, w in PL.memo(j, "widgets_tela", j, nomeados):
        x = valor(w)
        if x is not None:
            est["o:" + nome] = x
    cfg = getattr(j, "cfg", None)
    for k in sorted(cfg.allKeys()) if cfg is not None else ():
        if not k.startswith(CFG_FORA):
            est["c:" + k] = str(cfg.value(k))
    return dict(sorted(est.items()))


def chave(j, combo: str, vista: str, parametros: dict) -> str | None:
    """Chave da figura (None = não guarda: cache desligado, câmera da tela ou algo sem hash estável)."""
    proj = getattr(j, "proj", None)
    if CD.pasta(proj) is None or not parametros.get("camera"):
        return None
    try:
        mod = CD.chave_modelo(proj)
        if mod is None:
            return None
        rod = proj.rodadas.get((combo, j.cb_analise.currentData()))
        h_rod = _hash_obj(rod, (rod.combo, rod.analise, rod.motor, rod.passos, rod.atrito)) if rod else None
        aisc = getattr(j, "aisc", None) or None
        h_aisc = _hash_obj(aisc, (aisc,)) if aisc else None
        from nucleo.idioma import atual as _idioma           # legendas/títulos mudam com o idioma
        return CD.hash_conteudo(CD.FORMATO, "figura", _idioma(), CD.chave_codigo("nucleo", "interface"), mod,
                                Path(str(proj.arquivo)).name, combo, vista, parametros, h_rod, h_aisc, estado_tela(j))
    except CD.NaoHashavel:
        return None


def usar(j, ch: str | None, arq) -> bool:
    """Copia a figura guardada para arq e repõe o que o desenho deixaria (ultima_imagem, faixa). False = não há."""
    if ch is None:
        return False
    meta = CD.ler(j.proj, "figuras", ch)
    png = CD.pasta(j.proj) / "figuras" / f"{ch}.png"
    from nucleo import png_fundo as PF
    PF.esperar(png)                                       # a mesma figura ainda sendo gravada neste lote
    PF.esperar(arq)
    if meta is None or not png.exists():
        return False
    dados = png.read_bytes()                              # r26: os bytes ficam para o Word (png_fundo.tomar)
    with open(arq, "wb") as f:
        f.write(dados)
    PF.guardar_bytes(arq, dados)
    j.ultima_imagem = {**meta["ultima"], "arquivo": str(arq)}
    j._faixa_fig = meta.get("faixa")
    j._cache_fig_usadas = getattr(j, "_cache_fig_usadas", 0) + 1
    return True


def destino(j, ch: str | None) -> list:
    """[PNG do cache] onde a figura nova é gravada junto com o arquivo dela (nucleo.png_fundo; [] = não guarda)."""
    if ch is None or CD.pasta(j.proj) is None:
        return []
    return [CD.pasta(j.proj) / "figuras" / f"{ch}.png"]


def guardar(j, ch: str | None, arq) -> None:
    """Metadados da figura (o PNG do cache vai por destino(), gravado junto com o arquivo — r26: antes copiado)."""
    if ch is None or CD.pasta(j.proj) is None:
        return
    CD.gravar(j.proj, "figuras", ch, {"ultima": dict(j.ultima_imagem), "faixa": getattr(j, "_faixa_fig", None)})
