"""Tipos de treliça do detalhamento (nucleo/detalhe/trelicas): treliças IGUAIS = mesmo tipo, mesmo com comprimentos
diferentes — mesmos perfis por função (banzo sup./inf., montante, diagonal), mesma altura entre eixos, mesmo painel e
mesmo padrão de diagonais (vão horizontal de cada diagonal, alternadas ou não, com/sem montantes). Cada tipo tem uma
marca (T1, T2…, o mais repetido primeiro) e UM detalhe, desenhado com a menor treliça representativa (pelo menos
MIN_PAINEIS painéis); os comprimentos vão numa tabela ao lado (marca, local, painéis, comprimento, quantidade). Na
vista mãe, cada treliça leva um retângulo com a marca e a letra do detalhe ("T1 (DET. C)").

Chamada de detalhe que o usuário desenha sobre uma treliça (a maioria das barras do círculo é de treliça) aponta
para o detalhe da treliça inteira (a letra dela) em vez de virar um recorte."""
from __future__ import annotations

import numpy as np

from nucleo import idioma as I

TOL = 1.0
MIN_PAINEIS = 4
FRACAO_CHAMADA = 0.6            # fração das barras do círculo que precisa ser de treliça
H_TAB = 2.2                     # mm: texto da tabela de comprimentos
LIN_TAB = 4.5                   # mm: altura de cada linha
PAD_CEL = 1.2
COLUNAS = ("MARCA", "LOCAL", "PAINÉIS", "COMPRIMENTO", "QTD.")
TIPOS = ("dtab", "dmarca")
H_MARCA = 2.2


def _x(m, n, k) -> float:
    return float(m.juntas[n][k])


def painel(m, t) -> float:
    """Painel mais comum (mm) entre os nós da alma ao longo do banzo."""
    xs = sorted({round(_x(m, n, t.eixo)) for f in t.mont + t.diag for n in (m.barras[f]["i"], m.barras[f]["j"])})
    gaps = [b - a for a, b in zip(xs, xs[1:]) if b - a > TOL]
    if not gaps:
        return float(round(t.a1 - t.a0))
    vals, cnt = np.unique(np.round(gaps), return_counts=True)
    return float(vals[int(np.argmax(cnt))])


def assinatura(m, t) -> tuple:
    """O que faz duas treliças serem do mesmo tipo (o comprimento não entra)."""
    secs = tuple(tuple(sorted({str(m.barras[f].get("secao")) for f in fs})) for fs in (t.sup, t.inf, t.mont, t.diag))
    ds = []
    for f in t.diag:
        b = m.barras[f]
        dx = _x(m, b["j"], t.eixo) - _x(m, b["i"], t.eixo)
        dz = _x(m, b["j"], 2) - _x(m, b["i"], 2)
        ds.append((min(_x(m, b["i"], t.eixo), _x(m, b["j"], t.eixo)), round(abs(dx)), 1 if dx * dz > 0 else -1))
    ds.sort()
    alternada = all(a[2] != b[2] for a, b in zip(ds, ds[1:]))
    return (round(t.z2 - t.z1), secs, painel(m, t), tuple(sorted({d[1] for d in ds})), alternada, bool(t.mont))


def comprimento(t) -> float:
    return float(round(t.a1 - t.a0))


def representante(m, grupo: list) -> list:
    """O grupo com a treliça desenhada primeiro: a mais curta com pelo menos MIN_PAINEIS painéis (senão a mais
    comprida), as outras na ordem do comprimento."""
    p = painel(m, grupo[0])
    ok = [t for t in grupo if comprimento(t) >= MIN_PAINEIS * p - TOL]
    rep = min(ok, key=comprimento) if ok else max(grupo, key=comprimento)
    return [rep] + sorted((t for t in grupo if t is not rep), key=comprimento)


def agrupar(m, ts: list) -> list[list]:
    """Treliças agrupadas por tipo (mais repetidas primeiro), cada grupo com o representante na frente."""
    por: dict = {}
    for t in ts:
        por.setdefault(assinatura(m, t), []).append(t)
    return [representante(m, g) for g in sorted(por.values(), key=lambda g: -len(g))]


def _local(m, t, rot: dict) -> str:
    """Onde fica a treliça, pelos eixos e níveis da prancha geral, por extenso (29/dez, coordenador: "Eixo 1, B–C-500"
    e "A+500–B" ilegíveis): "Eixo B, de 1 até 2, EL +7,70"; fora de eixo, a distância ao eixo mais perto: "Eixo 1,
    de B até 500 antes de C", "500 depois do eixo 1, de A até B" (antes/depois no sentido crescente dos eixos)."""
    from nucleo.detalhe.eixos import texto_m
    k = t.eixo
    b = m.barras[t.sup[0]]
    cte = _x(m, b["i"], 1 - k)
    ax_p, ax_l = ("y", "x") if k == 0 else ("x", "y")
    n, d = eixo_perto(rot.get(ax_p), cte)
    pl = I.t("{} depois do eixo {}" if d > 0 else "{} antes do eixo {}").format(f"{abs(d):.0f}", n) if d \
        else f"{I.t('Eixo')} {n}"
    z = float(m.juntas[b["i"]][2])
    return I.t("{}, de {} até {}, EL {}").format(pl, nome_eixo(rot.get(ax_l), t.a0),
                                                  nome_eixo(rot.get(ax_l), t.a1), texto_m(z))


def eixo_perto(lista, v: float) -> tuple:
    """(nome do eixo mais perto, afastamento em mm: 0 = no eixo; None = sem eixos e o nome é a coordenada)."""
    if not lista:
        return f"{v:.0f}", None
    x, n = min(lista, key=lambda xn: abs(xn[0] - v))
    return n, (0.0 if abs(x - v) <= 2 * TOL else v - x)


def nome_eixo(lista, v: float) -> str:
    """Posição por extenso: "B" no eixo; fora dele "500 depois de B" / "500 antes de C"; sem eixos, a coordenada."""
    n, d = eixo_perto(lista, v)
    if not d:
        return n
    return I.t("{} depois de {}" if d > 0 else "{} antes de {}").format(f"{abs(d):.0f}", n)


def linhas_tabela(m, grupo: list, marca: str) -> list[tuple]:
    """(marca, locais, painéis, comprimento, qtd.) por comprimento."""
    from nucleo.detalhe import eixos as EX
    rot = EX.rotulos(m, list(m.barras))
    p = painel(m, grupo[0])
    por: dict = {}
    for t in grupo:
        por.setdefault(comprimento(t), []).append(t)
    out = []
    for L, ts in sorted(por.items()):
        n = L / p if p > 0 else 0.0
        pn = f"{round(n)} × {p:.0f}" if p > 0 and abs(n - round(n)) < 1e-3 else "-"
        locais = sorted({_local(m, t, rot) for t in ts})
        out.append((marca, "\n".join(locais), pn, f"{L:.0f}", str(len(ts))))
    return out


def larguras(cab, linhas) -> list[float]:
    from nucleo.detalhe.largura import largura
    return [max(largura(t, H_TAB) for s in [c] + [str(r[k]) for r in linhas] for t in s.split("\n")) + 2 * PAD_CEL
            for k, c in enumerate(cab)]


def _alturas(linhas) -> list[int]:
    """Nº de linhas de texto de cada linha da tabela (célula LOCAL com um local por linha)."""
    return [max(str(s).count("\n") + 1 for s in r) for r in linhas]


def anot_tabela(vid: str, x: float, y: float, linhas: list) -> dict:
    """Tabela de comprimentos (canto superior esquerdo em x, y no papel, relativo ao centro da vista)."""
    cab = [I.t(c) for c in COLUNAS]
    return {"id": f"{vid}:tab", "tipo": "dtab", "pos": (x, y), "cab": cab, "linhas": [list(r) for r in linhas],
            "texto": "", "lado": 0.0}


def tamanho_tabela(c: dict) -> tuple[float, float]:
    return sum(larguras(c["cab"], c["linhas"])), LIN_TAB * (sum(_alturas(c["linhas"])) + 1)


def prims(c: dict) -> list:
    from nucleo.detalhe.primitivas import FINA, MEDIA
    if c["tipo"] == "dmarca":
        x0, y0, x1, y1 = c["ret"]
        tx, ty = c.get("tpos") or (x0, y1 + 0.8)
        return [("l", x0, y0, x1, y0, FINA), ("l", x1, y0, x1, y1, FINA), ("l", x1, y1, x0, y1, FINA),
                ("l", x0, y1, x0, y0, FINA), ("t", tx, ty, H_MARCA, c["texto"], "eb", 0.0)]
    x, y = c["pos"]
    ws = larguras(c["cab"], c["linhas"])
    hs = [1] + _alturas(c["linhas"])
    ys = np.cumsum([0.0] + [LIN_TAB * h for h in hs])
    W, H = sum(ws), float(ys[-1])
    out = [("l", x, y, x + W, y, MEDIA), ("l", x, y - H, x + W, y - H, MEDIA), ("l", x, y, x, y - H, MEDIA),
           ("l", x + W, y, x + W, y - H, MEDIA)]
    out += [("l", x, y - float(a), x + W, y - float(a), FINA) for a in ys[1:-1]]
    xs = np.cumsum([0.0] + ws)
    out += [("l", x + float(a), y, x + float(a), y - H, FINA) for a in xs[1:-1]]
    for k, r in enumerate([c["cab"]] + c["linhas"]):
        for a, w, s in zip(xs, ws, r):
            ls = str(s).split("\n")
            y0 = y - float(ys[k]) - LIN_TAB * (hs[k] - len(ls)) / 2
            out += [("t", x + float(a) + w / 2, y0 - LIN_TAB * (j + 0.5), H_TAB, t, "cm", 0.0)
                    for j, t in enumerate(ls)]
    return out


def da_chamada(m, mae, c, cache: dict) -> list | None:
    """Barras de treliça do círculo da chamada c na vista mãe, se a maioria das barras dele for de treliça (o
    detalhe vira a treliça inteira); None = recorte comum."""
    from nucleo.detalhe import ampliado as AM, trelicas as TR
    seg = np.asarray(mae.geo.eixos, float).reshape(-1, 2, 2)
    _s, ki = AM._recortar(seg, np.asarray(c["centro"], float), float(c["raio_mod"]))
    L = np.linalg.norm(seg[ki, 1] - seg[ki, 0], axis=1) if len(ki) else np.zeros(0)
    fs = {mae.geo.barras[int(k)] for k, comp in zip(ki, L) if comp > TOL}
    if not fs:
        return None
    if "ts" not in cache:
        cache["ts"] = {f for t in TR.achar(m, list(m.barras)) for f in t.barras}
    dentro = fs & cache["ts"]
    return sorted(dentro) if len(dentro) >= FRACAO_CHAMADA * len(fs) else None


def marcas(m, fo, grupos: list, nomes: list, est) -> None:
    """Retângulo com a marca do tipo e a letra do detalhe em cada treliça das vistas ortogonais da folha fo (onde
    ela aparece em elevação); o texto fica fora do retângulo, no 1º canto que não cai sobre outra marca."""
    from nucleo.detalhe import folha as FO, folhas as FL
    for v in fo.vistas:
        if v.nome not in ("frontal", "lateral") or getattr(v, "circulo", None) or \
                FL.base(v.id).startswith(("d:", "s:", "lig:", "tre:", "base:")):
            continue
        out = _retangulos(m, v, grupos, nomes)
        from nucleo.detalhe.detalhe_lugar import segs_geo
        _textos_marcas(out, segs_geo(v))
        if out:
            FO._cotas(m, v, est, out)


def _retangulos(m, v, grupos, nomes) -> list[dict]:
    from nucleo.detalhe import projecao as P
    out, vistos = [], set()
    for g, (marca, letra) in zip(grupos, nomes):
        for t in g:
            pts = np.array([P.ponto_vista(v.nome, m.juntas[n]) for f in t.barras
                            for n in (m.barras[f]["i"], m.barras[f]["j"])], float)
            lo, hi = pts.min(axis=0), pts.max(axis=0)
            ch = (round(lo[0]), round(lo[1]), round(hi[0]), round(hi[1]))
            if hi[0] - lo[0] < TOL or hi[1] - lo[1] < TOL or ch in vistos:
                continue                                   # de topo nesta vista, ou atrás de outra igual
            vistos.add(ch)
            (x0, y0), (x1, y1) = v.local(*lo), v.local(*hi)
            out.append({"id": f"{v.id}:tre:{len(out)}", "tipo": "dmarca", "lado": 0.0,
                        "ret": (x0 - 1.0, y0 - 1.0, x1 + 1.0, y1 + 1.0),
                        "texto": f"{marca} ({I.t('DET.')} {letra})"})
    return out


def _textos_marcas(out: list, S=None) -> None:
    """Lugar do texto de cada marca ("tpos", canto inferior esquerdo): acima/abaixo do retângulo, ao longo dele, no
    lugar que não cai sobre outra marca nem sobre as linhas da vista (S, papel; 29/dez: "T1 (DET. B)" cruzava a
    mão francesa e o pilar)."""
    from nucleo.detalhe import formatos as F
    from nucleo.detalhe.detalhe_lugar import ret_segs
    from nucleo.detalhe.largura import largura
    S = np.zeros((0, 2, 2)) if S is None else np.asarray(S, float).reshape(-1, 2, 2)
    rets = [F.Ret(c["ret"][0], c["ret"][1], c["ret"][2] - c["ret"][0], c["ret"][3] - c["ret"][1]) for c in out]
    feitos: list = []
    for c, r in zip(out, rets):
        w, h = largura(c["texto"], H_MARCA), H_MARCA
        xs = [r.x + (r.w - w) * f for f in (0.0, 0.5, 1.0, 0.25, 0.75)]
        cands = [(x, y) for y in (r.y2 + 0.8, r.y - 0.8 - h) for x in xs]

        def custo(q):
            b = F.Ret(q[0], q[1], w, h)
            return (sum(1 for o in feitos if b.cruza(o, 0.3)) * 10 + sum(1 for o in rets if o is not r and b.cruza(o))
                    + 3 * ret_segs(F.Ret(q[0] - 0.3, q[1] - 0.3, w + 0.6, h + 0.6), S))
        q = min(cands, key=custo)
        c["tpos"] = q
        feitos.append(F.Ret(q[0], q[1], w, h))
