"""Figuras da memória guardadas em disco (nucleo/cache_disco, 20/dez): a mesma imagem não é desenhada de novo.

Chave = código do programa (nucleo + interface), modelo, parâmetros da imagem (combinação, vista, câmera, marcas,
tamanho, escala…), CONTEÚDO da rodada mostrada e da verificação (hash dos números), estado da tela (caixas, botões,
deslizadores da janela, botões marcáveis da faixa (QAction), filtro do resultado, atributos simples dela e as
configurações de vista gravadas). Mudou qualquer coisa: desenha
de novo. Sem câmera explícita (a da tela) não guarda.

Sessão (rodada 29 de tempo): os metadados e os bytes do PNG de cada figura gravada ou lida ficam também na memória
do processo (até MAX_SESSAO bytes, as mais antigas saem) — a memória seguinte na mesma sessão não abre o .pkl nem o
.png do cache: arquivos recém-gravados passam pelo antivírus na 1ª leitura (~3 ms cada; galpão de 624 figuras:
6,8 s). O que vale é o mesmo do disco: a figura só é usada se o .pkl dela (ou o pacote) ainda existe no cache.

Pacote (tempo-59, nucleo/pacote_cache): dentro de pacote(j) — o relatório — as figuras novas não viram 2 arquivos
cada (.pkl + .png) e sim itens de UM arquivo por relatório, com índice: a 2ª geração noutro processo abria 1 892
arquivos novos, ~4,5 ms cada pelo antivírus (~12 s no andaime do usuário simulado). Os mesmos bytes e metadados."""
from __future__ import annotations

import pickle
import threading
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path

from nucleo import cache_disco as CD
from nucleo import pacote_cache as PK

# o que é resultado do último desenho/interação (não muda a figura seguinte) ou da sessão, fora da chave
VOLATEIS = {"modificado", "desenhando", "_cab_atual", "_cab_auto", "_faixa_atual", "_lim_camera", "_txt_deformacao",
            "_ponto_ini", "_tag_clique", "_tag_direito", "_procurador", "_w_legenda", "_aquecer", "_threads",
            "_i_pg", "ultima_imagem", "_cache_fig_usadas", "_faixa_fig", "_legenda_dados", "_cab_fig",
            "_plotters_lote", "_memo_lote", "_plotters_uso", "_camera_depois",
            "_solidos_base", "_solidos_conteudo", "_solidos_normais", "_solido_origem",
            "_solidos_fundidos",   # guardados, nunca simples
            # postos por imagem_analise a partir dos parâmetros da figura (já na chave) e zerados no fim: antes da 1ª
            # figura não existiam e a 1ª chave da janela não batia com a das memórias seguintes (25/dez)
            "_tema_render", "_limpa_fig", "_titulo_fig", "_fator_fig", "_razao_limite_fig", "_tam_rotulo_fig",
            "_setas_fig", "_chumb_fig", "_metade_fig", "_passo_fig",
            "_modificado", "_versao_modelo", "_memo_versao", "_so_vista"}     # tempo-57 (versao_modelo)
CFG_FORA = ("arquivos/", "pasta", "relatorio/", "novo/", "janela/", "geometria", "estado", "sw/")
_memo: dict = {}                   # id(objeto) → (objeto, hash): rodada/verificação já hasheadas nesta sessão
MAX_SESSAO = 256e6                 # bytes de PNG guardados na sessão
_sessao: OrderedDict = OrderedDict()   # (pasta do cache, chave) → [metadados (pickle), bytes do PNG]
_trava = threading.Lock()


def _na_sessao(j, ch: str, meta: bytes | None = None, dados: bytes | None = None) -> list | None:
    """Entrada da sessão da figura (com meta/dados: grava; as mais antigas saem acima de MAX_SESSAO)."""
    k = (str(CD.pasta(j.proj)), ch)
    with _trava:
        e = _sessao.get(k)
        if meta is None and dados is None:
            if e is not None:
                _sessao.move_to_end(k)
            return e
        e = _sessao.setdefault(k, [None, None])
        _sessao.move_to_end(k)
        if meta is not None:
            e[0] = meta
        if dados is not None:
            e[1] = dados
            total = sum(len(x[1] or b"") for x in _sessao.values())
            while total > MAX_SESSAO and len(_sessao) > 1:
                _, velho = _sessao.popitem(last=False)
                total -= len(velho[1] or b"")
        return e


_pacote: dict = {"esc": None, "pasta": None, "arq": {}}   # escritor do relatório, a pasta dele, chave → PNG da figura


def _pasta_fig(j) -> Path | None:
    p = CD.pasta(getattr(j, "proj", None))
    return None if p is None else p / "figuras"


def _escritor(j):
    """Escritor do pacote do relatório em curso, se for o da pasta do cache deste projeto."""
    esc = _pacote["esc"]
    return esc if esc is not None and _pacote["pasta"] == _pasta_fig(j) else None


@contextmanager
def pacote(j):
    """Bloco (o relatório) em que as figuras novas vão para um pacote só (nucleo/pacote_cache); no fim, o pacote é
    fechado depois de todas as gravações em 2º plano. Sem cache ativo, nada muda."""
    pasta = _pasta_fig(j)
    if pasta is None or _pacote["esc"] is not None:
        yield
        return
    PK.esquecer(pasta)                                    # pacotes de outros processos desde a última vez
    _pacote.update(esc=PK.Escritor(pasta, 2), pasta=pasta, arq={})
    try:
        yield
    finally:
        from nucleo import png_fundo as PF
        try:
            PF.esperar()                                  # os PNG ainda sendo comprimidos entram no pacote
        finally:
            esc = _pacote["esc"]
            _pacote.update(esc=None, pasta=None, arq={})
            esc.fechar()


def limpar_sessao() -> None:
    with _trava:
        _sessao.clear()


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
    from PySide6.QtGui import QAction
    est = {}
    for k, v in vars(j).items():
        if isinstance(v, QWidget):
            x = valor(v)
            if x is not None:
                est["w:" + k] = x
        elif isinstance(v, QAction):                      # botões marcáveis da faixa/menus (não são QWidget)
            if v.isCheckable():
                est["q:" + k] = v.isChecked()
        elif k not in VOLATEIS and _simples(v):
            est["a:" + k] = v
    est["f:filtro"] = _filtro(j)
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


def _filtro(j):
    """Filtro do resultado (painel "Filtro do resultado", interface/filtro_resultado) — vale também nas figuras;
    QGroupBox marcável com campos sem nome e o conjunto de barras: fora das caixas lidas acima (25/dez)."""
    f = getattr(j, "filtro", None)
    pf = f.parametros() if f is not None and hasattr(f, "parametros") else None
    if pf is None:
        return None
    return repr(sorted((k, tuple(sorted(v)) if isinstance(v, (set, frozenset)) else v) for k, v in pf.items()))


def chave(j, combo: str, vista: str, parametros: dict) -> str | None:
    """Chave da figura (None = não guarda: cache desligado, câmera da tela ou algo sem hash estável)."""
    if not parametros.get("camera"):
        return None
    return _chaves(j, combo, vista, [parametros])[0]


def chaves(j, combo: str, vista: str, parametros: dict, cameras: list) -> list:
    """[chave(j, combo, vista, {**parametros, "camera": c}) for c in cameras], com o modelo, a rodada, a
    verificação e o estado da tela lidos 1× (r35: os 4 ângulos do PowerPoint liam a tela 4×)."""
    prms = [{**parametros, "camera": c} if c else None for c in cameras]
    if not any(prms):
        return [None] * len(prms)
    return _chaves(j, combo, vista, prms)


def _chaves(j, combo: str, vista: str, prms: list) -> list:
    proj = getattr(j, "proj", None)
    if CD.pasta(proj) is None:
        return [None] * len(prms)
    try:
        mod = CD.chave_modelo(proj)
        if mod is None:
            return [None] * len(prms)
        rod = proj.rodadas.get((combo, j.cb_analise.currentData()))
        h_rod = _hash_obj(rod, (rod.combo, rod.analise, rod.motor, rod.passos, rod.atrito)) if rod else None
        aisc = getattr(j, "aisc", None) or None
        h_aisc = _hash_obj(aisc, (aisc,)) if aisc else None
        from nucleo.idioma import atual as _idioma           # legendas/títulos mudam com o idioma
        comum = (CD.FORMATO, "figura", _idioma(), CD.chave_codigo("nucleo", "interface"), mod,
                 Path(str(proj.arquivo)).name, combo, vista)
        base = CD.hash_conteudo(*comum, h_rod, h_aisc, estado_tela(j))   # r42: a tela 1× (não 1× por ângulo)
        return [CD.hash_conteudo(base, p) if p else None for p in prms]
    except CD.NaoHashavel:
        return [None] * len(prms)


def usar(j, ch: str | None, arq) -> bool:
    """Copia a figura guardada para arq e repõe o que o desenho deixaria (ultima_imagem, faixa). False = não há."""
    if ch is None:
        return False
    from interface.janela import captura as CA
    CA.terminar()                                         # r41: a figura cujos pixels ainda vêm da GPU vai já
    from nucleo import png_fundo as PF
    PF.esperar(_meta(j, ch))                              # metadados ainda sendo gravados neste lote (r35)
    esc, pasta = _escritor(j), _pasta_fig(j)
    if esc is not None and ch in _pacote["arq"]:
        PF.esperar(_pacote["arq"][ch])                    # o PNG desta figura ainda sendo comprimido (pacote)
    e = _na_sessao(j, ch)
    if e is not None and e[0] is not None and e[1] is not None and (
            CD.existe(j.proj, "figuras", ch) or (esc is not None and esc.tem(ch)) or PK.tem(pasta, ch)):
        meta, dados = pickle.loads(e[0]), e[1]
        CD.contar(j.proj, "figuras")
        PF.esperar(arq)
    elif (pk := PK.ler(pasta, ch)) is not None:          # num pacote (tempo-59)
        try:
            meta, dados = pickle.loads(pk[0]), pk[1]
        except (pickle.PickleError, EOFError, AttributeError, ImportError, TypeError, ValueError):
            return False
        CD.contar(j.proj, "figuras")
        PF.esperar(arq)
        _na_sessao(j, ch, pk[0], dados)
    else:
        meta = CD.ler(j.proj, "figuras", ch)
        png = CD.pasta(j.proj) / "figuras" / f"{ch}.png"
        PF.esperar(png)                                   # a mesma figura ainda sendo gravada neste lote
        PF.esperar(arq)
        if meta is None or not png.exists():
            return False
        dados = png.read_bytes()                          # r26: os bytes ficam para o Word (png_fundo.tomar)
        _na_sessao(j, ch, pickle.dumps(meta, protocol=5), dados)
    with open(arq, "wb") as f:
        f.write(dados)
    PF.guardar_bytes(arq, dados)
    j.ultima_imagem = {**meta["ultima"], "arquivo": str(arq)}
    j._faixa_fig = meta.get("faixa")
    j._cache_fig_usadas = getattr(j, "_cache_fig_usadas", 0) + 1
    return True


def ao_gravar(j, ch: str | None):
    """Função que guarda na sessão os bytes do PNG da figura nova (png_fundo.gravar(…, aviso=)); None = não guarda."""
    if ch is None or CD.pasta(j.proj) is None:
        return None
    esc = _escritor(j)
    if esc is not None:                                   # pacote: os bytes vão também para ele
        def aviso(dados):
            _na_sessao(j, ch, dados=dados)
            esc.parte(ch, 1, dados)
        return aviso
    return lambda dados: _na_sessao(j, ch, dados=dados)


def destino(j, ch: str | None) -> list:
    """[PNG do cache] onde a figura nova é gravada junto com o arquivo dela (nucleo.png_fundo; [] = não guarda)."""
    if ch is None or CD.pasta(j.proj) is None or _escritor(j) is not None:   # pacote: sem o .png solto
        return []
    return [CD.pasta(j.proj) / "figuras" / f"{ch}.png"]


def _meta(j, ch: str) -> Path:
    return CD._arq(j.proj, "figuras", ch)                 # o .pkl dos metadados (cache_disco.gravar)


def guardar(j, ch: str | None, arq) -> None:
    """Metadados da figura (o PNG do cache vai por destino(), gravado junto com o arquivo — r26: antes copiado)."""
    if ch is None or CD.pasta(j.proj) is None:
        return
    from nucleo import png_fundo as PF
    meta = {"ultima": dict(j.ultima_imagem), "faixa": getattr(j, "_faixa_fig", None)}
    esc = _escritor(j)
    if esc is not None:                                   # pacote (tempo-59): sem o .pkl solto
        try:
            m = pickle.dumps(meta, protocol=5)
        except (pickle.PicklingError, TypeError, AttributeError):
            return
        _pacote["arq"][ch] = arq
        _na_sessao(j, ch, meta=m)
        esc.parte(ch, 0, m)
        return
    proj = j.proj                                         # r35: o .pkl vai na thread das gravações (num lote)
    PF.em_fundo(lambda: CD.gravar(proj, "figuras", ch, meta), _meta(j, ch))
    try:
        _na_sessao(j, ch, meta=pickle.dumps(meta, protocol=5))
    except (pickle.PicklingError, TypeError, AttributeError):
        pass                                              # não guardável: só pelo disco (gravar também não guardou)
