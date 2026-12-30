"""Montagem das folhas do detalhamento a partir do modelo + estado de edição.

Folha 1: vista isométrica grande à esquerda (título "VISTA ISOMÉTRICA — <conjunto>"), lista de corte à direita em
colunas acima do carimbo e balões dos itens na isométrica. Folha 2: vistas frontal, superior (abaixo da frontal) e
lateral esquerda (à direita da frontal) — 1º diedro, mesma escala, alinhadas — com as cotas características. Folhas
seguintes: continuação da lista de corte, se não couber na 1. Folha 3: prancha geral (nucleo/detalhe/geral) —
pórtico, isométrica, superior e lateral, cada uma com a sua escala, com malha de eixos, níveis e quantidades.

As edições (nucleo/detalhe/estado.py) entram por cima do automático: posição e escala de cada vista, afastamento,
texto e visibilidade das cotas, posição e visibilidade dos balões, balões do usuário, notas e campos do carimbo."""
from __future__ import annotations

from dataclasses import dataclass, field
from nucleo import idioma as I
from nucleo.detalhe import ampliado as AM, baloes as B, consolidada as CO, corte as CT, cotas as C
from nucleo.detalhe import cotas_usuario as CU, estado as E, ligacoes as LG
from nucleo.detalhe import folhas as FL, formatos as F, geral as GE, projecao as P, tabela as T, unica as UN
from nucleo.detalhe.conjunto import _area_iso, _lista_conjunto, _vista_iso
from nucleo.detalhe.lista import COLUNAS, NOTA, NOTA_EIXO, lista_corte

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
    pai: str | None = None                # vista de onde foi projetada (alinhada com ela)
    trava: str | None = None              # "x"/"y": coordenada presa pelo alinhamento (só move na outra)
    estilo: str = ""                      # "geral": título em 2 linhas (VISTA X / ESCALA 1:N)
    cores: dict | None = None             # barra → cor do perfil (opção "cores"); None = preto
    circulo: float | None = None          # vista de detalhe: raio (mm do modelo) do círculo de limite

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
    tipo: str                             # "conjunto", "vistas", "branca" ou "lista" (continuação)
    id: str = ""                          # da folha no estado (nucleo/detalhe/folhas)
    nome: str = ""                        # o da aba
    escala: float | None = None           # escala da folha (vistas sem escala própria)
    vistas: list = field(default_factory=list)
    blocos: list = field(default_factory=list)
    notas: list = field(default_factory=list)
    campos: dict = field(default_factory=dict)
    assinatura: dict | None = None        # {"png", "nome", "crea"} — só na exportação, depois da senha
    modelo: dict | None = None            # modelo de folha (nucleo/detalhe/modelos_folha); None = o do OpenFriM
    titulo: str = ""                      # nome da folha no carimbo (o do usuário ou o do tipo)
    extras: dict = field(default_factory=dict)       # prancha geral: faixa da obra, tabela de quantidades, eixos


@dataclass
class Desenho:
    folhas: list
    lista: object
    cabecalho: list
    linhas: list
    larguras: list
    estado: dict
    padrao: list | None = None            # folhas automáticas escolhidas (estado sem folhas): FL.fixar(est, padrao)


def _orto(geos: dict, formato: str, proib: list, ed: dict, esc_folha=None, mod=None) -> list[Vista]:
    """Frontal em cima à esquerda, superior embaixo dela, lateral à direita — menor 1:n em que cabem sem tocar no
    carimbo nem na imagem."""
    r, g = F.moldura(formato, mod), T.FOLGA
    fr, su, la = geos["frontal"], geos["superior"], geos["lateral"]
    X = (min(fr.caixa[0], su.caixa[0]), max(fr.caixa[2], su.caixa[2]))
    Z = (min(fr.caixa[1], la.caixa[1]), max(fr.caixa[3], la.caixa[3]))
    Yv, Yl = (su.caixa[1], su.caixa[3]), (la.caixa[0], la.caixa[2])
    pw, ph = PAD["e"] + PAD["d"], PAD["b"] + PAD["c"]
    esc = None
    for n in ([esc_folha] if esc_folha else F.AUTO):
        wf, hf = (X[1] - X[0]) / n + pw, (Z[1] - Z[0]) / n + ph
        hs, wl = (Yv[1] - Yv[0]) / n + ph, (Yl[1] - Yl[0]) / n + pw
        bf = F.Ret(r.x + g, r.y2 - g - hf, wf, hf)
        bs = F.Ret(bf.x, bf.y - hs, wf, hs)
        bl = F.Ret(bf.x2, bf.y, wl, hf)
        if esc_folha or bs.y >= r.y + g and bl.x2 <= r.x2 - g and not any(b.cruza(p) for b in (bs, bl) for p in proib):
            esc = (n, bf, bs, bl)
            break
    if esc is None:
        n = float(esc_folha or F.AUTO[-1])
        esc = (n, F.Ret(r.x + g, r.y2 / 2, 1, 1), F.Ret(r.x + g, r.y + g, 1, 1), F.Ret(r.x2 / 2, r.y2 / 2, 1, 1))
    n, bf, bs, bl = esc

    def centro(b):
        return (b.x + PAD["e"] + (b.w - PAD["e"] - PAD["d"]) / 2, b.y + PAD["b"] + (b.h - PAD["b"] - PAD["c"]) / 2)
    out = []
    for nome, geo, b, cx, cy in (("frontal", fr, bf, sum(X) / 2, sum(Z) / 2), ("superior", su, bs, sum(X) / 2,
                                                                                  sum(Yv) / 2),
                                 ("lateral", la, bl, sum(Yl) / 2, sum(Z) / 2)):
        out.append(Vista(nome, I.t(P.NOMES[nome]), geo, float(n), centro(b), cx, cy, pai=FL.PAIS_AUTO.get(nome)))
    return out


def _aplicar_vista(v: Vista, ed: dict):
    e = ed.get(v.id) or {}
    if isinstance(e.get("pos"), (list, tuple)) and len(e["pos"]) == 2:
        v.centro = (float(e["pos"][0]), float(e["pos"][1]))


def _escalonar_el(cs: list, escala: float):
    """Elevação perto demais da de baixo no papel: perde os nomes (1 linha por peça) e, se ainda não couber,
    começa oculta — o texto não se sobrepõe; o usuário pode mostrá-la (Mostrar cotas ocultas)."""
    ultimo = None
    for c in sorted((c for c in cs if c["tipo"] == "el"), key=lambda c: c["a"]):
        y = c["a"] / escala
        n = len(str(c.get("nome") or "").split(" / ")) if c.get("nome") else 0
        if ultimo is not None and n and y - ultimo < 3.6 * PR_H + 2.6 * (n - 1):
            c["nome_linha"] = True                  # sem lugar embaixo: o nome na mesma linha do nível
        if ultimo is not None and y - ultimo < 1.5 * PR_H:
            c["oculta_auto"] = True
            continue
        ultimo = y


def _cotas(m, v: Vista, est: dict, cs: list | None = None):
    if cs is None:
        cs = C.cotas_vista(m, v.geo)
        if v.id != v.nome:                               # vista de uma 2ª folha "vistas": cotas com ids próprios
            cs = [dict(c, id=v.id + c["id"][len(v.nome):]) for c in cs]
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
    ext = {f: (v.local(*v.geo.eixos[k, 0]), v.local(*v.geo.eixos[k, 1])) for k, f in enumerate(v.geo.barras)}
    for b in B.automaticos(its, loc, hw, hh, ext):
        e = est["baloes"].get(b["chave"]) or {}
        if isinstance(e.get("pos"), (list, tuple)) and len(e["pos"]) == 2:
            b["pos"] = (float(e["pos"][0]), float(e["pos"][1]))
        b["oculto"], b["id"], b["usuario"], b["orfao"] = bool(e.get("oculto")), "a:" + b["chave"], False, False
        v.baloes.append(b)
    _baloes_usuario(v, lista, est)


def _baloes_usuario(v: Vista, lista, est: dict):
    loc = {f: v.local(*p) for f, p in v.geo.meio.items()}
    for u in est["baloes_usuario"]:
        if u.get("vista") != v.id:
            continue
        f = u.get("barra")
        orfao = f not in loc
        ponta = tuple(u.get("ponta") or (0.0, 0.0)) if orfao else loc[f]
        u["ponta"] = list(ponta)
        v.baloes.append({"id": "u:" + str(u.get("id")), "chave": None, "barra": f, "usuario": True, "orfao": orfao,
                         "numero": None if orfao else lista.por_barra.get(f), "ponta": ponta,
                         "pos": tuple(u.get("pos") or (ponta[0] + 10, ponta[1] + 10)), "oculto": False})


def _campos(m, est: dict, pref: dict, lista, n_folha: int, total: int, escala) -> dict:
    mats = sorted({it.material for it in lista.itens if it.material})
    auto = {"titulo": str(getattr(m, "titulo", "") or ""), "escala": F.escala_texto(escala) if escala else "",
            "numero": f"{n_folha:02d}",
            "folha": f"{n_folha} {I.t('de')} {total}", "peso": f"{lista.massa_total:.1f} kg".replace(".", I.decimal()),
            "material": ", ".join(mats[:3]) + ("…" if len(mats) > 3 else "")}
    out = {k: "" for k in F.CAMPOS}
    out.update({k: v for k, v in auto.items() if v})
    out.update({k: str(v) for k, v in (pref.get("carimbo") or {}).items() if k in out and v and k not in F.AUTOMATICOS})
    out.update({k: str(v) for k, v in est["carimbo"].items() if k in out and str(v).strip()})
    return out


def chave_modelo(m) -> int:
    """Muda quando a geometria, as seções, os materiais ou os apoios mudam (o que as vistas, a lista e os
    eixos/níveis da prancha geral usam)."""
    bs = tuple((f, b["i"], b["j"], b.get("secao"), b.get("ang"), b.get("cardinal"))
               for f, b in sorted(m.barras.items()))
    js = tuple((n, tuple(map(float, p))) for n, p in sorted(m.juntas.items()))
    rs = repr(sorted((getattr(m, "restricoes", None) or {}).items(), key=lambda kv: str(kv[0]))) + P.chave_blocos(m)
    return hash((bs, js, repr(sorted(m.secoes.items(), key=lambda kv: kv[0])), repr(m.materiais), rs))


class _Geos(dict):
    """Vistas projetadas do modelo por tipo, calculadas na 1ª vez que alguma folha pede."""

    def __init__(self, m):
        super().__init__()
        from nucleo.detalhe import quebra as Q
        self.g3d_inteiro = P.geo3d(m)          # a prancha geral usa a geometria inteira
        self.g3d, _q = Q.aplicar(self.g3d_inteiro)    # conjuntos muito afastados: vista interrompida
        self._inteiras: dict = {}
        self.iso = P.melhor_iso(self.g3d)     # direção da isométrica (a de maior área das 4 do SOLIDWORKS)
        self.extra: dict = {}                 # prancha geral: eixos e pórtico (nucleo/detalhe/geral)

    def inteira(self, tipo):
        """Vista sem interrupção (prancha geral)."""
        if self.g3d is self.g3d_inteiro:
            return self[tipo]
        if tipo not in self._inteiras:
            from dataclasses import replace
            self._inteiras[tipo] = replace(P.projetar(self.g3d_inteiro, tipo), fonte=self.g3d_inteiro)
        return self._inteiras[tipo]

    def __missing__(self, tipo):
        self[tipo] = P.projetar(self.g3d, tipo)
        return self[tipo]


def _do_modelo(m, cache, eixo: bool = False):
    """(projeções, lista de corte) — guardadas no cache até o modelo mudar; eixo = comprimento entre nós."""
    from nucleo.lista_material import guardando_pecas
    if cache is None:
        with guardando_pecas():                         # peças contínuas 1× (pontas das vistas e lista de corte)
            return _Geos(m), lista_corte(m, eixo=eixo)
    ch = chave_modelo(m)
    k = "lista_eixo" if eixo else "lista"
    if cache.get("chave") != ch or k not in cache:
        with guardando_pecas():
            if cache.get("chave") != ch:
                cache.clear()
                cache.update(chave=ch, geos=_Geos(m))
            cache[k] = lista_corte(m, eixo=eixo)
    return cache["geos"], cache[k]


def _vistas_usuario(est: dict, fo: Folha, geos, ed: dict, esc_folha):
    r = F.moldura(fo.formato, fo.modelo)
    for u in est["vistas_usuario"]:
        if str(u.get("folha")) != fo.id or u.get("tipo") not in P.NOMES or (ed.get(u.get("id")) or {}).get("apagada"):
            continue
        geo = geos[u["tipo"]]
        n = esc_folha or F.escala_que_cabe(geo.largura, geo.altura, r.w / 2.5, r.h / 2.5)
        p = u.get("pos") or (r.x + r.w / 2, r.y + r.h / 2)
        x0, y0, x1, y1 = geo.caixa
        fo.vistas.append(Vista(u["tipo"], I.t(P.NOMES[u["tipo"]]), geo, float(n), (float(p[0]), float(p[1])),
                               (x0 + x1) / 2, (y0 + y1) / 2, id=str(u["id"]), pai=u.get("pai")))


def _editar_vistas(fo: Folha, ed: dict):
    """Edições de cada vista: apagada, barras ocultas, título, escala e posição; depois o alinhamento com o pai."""
    vs = []
    for v in fo.vistas:
        e = ed.get(v.id) or {}
        if e.get("apagada"):
            continue
        v.geo = FL.filtrar(v.geo, e.get("ocultas"))
        if str(e.get("titulo") or "").strip():
            v.titulo = str(e["titulo"])
        if e.get("escala"):
            v.escala = float(e["escala"])
        _aplicar_vista(v, ed)
        vs.append(v)
    FL.alinhar(vs, ed)
    fo.vistas = vs


def gerar(m, est: dict | None = None, pref: dict | None = None, nome_conjunto: str = "",
          assinatura: dict | None = None, cache: dict | None = None) -> Desenho:
    """Folhas do modelo com as edições do estado (None = o do modelo), na ordem das abas (nucleo/detalhe/folhas).
    assinatura = {"png", "nome", "crea"} da assinatura protegida (nucleo/assinatura_senha.para_impressao, depois da
    senha): vai no campo Responsável técnico do carimbo; None = o campo sai em branco (só a linha). cache = {}
    guardado por quem chama (editor): vistas e lista refeitas só quando o modelo muda (chave_modelo)."""
    est = E.normalizar(E.do_modelo(m) if est is None else est)
    pref = E.prefs() if pref is None else pref
    eixo = bool((est.get("opcoes") or {}).get("eixo"))
    geos, lista = _do_modelo(m, cache, eixo)
    P.usar_iso(geos.iso)
    with C.guardando({} if cache is None else cache.setdefault("cotas", {})):
        return _gerar(m, est, pref, nome_conjunto, assinatura, geos, lista, eixo)


def _gerar(m, est, pref, nome_conjunto, assinatura, geos, lista, eixo=False) -> Desenho:
    cab = [I.t(c) for c in COLUNAS]
    linhas = lista.linhas()
    ws = T.larguras(cab, linhas)
    if linhas:
        for t in (I.t(NOTA_EIXO if eixo else NOTA), lista.rodape_aux()):   # rodapé: texto na largura da tabela
            linhas += T.quebrar(t, sum(ws) - 2 * T.PAD) if t else []
    ed = est["vistas"]
    nome = est["carimbo"].get("titulo") or str(getattr(m, "titulo", "") or nome_conjunto or "")
    regs_l, pre, tabs = FL.registros(est), {}, (linhas, ws, CO.tabela(m, lista))
    if not est["folhas"] and est["opcoes"].get("unica", UN.AUTOMATICA):    # folha única quando tudo cabe
        f1, cont = _montar(FL.PADRAO_UNICA[0], est, geos, lista, m, tabs, nome)
        if f1.extras.get("cabe"):
            regs_l, pre["f1"] = [dict(f) for f in FL.PADRAO_UNICA], (f1, cont)
    folhas = []
    pfx = FL.prefixos(regs_l)
    for r in regs_l:
        fo, cont = pre.get(str(r["id"])) or _montar(r, est, geos, lista, m, tabs, nome)
        for v in fo.vistas if pfx.get(fo.id) else ():  # 2ª folha do mesmo tipo: vistas com ids próprios
            v.id, v.pai = pfx[fo.id] + v.id, (pfx[fo.id] + v.pai if v.pai else None)
        folhas += [fo] + cont
        _vistas_usuario(est, fo, geos, ed, fo.escala)
    regs = {str(r["id"]): r for r in regs_l}
    cores = GE.cores_barras(m) if (est.get("opcoes") or {}).get("cores") else None
    for k, fo in enumerate(folhas):
        fo.numero = k + 1
        fo.nome = FL.nome(regs.get(fo.id, {}), fo.numero)
        fo.titulo = FL.titulo(regs.get(fo.id, {}), fo.tipo)
        _editar_vistas(fo, ed)
        fo.notas = [n for n in est["notas"] if str(n.get("folha")) in (fo.id, str(fo.numero))]
        AM.vistas(fo, est, m)                        # vistas de detalhe das chamadas ligadas (fora das notas)
        folhas[k + 1:k + 1] = LG.seguintes(m, fo, folhas, est, geos, lista)   # "Detalhes", "Detalhes de ligação"
        CT.vistas(fo, est, geos.g3d)                 # vistas em corte das linhas de corte
        _ocultas(fo, est, geos)
        if cores and fo.tipo == "geral":
            fo.extras["paleta"] = GE.paleta(m)
        auto = {pfx.get(fo.id, "") + i for i in ("iso", "frontal", "superior", "lateral") + UN.IDS + GE.IDS}
        for v in fo.vistas:
            v.cores = cores
            b = FL.base(v.id) if v.id in auto else None
            if getattr(v, "anotar", None) or (getattr(v, "circulo", None) and not v.geo.secoes):    # detalhe
                from nucleo.detalhe import detalhe_auto as DT
                _cotas(m, v, est, (getattr(v, "anotar", None) or DT.anotar)(m, v, lista))
            if b in ("iso", "u:iso"):
                _baloes(v, lista, est)
                continue
            if b in ("frontal", "superior", "lateral"):
                _cotas(m, v, est)
            elif b in UN.ORTO:
                _cotas(m, v, est, UN.cotas(m, v))
            elif b in GE.IDS:
                _cotas(m, v, est, GE.anotar(m, v, lista, est, fo.extras.get("rotulos") or {}))
            _baloes_usuario(v, lista, est)          # também nas ortogonais automáticas (Autobalão na folha 2)
        fo.assinatura = assinatura
        e1 = fo.escala or next((v.escala for v in fo.vistas if v.nome != "iso"),       # a das ortogonais
                               fo.vistas[0].escala if fo.vistas else None)
        e1 = "INDICADA" if not fo.escala and len({round(v.escala, 6) for v in fo.vistas}) > 1 else e1
        fo.extras["_e1"] = e1
    for fo in folhas:                                # depois do laço: a folha de detalhes pode ter entrado
        fo.campos = _campos(m, est, pref, lista, fo.numero, len(folhas), fo.extras.pop("_e1", None))
    CU.aplicar(m, folhas, est)
    return Desenho(folhas, lista, cab, linhas, ws, est, padrao=None if est["folhas"] else regs_l)


def _ocultas(fo, est, geos):
    """Linhas ocultas das vistas ortogonais (nucleo/detalhe/ocultas), com cache junto das projeções."""
    from nucleo.detalhe import ocultas as OC
    md = OC.modo(est)
    if md == "visiveis":
        return
    ca = geos.extra.setdefault("ocultas", {})
    if len(ca) > 64:                                     # vistas de detalhe/corte arrastadas: não acumula
        ca.clear()
    for v in fo.vistas:
        v.geo = OC.aplicar(v.geo, geos.g3d, md, ca)


def _montar(r, est, geos, lista, m, tabs, nome):
    """Folha de um registro (sem as edições) e as de continuação da lista de corte que ela tiver. tabs = (linhas e
    larguras da lista de detalhamento, lista consolidada)."""
    linhas, ws, ct = tabs
    fmt, esc = FL.formato(est, r), F.ler_escala(r.get("escala"))
    mod = est["modelos"].get(str(r.get("modelo"))) if r.get("modelo") else None
    fo = Folha(0, fmt, r["tipo"], id=str(r["id"]), escala=esc, modelo=mod)
    cont = []
    if r["tipo"] == "conjunto":
        proib = [F.carimbo(fmt, mod)]
        dist, x_tab, rc = _lista_conjunto(F.moldura(fmt, mod), proib[0], linhas, ws, ct)
        fo.blocos = dist[0]
        if rc is not None:
            fo.extras["consolidada"] = (rc, ct)
        fo.vistas.append(_vista_iso(geos["iso"], _area_iso(fmt, x_tab, proib, mod), est["vistas"], nome, esc))
        cont = dist[1:]
    elif r["tipo"] == "unica":
        cont = UN.compor(fo, geos, sum(ws), len(linhas), nome, esc, ct)
    elif r["tipo"] == "vistas":
        fo.vistas = _orto(geos, fmt, [F.carimbo(fmt, mod)], est["vistas"], esc, mod)
    elif r["tipo"] == "geral":
        fo = GE.compor_formato(fo, m, geos, lista, esc, not (r.get("formato") or est.get("formato") or mod))
    return fo, [Folha(0, fmt, "lista", blocos=bl, id=f"{fo.id}.L{k + 1}", modelo=mod)
                for k, bl in enumerate(cont) if bl]
