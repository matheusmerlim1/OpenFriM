"""Montagem das folhas do detalhamento a partir do modelo + estado de edição.

Folha 1: vista isométrica grande à esquerda (título "VISTA ISOMÉTRICA — <conjunto>"), lista de corte à direita em
colunas acima do carimbo e balões dos itens na isométrica. Folha 2: vistas frontal, superior (abaixo da frontal) e
lateral esquerda (à direita da frontal) — 1º diedro, mesma escala, alinhadas — com as cotas características. Folhas
seguintes: continuação da lista de corte, se não couber na 1.

As edições (nucleo/detalhe/estado.py) entram por cima do automático: posição e escala de cada vista, afastamento,
texto e visibilidade das cotas, posição e visibilidade dos balões, balões do usuário, notas e campos do carimbo."""
from __future__ import annotations

from dataclasses import dataclass, field
from nucleo import idioma as I
from nucleo.detalhe import baloes as B, cotas as C, estado as E, formatos as F, projecao as P, tabela as T
from nucleo.detalhe.lista import COLUNAS, lista_corte

PR_H = 2.5                 # mm: altura do texto das cotas (nucleo/detalhe/primitivas.H_COTA)
PAD_VISTA = 20.0           # mm em volta da isométrica (balões)
PAD = {"e": 26.0, "d": 26.0, "b": 30.0, "c": 6.0}     # em volta das ortogonais: cotas, EL e título
H_TITULO = 4.0             # mm: título das vistas ortogonais (isométrica: 5)


@dataclass
class Vista:
    nome: str
    titulo: str
    geo: P.VistaGeo
    escala: float
    centro: tuple                         # no papel
    cx: float                             # centro (mm do modelo, coordenadas da vista) que vai no centro
    cy: float
    cotas: list = field(default_factory=list)
    baloes: list = field(default_factory=list)
    id: str = ""

    def __post_init__(self):
        self.id = self.id or self.nome

    def local(self, x, y) -> tuple[float, float]:
        return (x - self.cx) / self.escala, (y - self.cy) / self.escala

    @property
    def meia(self) -> tuple[float, float]:
        """Meia largura e meia altura da vista no papel, em volta do centro (pelo contorno)."""
        x0, y0, x1, y1 = self.geo.caixa
        return (max(abs(x0 - self.cx), abs(x1 - self.cx)) / self.escala,
                max(abs(y0 - self.cy), abs(y1 - self.cy)) / self.escala)


@dataclass
class Folha:
    numero: int
    formato: str
    tipo: str                             # "conjunto", "vistas" ou "lista"
    vistas: list = field(default_factory=list)
    blocos: list = field(default_factory=list)
    notas: list = field(default_factory=list)
    campos: dict = field(default_factory=dict)
    assinatura: dict | None = None        # {"png", "nome", "crea"} — só na exportação, depois da senha


@dataclass
class Desenho:
    folhas: list
    lista: object
    cabecalho: list
    linhas: list
    larguras: list
    estado: dict


def _area_iso(formato: str, x_tab: float, proib: list) -> F.Ret:
    r, c, g = F.moldura(formato), F.carimbo(formato), T.FOLGA
    alto = F.Ret(r.x + g, c.y2 + g, x_tab - r.x - 2 * g, r.y2 - c.y2 - 2 * g)
    cheio = F.Ret(r.x + g, r.y + g, min(x_tab, c.x) - r.x - 2 * g, r.h - 2 * g)
    a = max((alto, cheio), key=lambda q: q.w * q.h if q.w > 0 and q.h > 0 else -1)
    return a


def _vista_iso(geo, area: F.Ret, ed: dict, nome_conj: str) -> Vista:
    n = F.escala_que_cabe(geo.largura, geo.altura, area.w - 2 * PAD_VISTA, area.h - 2 * PAD_VISTA - 8)
    n = float((ed.get("iso") or {}).get("escala") or n)
    x0, y0, x1, y1 = geo.caixa
    tit = f"{I.t(P.NOMES['iso'])} — {nome_conj}".upper() if nome_conj else I.t(P.NOMES["iso"])
    return Vista("iso", tit, geo, n, (area.x + area.w / 2, area.y + area.h / 2 + 4), (x0 + x1) / 2, (y0 + y1) / 2)


def _orto(geos: dict, formato: str, proib: list, ed: dict) -> list[Vista]:
    """Frontal em cima à esquerda, superior embaixo dela, lateral à direita — menor 1:n em que cabem sem tocar no
    carimbo nem na imagem."""
    r, g = F.moldura(formato), T.FOLGA
    fr, su, la = geos["frontal"], geos["superior"], geos["lateral"]
    X = (min(fr.caixa[0], su.caixa[0]), max(fr.caixa[2], su.caixa[2]))
    Z = (min(fr.caixa[1], la.caixa[1]), max(fr.caixa[3], la.caixa[3]))
    Yv, Yl = (su.caixa[1], su.caixa[3]), (la.caixa[0], la.caixa[2])
    pw, ph = PAD["e"] + PAD["d"], PAD["b"] + PAD["c"]
    esc = None
    for n in F.AUTO:
        wf, hf = (X[1] - X[0]) / n + pw, (Z[1] - Z[0]) / n + ph
        hs, wl = (Yv[1] - Yv[0]) / n + ph, (Yl[1] - Yl[0]) / n + pw
        bf = F.Ret(r.x + g, r.y2 - g - hf, wf, hf)
        bs = F.Ret(bf.x, bf.y - hs, wf, hs)
        bl = F.Ret(bf.x2, bf.y, wl, hf)
        if bs.y >= r.y + g and bl.x2 <= r.x2 - g and not any(b.cruza(p) for b in (bs, bl) for p in proib):
            esc = (n, bf, bs, bl)
            break
    if esc is None:
        n = float(F.AUTO[-1])
        esc = (n, F.Ret(r.x + g, r.y2 / 2, 1, 1), F.Ret(r.x + g, r.y + g, 1, 1), F.Ret(r.x2 / 2, r.y2 / 2, 1, 1))
    n, bf, bs, bl = esc

    def centro(b):
        return (b.x + PAD["e"] + (b.w - PAD["e"] - PAD["d"]) / 2, b.y + PAD["b"] + (b.h - PAD["b"] - PAD["c"]) / 2)
    out = []
    for nome, geo, b, cx, cy in (("frontal", fr, bf, sum(X) / 2, sum(Z) / 2), ("superior", su, bs, sum(X) / 2,
                                                                                  sum(Yv) / 2),
                                 ("lateral", la, bl, sum(Yl) / 2, sum(Z) / 2)):
        nn = float((ed.get(nome) or {}).get("escala") or n)
        out.append(Vista(nome, I.t(P.NOMES[nome]), geo, nn, centro(b), cx, cy))
    return out


def _aplicar_vista(v: Vista, ed: dict):
    e = ed.get(v.nome) or {}
    if isinstance(e.get("pos"), (list, tuple)) and len(e["pos"]) == 2:
        v.centro = (float(e["pos"][0]), float(e["pos"][1]))


def _escalonar_el(cs: list, escala: float):
    """Elevação a menos de 1,5 texto da anterior no papel (níveis quase iguais) começa oculta — o texto não se
    sobrepõe; o usuário pode mostrá-la (Mostrar cotas ocultas)."""
    ultimo = None
    for c in sorted((c for c in cs if c["tipo"] == "el"), key=lambda c: c["a"]):
        y = c["a"] / escala
        if ultimo is not None and y - ultimo < 1.5 * PR_H:
            c["oculta_auto"] = True
            continue
        ultimo = y


def _cotas(m, v: Vista, est: dict):
    cs = C.cotas_vista(m, v.geo)
    _escalonar_el(cs, v.escala)
    for c in cs:
        e = est["cotas"].get(c["id"]) or {}
        c["auto"] = c["texto"]
        if "lado" in e:
            c["lado"] = float(e["lado"])
        if e.get("texto"):
            c["texto"] = str(e["texto"])
        c["oculta"] = bool(e.get("oculta", c.get("oculta_auto", False)))
        v.cotas.append(c)


def _baloes(v: Vista, lista, est: dict):
    hw, hh = v.meia
    loc = {f: v.local(*p) for f, p in v.geo.meio.items()}
    its = [(it.numero, it.chave, it.barras) for it in lista.itens]
    for b in B.automaticos(its, loc, hw, hh):
        e = est["baloes"].get(b["chave"]) or {}
        if isinstance(e.get("pos"), (list, tuple)) and len(e["pos"]) == 2:
            b["pos"] = (float(e["pos"][0]), float(e["pos"][1]))
        b["oculto"], b["id"], b["usuario"], b["orfao"] = bool(e.get("oculto")), "a:" + b["chave"], False, False
        v.baloes.append(b)
    for u in est["baloes_usuario"]:
        if u.get("vista") != v.nome:
            continue
        f = u.get("barra")
        orfao = f not in loc
        ponta = tuple(u.get("ponta") or (0.0, 0.0)) if orfao else loc[f]
        u["ponta"] = list(ponta)
        v.baloes.append({"id": "u:" + str(u.get("id")), "chave": None, "barra": f, "usuario": True, "orfao": orfao,
                         "numero": None if orfao else lista.por_barra.get(f), "ponta": ponta,
                         "pos": tuple(u.get("pos") or (ponta[0] + 10, ponta[1] + 10)), "oculto": False})


def _campos(m, est: dict, pref: dict, lista, n_folha: int, total: int, escala: float | None) -> dict:
    mats = sorted({it.material for it in lista.itens if it.material})
    auto = {"titulo": str(getattr(m, "titulo", "") or ""), "escala": F.escala_texto(escala) if escala else "",
            "folha": f"{n_folha} {I.t('de')} {total}", "peso": f"{lista.massa_total:.1f} kg".replace(".", I.decimal()),
            "material": ", ".join(mats[:3]) + ("…" if len(mats) > 3 else "")}
    out = {k: "" for k in F.CAMPOS}
    out.update({k: v for k, v in auto.items() if v})
    out.update({k: str(v) for k, v in (pref.get("carimbo") or {}).items() if k in out and v and k not in F.AUTOMATICOS})
    out.update({k: str(v) for k, v in est["carimbo"].items() if k in out and str(v).strip()})
    return out


def chave_modelo(m) -> int:
    """Muda quando a geometria, as seções ou os materiais mudam (o que as vistas e a lista usam)."""
    bs = tuple((f, b["i"], b["j"], b.get("secao"), b.get("ang"), b.get("cardinal")) for f, b in sorted(m.barras.items()))
    js = tuple((n, tuple(map(float, p))) for n, p in sorted(m.juntas.items()))
    return hash((bs, js, repr(sorted(m.secoes.items(), key=lambda kv: kv[0])), repr(m.materiais)))


def _do_modelo(m, cache):
    if cache is None:
        return P.vistas(m), lista_corte(m)
    ch = chave_modelo(m)
    if cache.get("chave") != ch:
        cache.clear()
        cache.update(chave=ch, geos=P.vistas(m), lista=lista_corte(m))
    return cache["geos"], cache["lista"]


def gerar(m, est: dict | None = None, pref: dict | None = None, nome_conjunto: str = "",
          assinatura: dict | None = None, cache: dict | None = None) -> Desenho:
    """Folhas do modelo com as edições do estado (None = o do modelo). assinatura = {"png", "nome", "crea"} da
    assinatura protegida (nucleo/assinatura_senha.para_impressao, depois da senha): vai no campo Responsável técnico
    do carimbo; None = o campo sai em branco (só a linha). cache = {} guardado por quem chama (editor): vistas e lista
    refeitas só quando o modelo muda (chave_modelo)."""
    est = E.normalizar(E.do_modelo(m) if est is None else est)
    pref = E.prefs() if pref is None else pref
    fmt = est["formato"] if est["formato"] in F.FORMATOS else F.PADRAO
    geos, lista = _do_modelo(m, cache)
    cab = [I.t(c) for c in COLUNAS]
    linhas = lista.linhas()
    ws = T.larguras(cab, linhas)
    proib = [F.carimbo(fmt)]
    dist = T.distribuir(F.moldura(fmt), proib, len(linhas), sum(ws))
    x_tab = min([b.ret.x for b in dist[0]], default=F.moldura(fmt).x2)
    ed = est["vistas"]
    nome = est["carimbo"].get("titulo") or str(getattr(m, "titulo", "") or nome_conjunto or "")
    f1 = Folha(1, fmt, "conjunto", blocos=dist[0])
    f1.vistas.append(_vista_iso(geos["iso"], _area_iso(fmt, x_tab, proib), ed, nome))
    f2 = Folha(2, fmt, "vistas", vistas=_orto(geos, fmt, proib, ed))
    folhas = [f1, f2] + [Folha(3 + k, fmt, "lista", blocos=bl) for k, bl in enumerate(dist[1:]) if bl]
    for fo in folhas:
        for v in fo.vistas:
            _aplicar_vista(v, ed)
            if v.nome == "iso":
                _baloes(v, lista, est)
            else:
                _cotas(m, v, est)
        fo.notas = [n for n in est["notas"] if int(n.get("folha", 1)) == fo.numero]
        fo.assinatura = assinatura
        esc = fo.vistas[0].escala if fo.vistas else None
        fo.campos = _campos(m, est, pref, lista, fo.numero, len(folhas), esc)
    return Desenho(folhas, lista, cab, linhas, ws, est)
