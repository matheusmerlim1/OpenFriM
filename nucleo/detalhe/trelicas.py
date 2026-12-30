"""Detalhes de treliça (folha "Detalhes de treliça"): a ELEVAÇÃO DA TRELIÇA INTEIRA, de ponta a ponta, no plano dela.

Treliça = dois níveis de banzo horizontais num plano vertical ligados por barras de alma (montantes e diagonais que
não são pilar), contínuas ao longo do eixo. Treliças iguais (mesmo vão, altura, posição dos nós e seções; espelhada =
igual) viram um detalhe só, "DETALHE K — TRELIÇA TÍPICA T1 — n TRELIÇAS" — também com comprimentos diferentes
(nucleo/detalhe/trelicas_tipo: tipo, marca, tabela de comprimentos, marca na vista mãe). Em cada detalhe:
- um rótulo por FUNÇÃO com o perfil ('U 4" x 1/8" — BANZO SUPERIOR', MONTANTE, DIAGONAL, BANZO INFERIOR), à direita,
  com a seta na peça e as chamadas sem se cruzar (nucleo/detalhe/detalhe_lugar);
- cotas: painéis em cadeia ("n × p" quando iguais, com as sobras nas pontas) e o comprimento total embaixo, a altura
  entre eixos dos banzos à esquerda (texto "… (EIXOS)") — todas com extensões saindo da peça;
- o ângulo da diagonal típica e um símbolo de solda "TÍP." numa junta representativa.
Ligado com os Detalhes de ligação (est["opcoes"]["ligacoes"]); as vistas são editáveis como as outras."""
from __future__ import annotations

import string
from dataclasses import dataclass, field

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import formatos as F

TOL = 1.0
MIN_ALMA = 3
PAD_TRE = (30.0, 70.0, 34.0, 14.0)      # (esq: cota da altura, dir: rótulos, baixo: cadeia + total + título, cima)
X_ROT = 10.0                            # mm: coluna dos rótulos além da ponta direita da treliça
FUNCOES = ("BANZO SUPERIOR", "MONTANTE", "DIAGONAL", "BANZO INFERIOR")


@dataclass
class Trelica:
    eixo: int                                  # 0: banzos ao longo de X; 1: ao longo de Y
    z1: float
    z2: float
    sup: list = field(default_factory=list)
    inf: list = field(default_factory=list)
    mont: list = field(default_factory=list)
    diag: list = field(default_factory=list)
    a0: float = 0.0
    a1: float = 0.0

    @property
    def barras(self) -> list:
        return self.sup + self.inf + self.mont + self.diag


def _p(m, n) -> np.ndarray:
    return np.asarray(m.juntas[n], float)


def achar(m, barras) -> list[Trelica]:
    """Treliças planas verticais entre as barras."""
    from nucleo.detalhe import cotas as C
    pes = {(round(float(p[0])), round(float(p[1]))) for p in C.pontos_eixo(m, barras)}
    hz, alma = {}, {}
    for f in barras:
        b = m.barras.get(f)
        if not b:
            continue
        a, c = _p(m, b["i"]), _p(m, b["j"])
        d = c - a
        if abs(d[2]) < TOL and max(abs(d[0]), abs(d[1])) > TOL and min(abs(d[0]), abs(d[1])) < TOL:
            k = 0 if abs(d[0]) > abs(d[1]) else 1
            hz.setdefault((k, round(float(a[1 - k])), round(float(a[2]))), []).append(f)
        elif abs(d[2]) > TOL:
            for k in (0, 1):                     # no plano vertical de um eixo (e não pilar)
                if abs(d[1 - k]) < TOL and not ({(round(float(a[0])), round(float(a[1]))),
                                                  (round(float(c[0])), round(float(c[1])))} & pes):
                    zs = (round(float(min(a[2], c[2]))), round(float(max(a[2], c[2]))))
                    alma.setdefault((k, round(float(a[1 - k]))) + zs, []).append(f)
    out = []
    for (k, cte, z1, z2), fs in alma.items():
        bi, bs = hz.get((k, cte, z1), []), hz.get((k, cte, z2), [])
        if not bi or not bs:
            continue
        out += _componentes(m, k, z1, z2, fs, bi, bs)
    return out


def _componentes(m, k, z1, z2, fs, bi, bs) -> list[Trelica]:
    """Separa as almas do mesmo plano/par de níveis em treliças contínuas ao longo do eixo."""
    def faixa(f):
        b = m.barras[f]
        xs = (float(_p(m, b["i"])[k]), float(_p(m, b["j"])[k]))
        return min(xs), max(xs)
    almas = sorted(fs, key=lambda f: faixa(f)[0])
    grupos: list = []
    for f in almas:
        lo, hi = faixa(f)
        if grupos and lo <= grupos[-1][2] + TOL + _painel(m, k, grupos[-1][0]):
            grupos[-1][0].append(f)
            grupos[-1][2] = max(grupos[-1][2], hi)
        else:
            grupos.append([[f], lo, hi])
    out = []
    for ws, lo, hi in grupos:
        if len(ws) < MIN_ALMA:
            continue
        sup = [f for f in bs if lo - TOL <= faixa(f)[0] and faixa(f)[1] <= hi + TOL]
        inf = [f for f in bi if lo - TOL <= faixa(f)[0] and faixa(f)[1] <= hi + TOL]
        mont = [f for f in ws if abs(faixa(f)[1] - faixa(f)[0]) < TOL]
        diag = [f for f in ws if f not in mont]
        if sup and inf and diag and (hi - lo) >= (z2 - z1):
            a = [x for f in sup + inf for x in faixa(f)]
            out.append(Trelica(k, float(z1), float(z2), sup, inf, mont, diag, min(a), max(a)))
    return out


def _painel(m, k, ws) -> float:
    b = m.barras[ws[-1]]
    return abs(float(_p(m, b["i"])[k] - _p(m, b["j"])[k])) + 1.0


def tipos(m, barras) -> list[list[Trelica]]:
    """Treliças agrupadas por tipo (mais repetidas primeiro; a desenhada na frente) — nucleo/detalhe/trelicas_tipo."""
    from nucleo.detalhe import trelicas_tipo as TT
    return TT.agrupar(m, achar(m, barras))


def titulo(letra: str, n: int, marca: str = "") -> str:
    mc = f" {marca}" if marca else ""
    if n > 1:
        return f"{I.t('DETALHE')} {letra} — {I.t('TRELIÇA TÍPICA')}{mc} — {n} {I.t('TRELIÇAS')}"
    return f"{I.t('DETALHE')} {letra} — {I.t('TRELIÇA')}{mc}"


def letras(est, n: int) -> list[str]:
    usadas = {str(c.get("numero")) for c in est.get("chamadas") or ()}
    return [c for c in string.ascii_uppercase[2:] + string.ascii_uppercase[:2] if c not in usadas][:n]


def _escala(L: float, H: float, mol: F.Ret, dir_: float = PAD_TRE[1]) -> float:
    w = mol.w - PAD_TRE[0] - dir_ - 20.0
    h = 0.45 * mol.h
    return float(next((e for e in F.ESCALAS if L / e <= w and H / e <= h), F.ESCALAS[-1]))


def nomes(est, ts: list, fixas=()) -> list[tuple[str, str]]:
    """(marca, letra do detalhe) de cada tipo: a letra da chamada do usuário desenhada sobre a treliça (fixas =
    [(id, letra, barras)]), senão a próxima livre."""
    livres = iter(letras(est, len(ts)))
    out = []
    for k, g in enumerate(ts):
        bs = {f for t in g for f in t.barras}
        fixa = next((str(le) for _i, le, fs in fixas if bs & set(fs)), None)
        out.append((f"T{k + 1}", fixa or next(livres, "?")))
    return out


def _por_funcao(m, t, nome) -> list[tuple[str, int]]:
    """(função, barra) do rótulo de cada função: a barra mais à direita na vista."""
    from nucleo.detalhe import projecao as P
    out = []
    for funcao, fs in zip(FUNCOES, (t.sup, t.mont, t.diag, t.inf)):
        if fs:
            out.append((funcao, max(fs, key=lambda f: max(P.ponto_vista(nome, m.juntas[m.barras[f][k]])[0]
                                                          for k in ("i", "j")))))
    return out


def _largura_rotulos(m, t, nome, lista) -> float:
    """Espaço (mm) à direita da treliça que os rótulos ocupam de fato (largura real do texto)."""
    from nucleo.detalhe import chamadas as CH
    from nucleo.detalhe.largura import largura
    if lista is None:
        return PAD_TRE[1]
    ws = [largura(_rotulo(lista, f, fn), CH.H_TXT) for fn, f in _por_funcao(m, t, nome)]
    return max(ws + [0.0]) + X_ROT + CH.OMBRO + 1.0 + 4.0


def vistas(m, g3d, est, mol: F.Ret, fixas=(), lista=None) -> list:
    """Vistas (folha.Vista sem lugar ainda) de cada tipo de treliça, com a anotação própria (v.anotar)."""
    from nucleo.detalhe import aparar as AP, projecao as P, trelicas_tipo as TT
    from nucleo.detalhe.folha import Vista
    ts = tipos(m, list(g3d.barras))
    out = []
    for k, (grupo, (marca, letra)) in enumerate(zip(ts, nomes(est, ts, fixas))):
        t = grupo[0]
        nome = "frontal" if t.eixo == 0 else "lateral"
        g_t = P.parte(m, g3d, t.barras)
        geo = AP.aparar(P.projetar(g_t, nome), g_t)
        x0, y0, x1, y1 = geo.caixa
        tab = TT.anot_tabela(f"tre:{k + 1}", 0.0, 0.0, TT.linhas_tabela(m, grupo, marca)) \
            if len(grupo) > 1 else None                    # treliça única: o comprimento já está na cota
        dir_ = _largura_rotulos(m, t, nome, lista) + (TT.tamanho_tabela(tab)[0] + 6.0 if tab else 0.0)
        v = Vista(nome, titulo(letra, len(grupo), marca), geo, _escala(x1 - x0, y1 - y0, mol, dir_), (0.0, 0.0),
                  (x0 + x1) / 2, (y0 + y1) / 2, id=f"tre:{k + 1}")
        v.trelica, v.grupo, v.marca, v.letra, v.tabela = t, grupo, marca, letra, tab
        v.pad = (PAD_TRE[0], dir_, PAD_TRE[2], PAD_TRE[3])
        v.anotar = anotar
        out.append(v)
    return out


def caixa(v) -> F.Ret:
    hw, hh = v.meia
    pe, pd, pb, pc = getattr(v, "pad", None) or PAD_TRE
    return F.Ret(v.centro[0] - hw - pe, v.centro[1] - hh - pb, 2 * hw + pe + pd, 2 * hh + pb + pc)


def vistas_desenho(fo, m, g3d, est, lista=None) -> list:
    """Vistas dos detalhes de treliça do desenho (as não apagadas), com a marca T1/T2 na vista mãe fo; o lugar e a
    escala final saem do empacotamento das folhas de detalhe (nucleo/detalhe/empacotar)."""
    from nucleo.detalhe import trelicas_tipo as TT
    r = F.moldura(fo.formato, fo.modelo)
    ed = est.get("vistas") or {}
    todas = vistas(m, g3d, est, r, fo.extras.get("tre_chamadas") or (), lista)
    TT.marcas(m, fo, [v.grupo for v in todas], [(v.marca, v.letra) for v in todas], est)
    return [v for v in todas if not (ed.get(v.id) or {}).get("apagada")]


def _rotulo(lista, f, funcao) -> str:
    num = lista.por_barra.get(f)
    perfil = lista.itens[num - 1].titulo if num else ""
    perfil = perfil[len("Perfil "):] if perfil.startswith("Perfil ") else perfil
    return f"{perfil} — {I.t(funcao)}" if perfil else I.t(funcao)


def anotar(m, v, lista) -> list[dict]:
    """Rótulos por função, cotas, ângulo da diagonal típica e solda TÍP. do detalhe de treliça."""
    from nucleo.detalhe import cotas as C, detalhe_lugar as DL, ocupacao as OC, projecao as P
    from nucleo.detalhe.primitivas import prims_cota
    t = v.trelica

    def pv(n):
        return P.ponto_vista(v.nome, m.juntas[n])
    nos_inf = sorted({pv(n)[0] for f in t.inf for n in (m.barras[f]["i"], m.barras[f]["j"])})
    yi, ys = pv(m.barras[t.inf[0]]["i"])[1], pv(m.barras[t.sup[0]]["i"])[1]
    almas = sorted({pv(n)[0] for f in t.mont + t.diag for n in (m.barras[f]["i"], m.barras[f]["j"])
                    if abs(pv(n)[1] - yi) < TOL})
    pos = sorted(set([nos_inf[0]] + almas + [nos_inf[-1]]))
    cs = _cadeia(v, pos)
    varia = len({round(x.a1 - x.a0) for x in getattr(v, "grupo", None) or [t]}) > 1
    total = I.t("L (VER TABELA)") if varia else f"{pos[-1] - pos[0]:.0f}"
    if varia:                                         # comprimentos diferentes: o nº de painéis é "n"
        g = max(cs, key=lambda c: int(c["texto"].split(" × ")[0]) if " × " in c["texto"] else 1)
        if " × " in g["texto"]:
            g["texto"] = "n × " + g["texto"].split(" × ")[1]
    if len(cs) == 1:                                  # painéis todos iguais: "n × p = total" numa cota só
        if cs[0]["texto"] != total:                   # um painel só: a cota já é o total ("1881 = 1881")
            cs[0]["texto"] += f" = {total}"
    else:
        for c in cs:                                  # "4 × 250 = 1000" como "16 × 250 = 4000" (29/dez)
            if " × " in c["texto"] and not c["texto"].startswith("n "):
                c["texto"] += f" = {c['b'] - c['a']:.0f}"
        cs.append({"id": f"{v.id}:tT", "tipo": "h", "a": pos[0], "b": pos[-1], "lado": 16.0, "texto": total})
    cs.append({"id": f"{v.id}:tH", "tipo": "v", "a": yi, "b": ys, "lado": 8.0,
               "texto": f"{abs(ys - yi):.0f} ({I.t('EIXOS')})"})
    C.ancorar(cs, np.asarray(v.geo.eixos, float).reshape(-1, 2))
    hw, hh = v.meia
    ocup = [OC.caixa([p for p in prims_cota(c, hw, hh, v.escala, v.cx, v.cy) if p[0] == "t"]) for c in cs]
    ocup = [r for r in ocup if r is not None]
    S = DL.segs_geo(v)
    chamadas: list = []
    rots = []
    fs = dict(zip(FUNCOES, (t.sup, t.mont, t.diag, t.inf)))
    for funcao, f in _por_funcao(m, t, v.nome):
        q = v.local(*np.mean([pv(m.barras[f]["i"]), pv(m.barras[f]["j"])], axis=0))
        rots.append({"id": f"{v.id}:rot:{funcao}", "tipo": "drot", "texto": _rotulo(lista, f, funcao),
                     "ponta": q, "barra": f, "lado": 0.0,     # outras peças da função (chamada_livrar, basket C)
                     "outras": [g for g in fs[funcao] if g != f and g in v.geo.barras]})
    ang, sol, dirs = _diagonal(m, v, t, pv)
    DL.angulos(ang, S, ocup)                          # antes dos rótulos: a chamada não passa no texto (basket C)
    DL.rotulos(v, rots, ocup, chamadas, x=hw + X_ROT, juntas=[c["ponta"] for c in sol])
    DL.soldas(sol, dirs, S, ocup, chamadas)
    from nucleo.detalhe.detalhe_rota import aparar_setas
    aparar_setas(v, sol)
    from nucleo.detalhe import arco_livre as AL
    AL.marcar(v, ang)                                 # o livrar também evita o arco e o texto do ângulo
    DL.recruzar(v, rots, sol)
    return cs + ang + sol + rots + _tabela(v, rots, hh)


def _tabela(v, rots, hh) -> list[dict]:
    """Tabela de comprimentos do tipo à direita dos rótulos, do alto da treliça para baixo."""
    from nucleo.detalhe import detalhe_auto as DT, ocupacao as OC
    tab = getattr(v, "tabela", None)
    if not tab:
        return []
    x = max([OC.caixa(DT.prims(c)).x2 for c in rots] + [v.meia[0] + X_ROT]) + 6.0
    y = max([c["pos"][1] + 4.0 for c in rots] + [hh])
    return [dict(tab, pos=(x, y))]


def _cadeia(v, pos) -> list[dict]:
    """Painéis em cadeia; trechos iguais seguidos viram "n × p"."""
    grupos: list = []
    for a, b in zip(pos[:-1], pos[1:]):
        if grupos and abs((b - a) - grupos[-1][3]) <= TOL:
            grupos[-1][1], grupos[-1][2] = b, grupos[-1][2] + 1
        else:
            grupos.append([a, b, 1, b - a])
    return [{"id": f"{v.id}:tp:{a:.0f}:{b:.0f}", "tipo": "h", "a": a, "b": b, "lado": 8.0,
             "texto": f"{n} × {p:.0f}" if n > 1 else f"{p:.0f}"} for a, b, n, p in grupos]


def _diagonal(m, v, t, pv):
    """Ângulo da diagonal típica (o mais comum) com o banzo, no nó de baixo, e a solda TÍP. no nó de cima."""
    from nucleo.detalhe.detalhe_auto import _perna
    angs = {}
    for f in t.diag:
        b = m.barras[f]
        a, c = sorted((np.asarray(pv(b["i"])), np.asarray(pv(b["j"]))), key=lambda p: p[1])
        d = c - a
        ang = round(float(np.degrees(np.arctan2(abs(d[1]), abs(d[0])))), 1)
        angs.setdefault(ang, []).append((f, a, c))
    if not angs:
        return [], [], {}
    ang, lst = max(angs.items(), key=lambda kv: (len(kv[1]), kv[0]))
    f, a, c = lst[len(lst) // 2]
    o, top = np.array(v.local(*a)), np.array(v.local(*c))
    d = (top - o) / np.hypot(*(top - o))
    r = np.array([1.0 if d[0] >= 0 else -1.0, 0.0])
    med = f"{ang:.1f}°".replace(".0°", "°").replace(".", I.decimal())
    angulo = {"id": f"{v.id}:ang", "tipo": "dang", "texto": med, "lado": 7.0,
              "pts": [tuple(o), tuple(o + 9.0 * r), tuple(o + 9.0 * d)]}
    s = {"id": f"{v.id}:solda", "tipo": "dsolda", "texto": _perna(m, [f] + t.sup), "contorno": False,
         "ponta": tuple(top), "lado": 0.0, "tip": True}
    dirs = {s["id"]: [(1.0, 0.0), (-1.0, 0.0), (-d[0], -d[1])]}
    return [angulo], [s], dirs
