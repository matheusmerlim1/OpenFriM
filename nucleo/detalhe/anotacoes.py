"""Anotações de fabricação da folha: símbolo de solda simples e bloco de notas gerais (vão à tela, ao PDF e ao DXF).

Símbolo de solda (chamada tipo "solda", nucleo/detalhe/chamadas): seta na ponta (a junta), linha de chamada até a
linha de referência horizontal e, embaixo dela (lado da seta), o triângulo do filete com a dimensão (perna, mm) à
esquerda — como o símbolo básico de filete da AWS A2.4 / ISO 2553. {"texto": dimensão, "contorno": bool (círculo
de solda em todo o contorno na quebra da linha)}. Arrastar move a linha de referência (a seta fica); duplo clique
edita a dimensão.

Notas gerais (nota com "gerais": True): título "NOTAS GERAIS" e o texto (linhas numeradas, editável); o texto
padrão é genérico (unidades, material pela lista, filetes, acabamento) — cada projeto ajusta o seu."""
from __future__ import annotations

from nucleo import idioma as I

REF = 14.0                  # mm do papel: linha de referência
TRI = 3.0                   # perna do triângulo do filete
H_DIM = 2.5
R_CONTORNO = 1.5
H_TIT = 3.5
H_NOTA = 2.5
FOLGA_GERAIS = 3.0          # mm livres em volta do bloco (títulos de vista, tabelas)
LARG_MIN = 60.0             # mm: largura mínima ao quebrar as linhas para caber
NOTAS_PADRAO = ("Dimensões em milímetros, exceto onde indicado.",
                "Elevações (EL) em milímetros.",
                "Material dos perfis conforme a lista de material.",
                "Soldas de filete contínuas, com a perna indicada no símbolo.",
                "Remover rebarbas e cantos vivos.",
                "Acabamento e pintura conforme a especificação do projeto.")


def texto_padrao() -> str:
    return "\n".join(f"{k}. {I.t(t)}" for k, t in enumerate(NOTAS_PADRAO, 1))


def prims_solda(c: dict) -> list:
    """Primitivas do símbolo de solda no papel (absolutas)."""
    from nucleo.detalhe.primitivas import FINA, MEDIA, _seta
    px, py = (float(v) for v in c.get("ponta") or (0.0, 0.0))
    x, y = (float(v) for v in c.get("pos") or (px + 12.0, py + 12.0))
    s = 1.0 if x >= px else -1.0
    out = [("l", px, py, x, y, FINA), _seta(px, py, px - x, py - y), ("l", x, y, x + s * REF, y, MEDIA)]
    for qx, qy in c.get("pontas2") or ():              # solda igual vizinha: mais uma seta no mesmo símbolo
        out += [("l", float(qx), float(qy), x, y, FINA), _seta(float(qx), float(qy), float(qx) - x, float(qy) - y)]
    a = x + s * REF * 0.5                                  # perna vertical do triângulo no meio da referência
    out.append(("p", [(a, y), (a, y - TRI), (a + s * TRI, y)], False))
    if c.get("tip"):                                   # solda típica: "TÍP." depois da referência
        out.append(("t", x + s * (REF + 1.0), y, H_DIM, I.t("TÍP."), "em" if s > 0 else "dm", 0.0))
    dim = str(c.get("texto") or "").strip()
    if dim:
        out.append(("t", a - s * 0.8, y - TRI / 2, H_DIM, dim, "dm" if s > 0 else "em", 0.0))
    if c.get("contorno"):
        out.append(("c", x, y, R_CONTORNO, FINA))
    return out


def largura_texto(t: str, h: float) -> float:
    return 0.6 * h * len(t)


def prims_gerais(texto: str) -> list:
    """Título e linhas das notas gerais, relativos ao canto de cima à esquerda (âncora da nota)."""
    out = [("t", 0.0, 0.0, H_TIT, I.t("NOTAS GERAIS"), "eb", 0.0)]
    for k, s in enumerate(str(texto).split("\n"), 1):
        out.append(("t", 0.0, -H_TIT * 0.6 - k * H_NOTA * 1.6, H_NOTA, s, "eb", 0.0))
    return out


def tamanho_gerais(texto: str) -> tuple[float, float]:
    """(largura, altura) aproximadas do bloco, mm do papel."""
    ls = str(texto).split("\n")
    w = max([largura_texto(I.t("NOTAS GERAIS"), H_TIT)] + [largura_texto(s, H_NOTA) for s in ls])
    return w, H_TIT + H_TIT * 0.6 + len(ls) * H_NOTA * 1.6


def lugar_gerais(fo, texto: str) -> tuple[float, float]:
    """Âncora padrão do bloco: acima do carimbo, alinhado à esquerda dele, sem sair da moldura. erros-48: se ali há
    vista, lista ou tabela (na prancha geral a tabela de quantidades fica logo acima do carimbo — o bloco caía por
    cima dela), o lugar livre da folha mais perto desse (como a vista de detalhe, nucleo/detalhe/ampliado), com
    FOLGA_GERAIS de tudo. O texto que não couber em lugar nenhum: colocar_gerais (quebra as linhas)."""
    return colocar_gerais(fo, texto)[0]


def quebrar(texto: str, largura: float) -> str:
    """Linhas mais largas que `largura` (mm) quebradas nas palavras; a continuação recua como o texto do item."""
    out = []
    for ln in str(texto).split("\n"):
        pal, atual = ln.split(" "), ""
        recuo = "   " if ln[:3].rstrip(".").isdigit() or ln[:2].rstrip(".").isdigit() else ""
        for p in pal:
            cand = (atual + " " + p) if atual else p
            if atual and largura_texto(cand, H_NOTA) > largura:
                out.append(atual)
                atual = recuo + p
            else:
                atual = cand
        out.append(atual)
    return "\n".join(out)


def colocar_gerais(fo, texto: str) -> tuple[tuple[float, float], str]:
    """(âncora, texto): o lugar de lugar_gerais; se o bloco não couber livre em lugar nenhum da folha (A4, folha
    cheia), as linhas são quebradas em larguras menores (até LARG_MIN) até achar lugar livre."""
    w0, _ = tamanho_gerais(texto)
    r = _moldura(fo)
    larg = [w0] + [x for x in (r.w * 0.5, r.w * 0.4, r.w * 0.3, LARG_MIN) if LARG_MIN <= x < w0]
    if w0 > r.w - 4.0:
        larg.insert(0, r.w - 4.0)
    prim = None
    for lg in larg:
        t = texto if lg >= w0 else quebrar(texto, lg)
        pos, livre = _lugar(fo, t)
        if livre:
            return pos, t
        prim = prim or (pos, t)
    return prim


def _moldura(fo):
    from nucleo.detalhe import formatos as F
    return F.moldura(fo.formato, getattr(fo, "modelo", None))


def _lugar(fo, texto: str) -> tuple[tuple[float, float], bool]:
    import numpy as np

    from nucleo.detalhe import formatos as F
    from nucleo.detalhe.ampliado import PASSO, _ocupados
    c = F.carimbo(fo.formato, getattr(fo, "modelo", None))
    r = _moldura(fo)
    w, h = tamanho_gerais(texto)
    x = max(r.x + 2.0, min(c.x + 2.0, r.x2 - w - 2.0))
    y = min(c.y2 + 4.0 + h - H_TIT, r.y2 - H_TIT - 2.0)

    def ret(ax, ay):
        return F.Ret(ax, ay + H_TIT - h, w, h)
    oc = [o for o in _ocupados(fo) if o is not None]
    g = FOLGA_GERAIS
    if r.contem(ret(x, y)) and not any(ret(x, y).cruza(o, g) for o in oc):
        return (x, y), True
    melhor = None
    for ax in np.arange(r.x + 2.0, r.x2 - w - 2.0 + 1e-6, PASSO):
        for ay in np.arange(r.y + h - H_TIT + 2.0, r.y2 - H_TIT - 2.0 + 1e-6, PASSO):
            d = (ax - x) ** 2 + (ay - y) ** 2
            if (melhor is None or d < melhor[0]) and not any(ret(ax, ay).cruza(o, g) for o in oc):
                melhor = (d, float(ax), float(ay))
    return ((melhor[1], melhor[2]), True) if melhor else ((x, y), False)
