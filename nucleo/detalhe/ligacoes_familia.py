"""Ligações iguais a menos do ângulo = um detalhe típico só (29/dez, coordenador: os detalhes H, J, D e E do galpão
têm as mesmas peças — perna Ø1.1/2" + horizontal Ø1" + diagonal Ø1" — mudando só o ângulo 52°, 60,4°, 58°, 63,4°).

Critério: mesmas seções, mesma topologia (cada barra colinear, perpendicular ou inclinada em relação à referência) e
UMA diagonal; o ângulo muda; a espelhada é a mesma. A família vira um detalhe "LIGAÇÃO — TÍPICO n LOCAIS" desenhado
com o tipo de mais locais, com o ângulo escrito "α" e uma tabela MARCA | α | INCLINAÇÃO | QTD. (marca = letra do
detalhe + nº: D1, D2…), e a marca de cada variante num nó dela nas elevações da folha de vistas (como as treliças
T1/T2). α = ângulo agudo da diagonal com a peça de referência (a não inclinada mais vertical — a perna do pilar)."""
from __future__ import annotations

import math

import numpy as np

from nucleo import idioma as I

COLUNAS = ("MARCA", "α", "INCLINAÇÃO", "QTD.")
TOL = 2.0
MARCA_R = 1.2               # mm do papel: meio lado do quadrado da marca no nó


def chave(t) -> tuple | None:
    """Seções + topologia do tipo (None se não tem exatamente uma diagonal)."""
    cats, nd = [], 0
    for s, a in t.assinatura:
        c = "0" if a <= TOL else "90" if abs(a - 90.0) <= TOL else "d"
        nd += c == "d"
        cats.append((s, c))
    return tuple(sorted(cats)) if nd == 1 else None


def juntar(ts: list) -> list:
    """Tipos (ligacoes.Tipo, mais locais primeiro) com as famílias juntas no de mais locais: t.variantes =
    [(nó representativo, barras no plano, nós)] quando a família tem 2+ ângulos."""
    out, por = [], {}
    for t in ts:
        k = chave(t)
        var = (t.no, list(t.barras), list(t.nos))
        if k is not None and k in por:
            f = por[k]
            f.variantes.append(var)
            f.nos = f.nos + list(t.nos)
            continue
        t.variantes = [var]
        if k is not None:
            por[k] = t
        out.append(t)
    for t in out:
        if len(t.variantes) < 2:
            t.variantes = []
    return sorted(out, key=lambda t: -len(t.nos))


def _dir(m, f, n) -> np.ndarray:
    b = m.barras[f]
    o = b["j"] if b["i"] == n else b["i"]
    d = np.asarray(m.juntas[o], float) - np.asarray(m.juntas[n], float)
    return d / max(float(np.linalg.norm(d)), 1e-9)


def referencia(m, n, barras) -> tuple:
    """(barra de referência, diagonal) no nó n: a referência é a não inclinada mais vertical."""
    from nucleo.detalhe.ligacoes import _inclinada
    ds = {f: _dir(m, f, n) for f in barras}
    diag = next(f for f in barras if _inclinada(ds[f]))
    retas = [f for f in barras if not _inclinada(ds[f])] or [f for f in barras if f != diag]
    return max(retas, key=lambda f: abs(float(ds[f][2]))), diag


def alfa(m, n, barras) -> float:
    ref, diag = referencia(m, n, barras)
    return math.degrees(math.acos(min(1.0, abs(float(_dir(m, ref, n) @ _dir(m, diag, n))))))


def linhas(m, t, letra: str) -> list[list[str]]:
    out = []
    for k, (n, barras, nos) in enumerate(t.variantes):
        a = alfa(m, n, barras)
        r = math.radians(a)
        outro = 100.0 * min(math.sin(r), math.cos(r)) / max(math.sin(r), math.cos(r))
        out.append([f"{letra}{k + 1}", f"{a:.1f}°".replace(".0°", "°").replace(".", I.decimal()),
                    f"100 : {outro:.0f}", str(len(nos))])
    return out


def tabela(m, v) -> dict | None:
    """Tabela das variantes embaixo da nota de execução (anotação "dtab" de nucleo/detalhe/trelicas_tipo)."""
    if not getattr(v, "variantes", None):
        return None
    from nucleo.detalhe import trelicas_tipo as TT
    lin = linhas(m, v, v.titulo.split()[1])
    c = {"id": f"{v.id}:var", "tipo": "dtab", "cab": [I.t(x) for x in COLUNAS], "linhas": lin, "texto": "",
         "lado": 0.0, "pos": (0.0, 0.0)}
    w, _h = TT.tamanho_tabela(c)
    rp = float(v.circulo) / v.escala
    c["pos"] = (-w / 2, -rp - 44.0)
    return c


def altura_tabela(m, t) -> float:
    from nucleo.detalhe import trelicas_tipo as TT
    if not t.variantes:
        return 0.0
    c = {"cab": list(COLUNAS), "linhas": linhas(m, t, "X")}
    return TT.tamanho_tabela(c)[1] + 4.0


def fixar_angulos(m, v, angs: list) -> None:
    """No detalhe da família, o arco do ângulo mede a diagonal contra a referência (a mesma da tabela) e escreve
    "α"; a inclinação vai para a tabela."""
    if not getattr(v, "variantes", None) or not angs:
        return
    from nucleo.detalhe import projecao as P
    n, barras, _nos = v.variantes[0]
    ref, _diag = referencia(m, n, barras)
    b = m.barras[ref]
    o = b["j"] if b["i"] == n else b["i"]
    r = np.array(P.ponto_vista(v.nome, m.juntas[o])) - np.array(P.ponto_vista(v.nome, m.juntas[n]))
    r /= max(float(np.hypot(*r)), 1e-9)
    del angs[1:]                                          # um "α" só
    for c in angs:
        cands = [(c["texto"], c["pts"])] + list(c.pop("alts", None) or ())
        _t, pts = max(cands, key=lambda tp: abs(float(np.dot(np.subtract(tp[1][1], tp[1][0]) / 9.0, r))))
        c["pts"], c["texto"] = pts, "α"


def marcas(m, fo, ligs: list, est) -> None:
    """Marca de cada variante (D1, D2…) num nó dela nas elevações da folha fo em que o plano da ligação está de
    frente."""
    from nucleo.detalhe import folha as FO, folhas as FL, projecao as P, trelicas_tipo as TT
    from nucleo.detalhe.detalhe_lugar import segs_geo
    fams = [v for v in ligs if getattr(v, "variantes", None)]
    if not fams:
        return
    for v in fo.vistas:
        if v.nome not in ("frontal", "lateral", "posterior", "lateral_dir") or getattr(v, "circulo", None) or \
                FL.base(v.id).startswith(("d:", "s:", "lig:", "tre:", "base:")):
            continue
        r, u = P.base(v.nome)
        w = np.cross(r, u)
        nos_v = {n for f in v.geo.barras for n in (m.barras[f]["i"], m.barras[f]["j"])}
        out = []
        for lv in fams:
            if abs(float(np.dot(lv.normal_lig, w))) < 0.9:
                continue
            letra = lv.titulo.split()[1]
            for k, (_n, _b, nos) in enumerate(lv.variantes):
                n = next((x for x in sorted(nos, key=str) if x in nos_v), None)
                if n is None:
                    continue
                x, y = v.local(*P.ponto_vista(v.nome, m.juntas[n]))
                out.append({"id": f"{v.id}:ligm:{len(out)}", "tipo": "dmarca", "lado": 0.0,
                            "ret": (x - MARCA_R, y - MARCA_R, x + MARCA_R, y + MARCA_R), "texto": f"{letra}{k + 1}"})
        if out:
            TT._textos_marcas(out, segs_geo(v))
            FO._cotas(m, v, est, out)
