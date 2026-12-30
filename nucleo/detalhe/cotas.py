"""Cotas características das vistas ortogonais (folha 2): vãos entre eixos, comprimentos totais e elevações (EL).

Eixos = posições dos pilares (barras verticais); sem pilar, os nós apoiados; sem apoio, só as pontas. Na frontal e na
lateral: cadeia horizontal embaixo (vãos) + total, altura total à esquerda e as elevações dos níveis (Z das barras
horizontais e dos apoios) à direita. Na superior: cadeia em X embaixo e em Y à esquerda, com os totais.

Cada cota: {"id", "tipo": "h" | "v" | "el", "a", "b" (coordenadas da vista, mm do modelo: x para h, y para v e el),
"lado": afastamento padrão da borda da vista no papel (mm), "texto"}. O id é estável (vista, tipo e posições
arredondadas): a edição do usuário continua valendo se o modelo mudar e a cota ainda existir."""
from __future__ import annotations

import contextlib
import contextvars

import numpy as np

from nucleo.detalhe.projecao import ponto_vista

TOL = 1.0                 # mm: posições a menos disto são o mesmo eixo / nível
MAX_CADEIA = 16           # mais eixos do que isto: só o total (a cadeia ficaria ilegível)
MAX_NIVEIS = 10
PASSO = 8.0               # mm de papel entre linhas de cota
# Tempo: {barra: (vertical?, horizontal?, z_i, z_j)} durante um folha.gerar (guardado no cache do editor, que é
# trocado quando a geometria muda — folha.chave_modelo): as ~10 passadas por vista viram 1 por barra
_MEMO: contextvars.ContextVar = contextvars.ContextVar("cotas_memo", default=None)


@contextlib.contextmanager
def guardando(memo: dict):
    tok = _MEMO.set(memo)
    try:
        yield memo
    finally:
        _MEMO.reset(tok)


def _classe(m, f) -> tuple:
    b = m.barras[f]
    a, c = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
    d = c - a
    L = float(np.linalg.norm(d))
    return (L > 0 and abs(d[2]) / L > 0.999, L > 0 and abs(d[2]) / L < 0.017, a[2], c[2])


def _classes(m, barras):
    memo = _MEMO.get()
    if memo is None:
        return [(f, _classe(m, f)) for f in barras]
    out = []
    for f in barras:
        k = memo.get(f)
        if k is None:
            k = memo[f] = _classe(m, f)
        out.append((f, k))
    return out


def _agrupar(vals, tol=TOL) -> list[float]:
    out: list[float] = []
    for v in sorted(float(x) for x in vals):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def _verticais(m, barras) -> list:
    return [f for f, k in _classes(m, barras) if k[0]]


def pontos_eixo(m, barras) -> list:
    """Pontos 3D dos eixos: pé dos pilares (barras verticais que chegam num nó apoiado — ou, sem apoio, no nível
    mais baixo); sem pilar, os nós apoiados. Montantes de treliça (verticais soltos no alto) não são eixo."""
    nos = {n for f in barras for n in (m.barras[f]["i"], m.barras[f]["j"])}
    apoiados = {n for n, r in (getattr(m, "restricoes", None) or {}).items() if n in nos and any(r)}
    if not apoiados and nos:
        z0 = min(float(m.juntas[n][2]) for n in nos)
        apoiados = {n for n in nos if float(m.juntas[n][2]) - z0 < TOL}
    vs = [f for f in _verticais(m, barras) if {m.barras[f]["i"], m.barras[f]["j"]} & apoiados]
    if vs:
        return [np.asarray(m.juntas[m.barras[f]["i"]], float) for f in vs]
    return [np.asarray(m.juntas[n], float) for n in apoiados]


def eixos(vals, extensao: float) -> list[float]:
    """Posições dos eixos: as próximas (até 6 % da extensão, ex.: os 4 banzos de um pilar treliçado) viram uma só,
    no meio do grupo."""
    tol = max(TOL, 0.06 * extensao)
    grupos: list[list[float]] = []
    for v in sorted(float(x) for x in vals):
        if grupos and v - grupos[-1][-1] <= tol:
            grupos[-1].append(v)
        else:
            grupos.append([v])
    return [(g[0] + g[-1]) / 2 for g in grupos]


def niveis(m, barras) -> list[float]:
    """Z dos níveis: pontas das barras horizontais e dos apoios (os mais frequentes, até MAX_NIVEIS)."""
    zs = []
    for _f, k in _classes(m, barras):
        if k[1]:
            zs += [k[2], k[3]]
    nos = {n for f in barras for n in (m.barras[f]["i"], m.barras[f]["j"])}
    zs += [float(m.juntas[n][2]) for n, r in (getattr(m, "restricoes", None) or {}).items() if n in nos and any(r)]
    if not zs:
        return []
    zs = np.round(np.asarray(zs) / TOL) * TOL
    vals, cont = np.unique(zs, return_counts=True)
    if len(vals) > MAX_NIVEIS:
        fica = set(np.argsort(-cont, kind="stable")[:MAX_NIVEIS - 2]) | {0, len(vals) - 1}
        vals = vals[sorted(fica)]
    return _agrupar(vals)


def _txt(v: float) -> str:
    return f"{abs(v):.0f}"


def texto_el(z: float) -> str:
    return "EL ±0" if abs(z) < 0.5 else f"EL {z:+.0f}"


def vizinhos(cs: list) -> None:
    """c["viz"] = (comprimento e texto do trecho anterior, do seguinte, índice) de cada trecho da cadeia: o texto que
    não cabe entre as extensões sai para o lado do vizinho que tem lugar (primitivas._meio_texto). Chamar de novo se
    um texto mudar (ex.: "250 (hef)")."""
    for k, c in enumerate(cs):
        p = cs[k - 1] if k else None
        n = cs[k + 1] if k + 1 < len(cs) else None
        c["viz"] = (p["b"] - p["a"] if p else None, n["b"] - n["a"] if n else None, k,
                    p["texto"] if p else "", n["texto"] if n else "")


def _cadeia(vista, tipo, pos, ext, lado0) -> list[dict]:
    """Cadeia de cotas entre os eixos sucessivos + o total na MESMA referência (do 1º ao último eixo: a soma das
    parciais), afastado um PASSO; a dimensão externa (fora a fora, das pontas da geometria) numa cota à parte, mais
    afastada, só quando difere do total entre eixos."""
    pos = eixos(pos, ext[1] - ext[0])
    out = []
    if len(pos) <= MAX_CADEIA and len(pos) >= 2:
        for a, b in zip(pos[:-1], pos[1:]):
            out.append({"id": f"{vista}:{tipo}:{a:.0f}:{b:.0f}", "tipo": tipo, "a": a, "b": b, "lado": lado0,
                        "texto": _txt(b - a)})
    vizinhos(out)
    lado = lado0 + (PASSO if out else 0.0)
    if len(out) > 1:
        a, b = out[0]["a"], out[-1]["b"]
        out.append({"id": f"{vista}:{tipo}T:{a:.0f}:{b:.0f}", "tipo": tipo, "a": a, "b": b, "lado": lado,
                    "texto": _txt(b - a)})
        lado += PASSO
    a, b = float(ext[0]), float(ext[1])
    if b - a > TOL and not (out and abs(out[-1]["a"] - a) < TOL and abs(out[-1]["b"] - b) < TOL):
        out.append({"id": f"{vista}:{tipo}F:{a:.0f}:{b:.0f}", "tipo": tipo, "a": a, "b": b, "lado": lado,
                    "texto": _txt(b - a), "fora": True})
    return out


def cotas_vista(m, vg, barras=None) -> list[dict]:
    """Cotas automáticas de uma vista ortogonal (VistaGeo de projecao). Isométrica: nenhuma."""
    nome = vg.nome
    if nome == "iso" or not len(vg.barras):
        return []
    barras = vg.barras if barras is None else barras
    ex = vg.eixos.reshape(-1, 2)
    xmin, ymin = ex.min(axis=0)
    xmax, ymax = ex.max(axis=0)
    from nucleo.detalhe import quebra as Q
    qs = getattr(vg, "quebras", None) or []
    pts = [ponto_vista(nome, Q.mapear(qs, p) if qs else p) for p in pontos_eixo(m, barras)]
    out = _cadeia(nome, "h", [p[0] for p in pts], (xmin, xmax), PASSO)
    if nome == "superior":
        out += _cadeia(nome, "v", [p[1] for p in pts], (ymin, ymax), PASSO)
        return ancorar(_reais(out, qs, nome), ex)
    if ymax - ymin > TOL:
        out.append({"id": f"{nome}:vT:{ymin:.0f}:{ymax:.0f}", "tipo": "v", "a": float(ymin), "b": float(ymax),
                    "lado": PASSO, "texto": _txt(ymax - ymin)})
    for z in niveis(m, barras):
        out.append({"id": f"{nome}:el:{z:.0f}", "tipo": "el", "a": float(z), "b": float(z), "lado": PASSO,
                    "texto": texto_el(z)})
    return ancorar(_reais(out, qs, nome), ex)


def ancorar(cs: list, pts) -> list:
    """Ponto medido de cada cota h/v ("pa", "pb": coordenada perpendicular, mm do modelo): o ponto da geometria
    mais perto da linha de cota naquela posição (o mais baixo para h, o mais à esquerda para v) — a linha de
    extensão sai dele (NBR 10126: folga pequena a partir da peça), não da borda da vista."""
    P = np.asarray(pts, float).reshape(-1, 2)
    if not len(P):
        return cs
    tol = max(TOL, 0.01 * float(np.ptp(P, axis=0).max()))
    for c in cs:
        if c["tipo"] not in ("h", "v"):
            continue
        k, o = (0, 1) if c["tipo"] == "h" else (1, 0)
        for ch in ("a", "b"):
            d = np.abs(P[:, k] - float(c[ch]))
            c["p" + ch] = float(P[d <= max(tol, float(d.min()) + 1e-9), o].min())
    return cs


def _reais(cs: list, qs: list, nome: str) -> list:
    """Cotas que atravessam uma interrupção (nucleo/detalhe/quebra) com a medida real."""
    from nucleo.detalhe import quebra as Q
    for c in cs if qs else ():
        d = Q.desfazer(qs, nome, c["tipo"], c["a"], c["b"])
        if d:
            c["texto"] = _txt(abs(c["b"] - c["a"]) + d)
    return cs


def acima(v, cs: list, nos, g) -> None:
    """Cadeia horizontal de nós no alto do detalhe (balanço do banzo além do pilar, detalhes J/K): a cota fica
    ACIMA, junto da peça de cima, em vez de uma extensão que desce o detalhe inteiro (rodada 8)."""
    hs = [c for c in cs if c["tipo"] == "h"]
    if not hs or not len(g):
        return
    a, b = min(c["a"] for c in hs), max(c["b"] for c in hs)
    tol = 0.02 * max(b - a, 1.0)
    gl = g[(g[:, 0] >= a - tol) & (g[:, 0] <= b + tol)]
    ny = float(np.mean([p[1] for p in nos]))
    if not len(gl) or float(gl[:, 1].max()) - ny > 0.5 * (ny - float(gl[:, 1].min())):
        return
    for c in hs:
        c["acima"], c["base"] = True, float((gl[:, 1].max() - v.cy) / v.escala)
        for ch in ("a", "b"):
            P = gl[np.abs(gl[:, 0] - c[ch]) <= tol]
            c["p" + ch] = float(P[:, 1].max()) if len(P) else float(gl[:, 1].max())
