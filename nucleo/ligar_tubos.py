"""Liga os tubos soltos do andaime nas abraçadeiras (pedido de 15/dez: andaime do SOLIDWORKS com os tubos de verdade).

No desenho do andaime os tubos que se cruzam NÃO se tocam no eixo: a abraçadeira deixa um tubo ao lado do outro
(eixos a ~ (D1 + D2)/2). Lidos do SOLIDWORKS, viram barras sem nó comum — o modelo cai aos pedaços. Aqui, cada par
de tubos (seção Pipe, fora de feature) não paralelos cujos eixos passam a até `dist_max` um do outro, perto do trecho
de cada um (até `sobra` além da ponta), ganha um nó em cada eixo no ponto mais próximo (o tubo é partido ali) e uma
barra curta entre os dois nós — a ABRAÇADEIRA (seção "ABRACADEIRA …", forma Circle, rígida, fora da verificação
AISC). Eixos que se cruzam de fato (distância ≤ `tol`) ficam no mesmo nó. nucleo.abracadeiras lê a força dessa
barra como a força da abraçadeira; o tubo 1 (ponta i da barra) é o montante (vertical) ou o mais comprido."""
from __future__ import annotations

import numpy as np

SECAO = "ABRACADEIRA"


def eh_ligacao(m, f: int) -> bool:
    return str(m.barras[f]["secao"]).startswith(SECAO)


def _secao(m, tubo: str) -> str:
    nome = f"{SECAO} {tubo}"
    if nome not in m.secoes:
        s = dict(m.secoes[tubo])
        s.update(SectionName=nome, Shape="Circle", t2=s.get("t3", 48.0))
        m.secoes[nome] = s
    return nome


def _mais_proximos(a1, u1, L1, a2, u2, L2, sobra):
    """(s, t, distância) dos pontos mais próximos das retas, com s ∈ [−sobra, L1 + sobra] (idem t); None se fora."""
    w = a1 - a2
    b = float(u1 @ u2)
    den = 1.0 - b * b
    if den < 1e-8:
        return None
    d1, d2 = float(u1 @ w), float(u2 @ w)
    s = (b * d2 - d1) / den
    t = (d2 - b * d1) / den
    if not (-sobra <= s <= L1 + sobra and -sobra <= t <= L2 + sobra):
        return None
    s, t = min(max(s, 0.0), L1), min(max(t, 0.0), L2)
    return s, t, float(np.linalg.norm(a1 + s * u1 - a2 - t * u2))


def pares(tubos: list[tuple], dist_max: float, sobra: float) -> list[tuple]:
    """[(k1, s1, k2, s2, d)] — k1 = tubo 1 (vertical, senão o mais comprido) e s = posição ao longo do tubo (mm)."""
    geo = []
    for a, b, *_ in tubos:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        geo.append((a, (b - a) / L, L))
    out = []
    for i in range(len(geo)):
        for j in range(i + 1, len(geo)):
            r = _mais_proximos(*geo[i], *geo[j], sobra)
            if r is None or r[2] > dist_max:
                continue
            s, t, d = r
            vi, vj = abs(geo[i][1][2]) > 0.99, abs(geo[j][1][2]) > 0.99
            if vj and not vi or (vi == vj and geo[j][2] > geo[i][2]):
                out.append((j, t, i, s, d))
            else:
                out.append((i, s, j, t, d))
    return out


def paralelos(tubos: list[tuple], dist_max: float, tol: float = 1.0) -> list[tuple]:
    """[(k1, k2, s0, s1)] — tubos paralelos encostados (eixos a até dist_max, trechos que se sobrepõem): tubos
    "coligados" (travessa dupla/tripla). s0–s1 = trecho comum, ao longo do tubo k1."""
    geo = []
    for a, b, *_ in tubos:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        geo.append((a, (b - a) / L, L))
    out = []
    for i in range(len(geo)):
        ai, ui, Li = geo[i]
        for j in range(i + 1, len(geo)):
            aj, uj, Lj = geo[j]
            if abs(float(ui @ uj)) < 1 - 1e-6:
                continue
            w = aj - ai
            perp = w - (w @ ui) * ui
            if not tol < float(np.linalg.norm(perp)) <= dist_max:
                continue
            t0, t1 = sorted((float(w @ ui), float((aj + Lj * uj - ai) @ ui)))
            s0, s1 = max(t0, 0.0), min(t1, Li)
            if s1 - s0 > tol:
                out.append((i, j, s0, s1))
    return out


def _nos_do_tubo(m, barras: list, a, u) -> list[float]:
    return [float((np.asarray(m.juntas[m.barras[f][k]], float) - a) @ u) for f in barras for k in ("i", "j")]


def _no_no_tubo(m, barras: list, a, u, s: float, tol: float) -> int:
    """Nó no ponto s do tubo (parte a barra que o contém); barras = lista viva das barras do tubo."""
    from nucleo.modelador import adicionar_no, partir_barra
    p = a + s * u
    for f in list(barras):
        pi, pj = (np.asarray(m.juntas[m.barras[f][k]], float) for k in ("i", "j"))
        for q, n in ((pi, m.barras[f]["i"]), (pj, m.barras[f]["j"])):
            if np.linalg.norm(q - p) <= tol:
                return n
        si, sj = sorted((float((pi - a) @ u), float((pj - a) @ u)))
        if si < s < sj:
            n = adicionar_no(m, *p, tol=tol)          # eixos que se cruzam: o nó do outro tubo
            barras.append(partir_barra(m, f, n))
            return n
    return adicionar_no(m, *p, tol=tol)


def _trocar_no(m, velho: int, novo: int):
    """O que estava no nó velho passa para o novo: pontas de barra, apoio, cargas e recalques nodais."""
    for b in m.barras.values():
        for q in ("i", "j"):
            if b[q] == velho:
                b[q] = novo
    if velho in m.restricoes and novo not in m.restricoes:
        m.restricoes[novo] = m.restricoes[velho]
    for p in m.padroes.values():
        p.nos = [(novo if k == velho else k, F) for k, F in p.nos]
        p.recalques = [(novo if k == velho else k, U) for k, U in p.recalques]


def feixes(m, tubos: list, dist_max: float, tol: float = 1.0, cobre: float = 0.8) -> list[tuple]:
    """Tubos paralelos encostados (eixos a até dist_max) que correm juntos em quase todo o comprimento (trecho comum
    ≥ cobre × o maior) viram UMA linha com a seção de N tubos (pedido de 16/dez: o programa aumenta ou diminui a
    quantidade de tubos; lado a lado = uma linha só, calculada com a quantidade). Fica o tubo mais comprido; os nós dos
    outros vão para ele (apoios e cargas nodais acompanham). Muda `tubos` no lugar; devolve [(barras, n)]."""
    from nucleo import andaime as A
    from nucleo.modelador import remover_barra, remover_no
    pai = list(range(len(tubos)))

    def raiz(k):
        while pai[k] != k:
            pai[k] = pai[pai[k]]
            k = pai[k]
        return k
    comp = [float(np.linalg.norm(np.asarray(b, float) - np.asarray(a, float))) for a, b, *_ in tubos]
    for k1, k2, s0, s1 in paralelos(tubos, dist_max, tol):
        if s1 - s0 >= cobre * max(comp[k1], comp[k2]):
            pai[raiz(k1)] = raiz(k2)
    grupos: dict = {}
    for k in range(len(tubos)):
        grupos.setdefault(raiz(k), []).append(k)
    out, fora = [], set()
    for g in (g for g in grupos.values() if len(g) > 1):
        fica = max(g, key=lambda k: comp[k])
        a, b, _, barras = tubos[fica]
        a, b = np.asarray(a, float), np.asarray(b, float)
        u = (b - a) / comp[fica]
        n = sum(int(m.secoes[m.barras[tubos[k][3][0]]["secao"]].get("Tubos", 1) or 1) for k in g)
        s0 = m.secoes[m.barras[barras[0]]["secao"]]
        sec = A.secao_tubo(m, float(s0.get("t3", 48.3)), float(s0.get("tw", 3.2)), n, s0.get("Material"))
        for k in g:
            if k == fica:
                continue
            nos = {m.barras[f][q] for f in tubos[k][3] for q in ("i", "j")}
            for f in tubos[k][3]:
                remover_barra(m, f)
            for j in nos:
                if j not in m.juntas:
                    continue
                s = min(max(float((np.asarray(m.juntas[j], float) - a) @ u), 0.0), comp[fica])
                _trocar_no(m, j, _no_no_tubo(m, barras, a, u, s, tol))
                remover_no(m, j)
            fora.add(k)
        for f in barras:
            m.barras[f]["secao"] = sec
        out.append((list(barras), n))
    tubos[:] = [t for k, t in enumerate(tubos) if k not in fora]
    return out


def ligar(m, dist_max: float | None = None, sobra: float = 200.0, tol: float = 1.0) -> dict:
    """Liga os tubos soltos do modelo. dist_max (mm): padrão 1,25 × o maior Ø dos tubos (encostados ficam a
    (D1 + D2)/2; o tubo de fora, encostado no do meio, fica a ~2·D e liga pelo do meio). Devolve {"abracadeiras",
    "barras_novas", "coincidentes", "isolados" (tubos que não tocam em nenhum outro), "grupos_soltos" (partes que
    não se ligam ao resto)}, "feixes"}. Tubos paralelos encostados que correm juntos viram uma linha com N tubos
    (feixes); os que só se sobrepõem num trecho ganham abraçadeira paralela nas pontas do trecho comum e onde um deles
    já tem nó."""
    from nucleo import abracadeiras as AB
    from nucleo.esboco import esboco_do_modelo
    from nucleo import trelica3d as T3
    from nucleo.modelador import adicionar_barra
    usadas = set()
    for t in T3.lista(esboco_do_modelo(m)):
        usadas |= set(t.get("barras", []))
    soltos = AB._tubos_soltos(m, usadas)
    tubos = [(a, b, p, list(g)) for (a, b, p), g in soltos]
    if dist_max is None:
        dist_max = 1.25 * max((float(m.secoes[m.barras[g[0]]["secao"]].get("t3", 48.3)) for *_, g in tubos),
                              default=48.3)
    juntos = feixes(m, tubos, dist_max, tol)                   # lado a lado: uma linha com N tubos
    novas, coinc = [], 0
    ps = pares(tubos, dist_max, sobra)
    ligados = {k for p in ps for k in (p[0], p[2])}
    for k1, s1, k2, s2, d in ps:
        geo = []
        for k, s in ((k1, s1), (k2, s2)):
            a, b, _, barras = tubos[k]
            a, b = np.asarray(a, float), np.asarray(b, float)
            u = (b - a) / np.linalg.norm(b - a)
            geo.append(_no_no_tubo(m, barras, a, u, s, tol))
        n1, n2 = geo
        if n1 == n2:
            coinc += 1
            continue
        sec = _secao(m, m.barras[tubos[k1][3][0]]["secao"])
        novas.append(adicionar_barra(m, n1, n2, sec))
    for k1, k2, s0, s1 in sorted(paralelos(tubos, dist_max, tol),       # de baixo para cima: o de cima pega os nós
                                 key=lambda p: min(tubos[p[0]][0][2], tubos[p[1]][0][2])):
        geo = []
        for k in (k1, k2):
            a, b, _, barras = tubos[k]
            a, b = np.asarray(a, float), np.asarray(b, float)
            geo.append((a, (b - a) / np.linalg.norm(b - a), barras))
        (a1, u1, b1), (a2, u2, b2) = geo
        pos = [s0, s1] + [s for s in _nos_do_tubo(m, b1, a1, u1) if s0 < s < s1]
        pos += [float((a2 + t * u2 - a1) @ u1) for t in _nos_do_tubo(m, b2, a2, u2)]
        feitas = []
        for s in sorted(x for x in pos if s0 - tol <= x <= s1 + tol):
            if feitas and s - feitas[-1] < dist_max:          # uma abraçadeira por trecho de ~1 Ø
                continue
            feitas.append(s)
            p = a1 + s * u1
            n1 = _no_no_tubo(m, b1, a1, u1, s, tol)
            n2 = _no_no_tubo(m, b2, a2, u2, float((p - a2) @ u2), tol)
            if n1 != n2:
                novas.append(adicionar_barra(m, n1, n2, _secao(m, m.barras[b1[0]]["secao"])))
        ligados |= {k1, k2}
    isol = [tubos[k][3] for k in range(len(tubos)) if k not in ligados]
    sem = {f for g in isol for f in g}
    return {"abracadeiras": len(novas) + coinc, "barras_novas": novas, "coincidentes": coinc, "dist_max": dist_max,
            "feixes": juntos,
            "isolados": isol, "grupos_soltos": [g for g in grupos_soltos(m) if not set(g) <= sem]}


def grupos_soltos(m) -> list[list[int]]:
    """Barras de cada parte do modelo que não se liga à maior (ex.: par de tubos que só encosta um no outro)."""
    pai = {}

    def raiz(n):
        while pai.setdefault(n, n) != n:
            pai[n] = pai[pai[n]]
            n = pai[n]
        return n
    for b in m.barras.values():
        pai[raiz(b["i"])] = raiz(b["j"])
    grupos = {}
    for f, b in m.barras.items():
        grupos.setdefault(raiz(b["i"]), []).append(f)
    lst = sorted(grupos.values(), key=len, reverse=True)
    return lst[1:]
