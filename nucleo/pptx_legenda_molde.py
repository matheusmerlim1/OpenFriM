"""Escala de cores do PowerPoint (pptx_analises.legenda) copiada de um molde (rodada 38 de tempo).

Cada slide de análise leva a escala como ~25 formas agrupadas (título, faixas, valores, máx./mín.); o python-pptx
monta cada forma (caixa de texto, parágrafos, preenchimento) e procura o maior id do slide a cada uma: ~6 ms por
escala, 160 no relatório do andaime. As escalas de um relatório têm quase sempre a mesma FORMA — mesma posição,
fator > 1 ou não, nº de faixas, nº de valores e nº de linhas de cada texto: a 1ª de cada forma é montada como antes
e guardada como molde (o XML do grupo); as seguintes são uma cópia do molde com os ids e o nome padrão renumerados
(as mesmas regras do python-pptx), os textos, as cores das faixas e a altura dos valores trocados e a caixa do grupo
recalculada — o MESMO XML que a montagem forma a forma daria (testes/test_tempo_legenda_molde.py).

Texto com caractere de controle ou linha vazia (o python-pptx o escreve de outro jeito) → montada como antes."""
from __future__ import annotations

import copy
import re

MAX_MOLDES = 32
_MOLDES: dict = {}                 # forma → XML do grupo (p:grpSp) montado como antes
VALOR = "Legenda — valor "
_CONTROLE = re.compile(r"[\x00-\x1f]")
_NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
       "p": "http://schemas.openxmlformats.org/presentationml/2006/main"}


def _linhas(txt) -> list[str] | None:
    """Linhas do texto como _texto as escreve (uma por parágrafo); None se alguma for vazia ou tiver controle."""
    ls = str(txt).split("\n")
    return None if any(not s or _CONTROLE.search(s) for s in ls) else ls


def textos(leg: dict, notas: list) -> list[list[str]] | None:
    """Linhas de cada caixa de texto na ordem do grupo (título, '> 1', valores, máx./mín.); None = montar como antes."""
    ts = [leg["titulo"], *(["> 1"] if leg.get("acima") else []), *(txt for _, txt in notas), leg["maxmin_txt"]]
    out = [_linhas(t) for t in ts]
    return None if any(x is None for x in out) else out


def forma(leg: dict, n: int, linhas: list, x, y, h) -> tuple:
    return int(x), int(y), int(h), bool(leg.get("acima")), n, tuple(len(ls) for ls in linhas)


def guardar(chave: tuple, grupo) -> None:
    if len(_MOLDES) >= MAX_MOLDES:
        _MOLDES.clear()
    _MOLDES[chave] = copy.deepcopy(grupo._element)


def copiar(slide, chave: tuple, linhas: list, cores_hex: list[str], ys_valores: list[int]):
    """Grupo novo no slide a partir do molde da forma (None se não há molde): ids como o python-pptx os daria (o do
    grupo = 1º id livre do slide; cada forma = maior id + 1), textos, cores (de cima para baixo) e alturas dos
    valores (EMU do topo da caixa) trocados, caixa do grupo recalculada."""
    molde = _MOLDES.get(chave)
    if molde is None:
        return None
    arvore = slide.shapes._spTree
    usados = {int(s) for s in arvore.xpath("//@id") if s.isdigit()}
    gid = next(k for k in range(1, len(usados) + 2) if k not in usados)
    g = copy.deepcopy(molde)
    filhos = [e for e in g if e.tag.endswith(("}sp", "}grpSp", "}pic", "}cxnSp", "}graphicFrame"))]
    g.find("p:nvGrpSpPr/p:cNvPr", _NS).set("id", str(gid))
    prox = max(usados | {gid})
    caixas, faixas = [], []
    for e in filhos:
        prox += 1
        cnv = e.find("p:nvSpPr/p:cNvPr", _NS)
        cnv.set("id", str(prox))
        if e.find("p:nvSpPr/p:cNvSpPr", _NS).get("txBox") == "1":
            caixas.append((e, cnv, prox))
        elif cnv.get("name", "").startswith("Legenda — faixa"):
            faixas.append(e)
    if len(caixas) != len(linhas) or len(faixas) != len(cores_hex):
        return None
    ys = iter(ys_valores)
    for (e, cnv, sid), ls in zip(caixas, linhas):
        nome = cnv.get("name", "")
        if nome.startswith("TextBox "):                    # '> 1': o nome padrão leva o id
            cnv.set("name", f"TextBox {sid - 1}")
        elif nome.startswith(VALOR):                       # valor: o nome leva o texto e a caixa, a altura dele
            cnv.set("name", VALOR + "\n".join(ls))
            e.find("p:spPr/a:xfrm/a:off", _NS).set("y", str(int(next(ys))))
        for par, txt in zip(e.findall("p:txBody/a:p", _NS), ls):
            par.find("a:r/a:t", _NS).text = txt
    for e, c in zip(faixas, cores_hex):
        e.find("p:spPr/a:solidFill/a:srgbClr", _NS).set("val", c)
    arvore.insert_element_before(g, "p:extLst")
    caixa_grupo(g)
    return slide.shapes._shape_factory(g)


def caixa_grupo(g) -> None:
    """g.recalculate_extents() do python-pptx (off/ext e chOff/chExt do grupo = caixa dos filhos) lendo o XML
    direto (r48: as propriedades do python-pptx custavam ~2 ms por escala — 0,34 s nas 160 do andaime). Só o caso
    do molde: filhos p:sp com a:xfrm completo e o xfrm do grupo já com os 4 elementos; fora disso, o do python-pptx.
    Mesmo XML (test_tempo_legenda_caixa)."""
    filhos = [e for e in g if e.tag.endswith(("}sp", "}grpSp", "}pic", "}cxnSp", "}graphicFrame", "}contentPart"))]
    gx = g.find("p:grpSpPr/a:xfrm", _NS)
    partes = None if gx is None else [gx.find(f"a:{n}", _NS) for n in ("off", "ext", "chOff", "chExt")]
    caixas = []
    for e in filhos:
        off, ext = e.find("p:spPr/a:xfrm/a:off", _NS), e.find("p:spPr/a:xfrm/a:ext", _NS)
        if not e.tag.endswith("}sp") or off is None or ext is None:
            caixas = None
            break
        caixas.append((int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy"))))
    if not caixas or partes is None or any(x is None for x in partes):
        g.recalculate_extents()
        return
    x0, y0 = min(c[0] for c in caixas), min(c[1] for c in caixas)
    cx, cy = max(c[0] + c[2] for c in caixas) - x0, max(c[1] + c[3] for c in caixas) - y0
    off, ext, choff, chext = partes
    for el, a, b, v, w in ((choff, "x", "y", x0, y0), (off, "x", "y", x0, y0), (chext, "cx", "cy", cx, cy),
                           (ext, "cx", "cy", cx, cy)):
        el.set(a, str(v))
        el.set(b, str(w))
