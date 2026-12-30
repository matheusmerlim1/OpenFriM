"""Primitivas de desenho das folhas (linhas, textos, círculos, polígonos, imagem), em grupos — a mesma descrição
serve à tela (interface/detalhe), ao PDF e ao DXF (nucleo/detalhe/dxf.py).

Grupo = o que se edita junto: moldura, carimbo, cada campo do carimbo, cada bloco da tabela, cada vista (com as
linhas das barras e o título) e, filhos da vista (movem com ela), cada cota e cada balão; notas soltas na folha.
Coordenadas das primitivas relativas à âncora do grupo; âncora relativa à do pai (vista) ou à folha.
Primitivas: ("l", x1, y1, x2, y2, espessura) · ("ls", array (k, 2, 2), espessura) · ("lc", array (k, 2, 2),
espessura, cor "#rrggbb") (lote de linhas com cor própria: perfis coloridos por família) · ("le", array (k, 2, 2),
espessura) (linhas de EIXO/CENTRO: traço-ponto finas, NBR 8403 / ISO 128-2; no DXF, camada EIXOS e tipo CENTER) · ("t", x, y, altura, texto,
alinhamento "hv" (h: e/c/d, v: b/m), ângulo) · ("c", x, y, raio, espessura) · ("p", [(x, y)…], cheio) ·
("img", x, y, w, h, caminho ou bytes PNG)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import baloes as B, formatos as F, tabela as T

FINA, MEDIA, GROSSA = 0.13, 0.25, 0.5
H_COTA = 2.5
H_NIVEL = 2.2             # nome do nível junto do EL (era 1,6 na mesma linha: "TOPO / BANZO SUP." ilegível)
SETA = 2.5
EXT_FOLGA, EXT_ALEM = 1.5, 2.0     # mm: folga da extensão a partir da peça e quanto passa além da linha de cota
VERMELHO = "#c62828"
TITULO_LISTA = "LISTA DE DETALHAMENTO"
CAMADAS = ("MOLDURA", "CARIMBO", "VISTAS", "COTAS", "BALOES", "TABELA", "TEXTO", "EIXOS")
TRACO_PONTO = (8.0, 1.2, 0.4, 1.2)   # mm do papel: traço, vão, ponto, vão (linha de centro)


@dataclass
class Grupo:
    id: str
    camada: str
    ancora: tuple
    prims: list
    tipo: str = "fixo"                    # fixo, vista, cota, balao, nota, campo, tabela
    pai: str | None = None
    dados: dict = field(default_factory=dict)
    cor: str | None = None


def _seta(x, y, dx, dy) -> tuple:
    """Seta cheia com a ponta em (x, y) apontando para (dx, dy)."""
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    bx, by = x - ux * SETA, y - uy * SETA
    return ("p", [(x, y), (bx - uy * 0.45, by + ux * 0.45), (bx + uy * 0.45, by - ux * 0.45)], True)


CURTOS = {"TOPO DO PILAR": "TOPO", "BANZO SUP. TRELIÇA": "BANZO SUP.", "BANZO INF. TRELIÇA": "BANZO INF.",
          "BASE DOS PILARES": "BASE"}            # nome do nível na mesma linha do EL (níveis juntos)


def _curto(nome: str) -> str:
    return next((I.t(c) for k, c in CURTOS.items() if I.t(k) == nome), nome)


def prims_cota(c: dict, hw: float, hh: float, escala: float, cx: float, cy: float) -> list:
    """Cota automática (h: horizontal embaixo da vista; v: vertical à esquerda; el: elevação à direita), no papel
    relativo ao centro da vista. Cota do usuário (Cota inteligente): nucleo/detalhe/cotas_usuario.prims."""
    if c.get("usuario"):
        from nucleo.detalhe import cotas_usuario as CU
        return CU.prims(c)
    from nucleo.detalhe import detalhe_auto as DT, eixos as EX
    if c["tipo"] in DT.TIPOS:                          # anotações automáticas da vista de detalhe
        return DT.prims(c)
    if c["tipo"] in EX.TIPOS:
        return EX.prims(c, hw, hh, escala, cx, cy)
    lado, t = float(c["lado"]), c["texto"]
    if c["tipo"] == "el":
        y = (c["a"] - cy) / escala
        x1 = hw + lado
        nomes = [n.strip() for n in str(c.get("nome") or "").split(" / ") if n.strip()]   # 1 peça por linha
        junto = " / ".join(_curto(n) for n in nomes) if nomes and c.get("nome_linha") else ""
        if junto:                                       # níveis juntos: "+7,00  BANZO INF. TRELIÇA" numa linha
            nomes = []
        cheio = bool(nomes or junto)
        larg = max([len(n) for n in nomes] + [len(t) + (len(junto) + 2) * (H_NIVEL / 2.2)])
        out = [("l", hw + 1.0, y, x1 + (6.0 + 0.62 * 2.2 * larg if cheio else 18.0), y, FINA),
               ("p", [(x1 + 1.5, y + 2.6), (x1 + 4.5, y + 2.6), (x1 + 3.0, y)], cheio),
               ("t", x1 + 6.0, y + 0.8, H_COTA, t, "eb", 0.0)]
        if junto:
            from nucleo.detalhe.largura import largura
            out.append(("t", x1 + 6.0 + largura(t, H_COTA) + 1.2, y + 0.8, H_NIVEL, junto, "eb", 0.0))
        return out + [("t", x1 + 6.0, y - 3.0 - 2.6 * k, H_NIVEL, n, "eb", 0.0) for k, n in enumerate(nomes)]
    from nucleo.detalhe.cota_linear import prims_hv
    return prims_hv(c, hw, hh, escala, cx, cy)


def _meio_texto(c, a: float, b: float, escala: float, t: str) -> tuple[float, float]:
    from nucleo.detalhe.cota_linear import meio_texto
    return meio_texto(c, a, b, escala, t)


def prims_balao(b: dict) -> list:
    px, py = b["ponta"]
    x, y = b["pos"]
    r = B.D_BALAO / 2
    d = math.hypot(x - px, y - py)
    out = [("p", [(px + 0.6 * math.cos(k * math.pi / 4), py + 0.6 * math.sin(k * math.pi / 4)) for k in range(8)],
            True)]
    if d > r:
        out.append(("l", px, py, x - (x - px) * r / d, y - (y - py) * r / d, FINA))
    num = "?" if b.get("orfao") or b.get("numero") is None else str(b["numero"])
    return out + [("c", x, y, r, MEDIA), ("t", x, y, B.H_TXT, num, "cm", 0.0)]


def _nota(nt: dict) -> list:
    if nt.get("gerais"):                               # bloco de notas gerais: título + linhas
        from nucleo.detalhe.anotacoes import prims_gerais
        return prims_gerais(nt.get("texto", ""))
    return prims_nota(nt.get("texto", ""))


def prims_nota(texto: str, h: float = 3.5) -> list:
    return [("t", 0.0, -k * h * 1.5, h, s, "eb", 0.0) for k, s in enumerate(str(texto).split("\n"))]


def prims_responsavel(w: float, h: float, ass: dict | None) -> list:
    """Campo do responsável técnico: a assinatura (imagem) sobre a linha e, embaixo, nome e registro centralizados
    (o que vier preenchido). Sem assinatura (sem a senha): só a linha em branco."""
    linha = 11.0
    out = [("l", 5.0, linha, w - 5.0, linha, FINA)]
    if not ass:
        return out
    if ass.get("png"):
        out.append(("img", 5.0, linha + 0.5, w - 10.0, h - linha - 4.0, ass["png"]))
    if ass.get("nome"):
        out.append(("t", w / 2, linha - 3.5, 2.2, str(ass["nome"]), "cm", 0.0))
    if ass.get("crea"):
        crea = str(ass["crea"]).strip()
        out.append(("t", w / 2, linha - 7.0, 2.0, crea if crea.upper().startswith("CREA") else "CREA " + crea,
                     "cm", 0.0))
    return out


def _moldura_modelo(mod: dict) -> list:
    """Linhas e textos fixos do modelo de folha importado/salvo (nucleo/detalhe/modelos_folha)."""
    out = [("l", *ln[:4], FINA) for ln in mod.get("linhas") or []]
    return out + [("t", x, y, h, t, al, 0.0) for x, y, h, t, al in mod.get("textos") or []]


def _moldura(fmt: str, mod=None) -> list:
    if isinstance(mod, dict) and not mod.get("padrao"):
        return _moldura_modelo(mod)
    W, H = F.tamanho(fmt)
    r = F.moldura(fmt)
    nc, nl = F.zonas(fmt)
    out = [("l", 0, 0, W, 0, FINA), ("l", W, 0, W, H, FINA), ("l", W, H, 0, H, FINA), ("l", 0, H, 0, 0, FINA),
           ("l", r.x, r.y, r.x2, r.y, GROSSA), ("l", r.x2, r.y, r.x2, r.y2, GROSSA),
           ("l", r.x2, r.y2, r.x, r.y2, GROSSA), ("l", r.x, r.y2, r.x, r.y, GROSSA)]
    m = F.margens(fmt)[1]
    for k in range(nc):
        x = r.x + (k + 0.5) * r.w / nc
        out += [("t", x, r.y2 + m / 2, 2.5, str(k + 1), "cm", 0.0), ("t", x, r.y - m / 2, 2.5, str(k + 1), "cm", 0.0)]
        if k:
            xs = r.x + k * r.w / nc
            out += [("l", xs, r.y2, xs, r.y2 + m * 0.6, FINA), ("l", xs, r.y, xs, r.y - m * 0.6, FINA)]
    for k in range(nl):
        y = r.y2 - (k + 0.5) * r.h / nl
        le = chr(ord("A") + k)
        out += [("t", r.x - 4, y, 2.5, le, "cm", 0.0), ("t", r.x2 + m / 2, y, 2.5, le, "cm", 0.0)]
    return out


def _carimbo(fo) -> list[Grupo]:
    mod = fo.modelo if isinstance(fo.modelo, dict) and not fo.modelo.get("padrao") else None
    c = F.carimbo(fo.formato, mod)
    gr = [] if mod else [("l", c.x, c.y2, c.x2, c.y2, GROSSA), ("l", c.x, c.y, c.x, c.y2, GROSSA)]
    out = []
    for k, r in F.celulas_carimbo(fo.formato, mod):
        if not mod:                                    # modelo de folha: as linhas e os rótulos são os dele
            gr += [("l", r.x, r.y, r.x2, r.y, FINA), ("l", r.x2, r.y, r.x2, r.y2, FINA),
                   ("l", r.x, r.y2, r.x2, r.y2, FINA), ("l", r.x, r.y, r.x, r.y2, FINA)]
        h = 3.5 if k in ("titulo", "projeto") else 2.0 if k.endswith("_data") else 2.5
        h = min(h, max(1.5, r.h - 1.2)) if mod else h
        rot = [] if mod else [("t", 1.0, r.h - 0.8 - 1.6, 1.6, I.t(F.CAMPOS[k]).upper(), "eb", 0.0)]
        if k == "numero":                              # nº da folha grande e o nome dela embaixo
            hn = min(9.0, r.h * 0.5)
            pr = rot + [("t", r.w / 2, r.h * 0.5, hn, fo.campos.get(k, ""), "cm", 0.0),
                        ("t", r.w / 2, r.h * 0.13, min(2.2, r.h * 0.15), getattr(fo, "titulo", ""), "cm", 0.0)]
        else:
            pr = rot + (prims_responsavel(r.w, r.h, fo.assinatura) if k == "responsavel" else
                        [("t", 1.5, (r.h - 2.6) / 2, h, fo.campos.get(k, ""), "em", 0.0)])
        out.append(Grupo("campo:" + k, "CARIMBO", (r.x, r.y), pr, "campo", dados={"chave": k, "w": r.w, "h": r.h}))
    return [Grupo("carimbo", "CARIMBO", (0.0, 0.0), gr)] + out


def _tabela(fo, des) -> list[Grupo]:
    out = []
    ws = des.larguras
    xs = [0.0]
    for w in ws:
        xs.append(xs[-1] + w)
    for k, bl in enumerate(fo.blocos):
        r = bl.ret
        n = bl.fim - bl.ini
        nr = 0                                                  # rodapé (linhas de texto): sem as divisões
        while nr < n and isinstance(des.linhas[bl.fim - 1 - nr], str):
            nr += 1
        y0 = T.H_LIN * nr
        pr = [("l", 0, 0, r.w, 0, MEDIA), ("l", 0, r.h, r.w, r.h, MEDIA)]
        pr += [("l", x, y0, x, r.h, FINA) for x in xs[1:-1]] + [("l", x, 0, x, r.h, FINA) for x in (xs[0], xs[-1])]
        pr += [("l", 0, k2 * T.H_LIN, r.w, k2 * T.H_LIN, FINA) for k2 in range(1, n + 1)]
        for x, w, s in zip(xs, ws, des.cabecalho):
            pr.append(("t", x + w / 2, r.h - T.H_CAB / 2, T.H_TXT, s, "cm", 0.0))
        for i in range(n):
            lin = des.linhas[bl.ini + i]
            y = r.h - T.H_CAB - (i + 0.5) * T.H_LIN
            if isinstance(lin, str):
                pr.append(("t", T.PAD, y, T.H_RODAPE, lin, "em", 0.0))
                continue
            for c, (x, w, s) in enumerate(zip(xs, ws, lin)):
                pr.append(("t", x + T.PAD, y, T.H_TXT, s, "em", 0.0) if c == 2 and str(s).strip() else
                          ("t", x + w / 2, y, T.H_TXT, T.celula(s), "cm", 0.0))
        if k == 0 and fo.tipo in ("conjunto", "unica"):     # título da lista em cima do 1º bloco (como no SW)
            ht = r.h + T.H_TIT
            pr += [("l", 0, r.h, 0, ht, MEDIA), ("l", r.w, r.h, r.w, ht, MEDIA), ("l", 0, ht, r.w, ht, MEDIA),
                   ("t", r.w / 2, r.h + T.H_TIT / 2, 3.0, I.t(TITULO_LISTA), "cm", 0.0)]
        out.append(Grupo(f"tabela:{k}", "TABELA", (r.x, r.y), pr, "tabela"))
    return out


def titulo_vista(v) -> list:
    """Como no SOLIDWORKS: uma linha embaixo da vista, "VISTA FRONTAL  ESC. 1:50" (isométrica maior)."""
    hw, hh = v.meia
    t = f"{v.titulo}  {I.t('ESC.')} {F.escala_texto(v.escala)}"
    if getattr(v, "estilo", "") == "geral":           # prancha geral: "VISTA X" sublinhado / "ESCALA 1:N"
        y = -hh - (26.0 if v.cotas else 6.0) if v.nome != "iso" else -hh - 6.0
        w = 0.62 * 3.5 * len(v.titulo) / 2
        return [("t", 0.0, y, 3.5, v.titulo, "cb", 0.0), ("l", -w, y - 1.0, w, y - 1.0, MEDIA),
                ("t", 0.0, y - 5.0, 2.5, f"{I.t('ESCALA')} {F.escala_texto(v.escala)}", "cb", 0.0)]
    conj = v.id.rsplit("/", 1)[-1] == "iso"            # o da folha de conjunto (2ª folha: "<id>/iso")
    h = 5.0 if conj else 3.5
    y = -hh - B.AFAST - 9.0 if conj else -hh - (24.0 if v.cotas else 8.0)
    baixo = [float(c.get("base", -hh)) - float(c["lado"]) for c in v.cotas if c.get("tipo") == "h"
             and not c.get("oculta") and not c.get("usuario") and "lado" in c and not c.get("acima")]
    if baixo and not conj:                             # abaixo da cota horizontal mais baixa (fora a fora)
        y = min(y, min(baixo) - EXT_ALEM - h - 1.0)
    ps = v.titulo.split(" — ", 1)
    detalhe = bool(getattr(v, "circulo", None) or getattr(v, "anotar", None))     # detalhes: sempre 2 linhas
    if len(ps) == 2 and (detalhe or 0.6 * h * len(t) > max(2 * hw + 2 * B.AFAST, 40.0)):   # ou mais largo
        esc = f"{ps[0]}  {I.t('ESC.')} {F.escala_texto(v.escala)}"
        y = _abaixo_baloes(v, y, h)
        return [("t", 0.0, y, h, esc, "cb", 0.0), ("t", 0.0, y - 1.5 * h, h * 0.8, ps[1], "cb", 0.0)]
    return [("t", 0.0, _abaixo_baloes(v, y, h), h, t, "cb", 0.0)]


def _abaixo_baloes(v, y: float, h: float) -> float:
    """Linha de base do título: a padrão, ou abaixo do balão mais baixo que estiver na faixa dele (nunca cruza)."""
    hw = 0.6 * h * (len(v.titulo) + 12) / 2
    ys = [float(b["pos"][1]) for b in getattr(v, "baloes", None) or ()
          if not b.get("oculto") and abs(float(b["pos"][0])) < hw + B.D_BALAO]
    lim = min(ys, default=None)
    if lim is None or lim - B.D_BALAO / 2 - 1.5 > y + h:
        return y
    return min(y, lim - B.D_BALAO / 2 - 1.5 - h)


def _contornos(v, cont) -> list:
    """Contorno dos perfis: preto ("ls") ou, com a opção de cores, um lote por cor de família ("lc")."""
    cores = getattr(v, "cores", None)
    if not cores or not len(cont) or len(v.geo.dono) != len(cont):
        return [("ls", cont, MEDIA)]
    cs = [cores.get(f) for f in v.geo.barras]
    por: dict = {}
    for k, d in enumerate(v.geo.dono):
        por.setdefault(cs[int(d)], []).append(k)
    return [("ls", cont[ks], MEDIA) if c is None else ("lc", cont[ks], MEDIA, c) for c, ks in por.items()]


def _vista(v) -> list[Grupo]:
    hw, hh = v.meia
    n = v.escala
    ev = v.geo.eixos if v.geo.eixos_vis is None else v.geo.eixos_vis      # sem os trechos ocultos
    eixos = (np.asarray(ev, float).reshape(-1, 2, 2) - [v.cx, v.cy]) / n
    cont = (v.geo.contorno - [v.cx, v.cy]) / n
    gid = "vista:" + v.id
    linhas = [("le", eixos, FINA)] + _contornos(v, cont)       # eixos: traço-ponto fino
    if len(v.geo.ocultas):                             # "Linhas ocultas visíveis": finas e tracejadas
        from nucleo.detalhe.ocultas import tracejar
        linhas.append(("ls", tracejar((v.geo.ocultas - [v.cx, v.cy]) / n), FINA))
    if getattr(v.geo, "blocos", None):                 # blocos de concreto das bases (hachura nas ortogonais)
        from nucleo.detalhe.blocos import prims as prims_blocos
        linhas += prims_blocos(v.geo.blocos, v.cx, v.cy, n, v.nome != "iso", getattr(v.geo, "abertos", ()))
    if v.geo.secoes:                                   # vista em corte: seções cortadas hachuradas
        from nucleo.detalhe.hachura import prims as hachura
        linhas += hachura(v.geo.secoes, v.cx, v.cy, n)
    if getattr(v.geo, "quebras", None) and not getattr(v, "circulo", None):     # vista interrompida
        from nucleo.detalhe import quebra as Q
        linhas += Q.prims(Q.linhas_vista(v.geo.quebras, v.nome), hh, v.cx, n)
    if getattr(v, "circulo", None):                    # vista de detalhe: círculo de limite
        linhas.append(("c", 0.0, 0.0, v.circulo / n, FINA))
    g = [Grupo(gid, "VISTAS", v.centro, linhas + titulo_vista(v), "vista",
               dados={"id": v.id, "nome": v.nome, "escala": n, "pai": v.pai, "titulo": v.titulo,
                      "trava": getattr(v, "trava", None)})]
    for c in v.cotas:
        if not c.get("oculta"):
            g.append(Grupo("cota:" + c["id"], "COTAS", (0.0, 0.0), prims_cota(c, hw, hh, n, v.cx, v.cy), "cota",
                           gid, dados=dict(c, hw=hw, hh=hh, escala=n, cx=v.cx, cy=v.cy)))
    for b in v.baloes:
        if not b.get("oculto"):
            g.append(Grupo("balao:" + b["id"], "BALOES", (0.0, 0.0), prims_balao(b), "balao", gid, dados=dict(b),
                           cor=VERMELHO if b.get("orfao") else None))
    return g


def grupos(des, k: int) -> list[Grupo]:
    """Grupos da folha k (0 = folha 1), na ordem de desenho."""
    fo = des.folhas[k]
    out = [Grupo("moldura", "MOLDURA", (0.0, 0.0), _moldura(fo.formato, fo.modelo))] + _carimbo(fo) + _tabela(fo, des)
    if fo.tipo == "lista":
        r = F.moldura(fo.formato, fo.modelo)
        out.append(Grupo("titulo_lista", "TEXTO", (r.x + T.FOLGA, r.y2 - T.FOLGA - 4),
                         [("t", 0, 0, 3.5, I.t("LISTA DE CORTE (continuação)"), "eb", 0.0)]))
    if (getattr(fo, "extras", None) or {}).get("consolidada"):
        from nucleo.detalhe import consolidada as CO
        out.append(CO.grupo(*fo.extras["consolidada"]))
    if fo.tipo == "geral":
        from nucleo.detalhe import geral as GE
        out += GE.grupos(fo, (getattr(fo, "extras", None) or {}).get("paleta"))
    for v in fo.vistas:
        out += _vista(v)
    from nucleo.detalhe import chamadas as CH
    out += CH.grupos(fo, des.estado)
    for nt in fo.notas:
        p = nt.get("pos") or (50.0, 50.0)
        out.append(Grupo("nota:" + str(nt.get("id")), "TEXTO", (float(p[0]), float(p[1])),
                         _nota(nt), "nota", dados=dict(nt)))
    return out


def absolutas(gs: list[Grupo]):
    """(grupo, deslocamento absoluto da âncora) de cada grupo, somando a âncora do pai."""
    anc = {}
    for g in gs:
        base = anc.get(g.pai, (0.0, 0.0)) if g.pai else (0.0, 0.0)
        anc[g.id] = (base[0] + g.ancora[0], base[1] + g.ancora[1])
        yield g, anc[g.id]
