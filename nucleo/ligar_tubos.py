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

from nucleo.ligar_feixes import feixes  # noqa: F401  (feixes de tubos encostados; usado em ligar)

SECAO = "ABRACADEIRA"
FATOR = 1.25                   # × Ø médio do par: até onde dois tubos contam como encostados (folga de modelagem)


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


def _geo(tubos: list[tuple]) -> list[tuple]:
    out = []
    for a, b, *_ in tubos:
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = float(np.linalg.norm(b - a))
        out.append((a, (b - a) / L, L))
    return out


def _matrizes(geo: list[tuple]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if not geo:
        return np.empty((0, 3)), np.empty((0, 3)), np.empty(0)
    return (np.array([g[0] for g in geo]), np.array([g[1] for g in geo]), np.array([g[2] for g in geo]))


def _cand_pares(i: int, A, U, L, sobra: float, dist_max: float) -> np.ndarray:
    """Tubos j > i que podem cruzar o tubo i a até dist_max (filtro numpy largo — o teste exato é _mais_proximos)."""
    a1, u1, L1 = A[i], U[i], L[i]
    A2, U2, L2 = A[i + 1:], U[i + 1:], L[i + 1:]
    w = a1 - A2
    b = U2 @ u1
    den = 1.0 - b * b
    ok = den >= 0.5e-8
    den = np.where(ok, den, 1.0)
    d1, d2 = w @ u1, np.einsum("ij,ij->i", U2, w)
    s = (b * d2 - d1) / den
    t = (d2 - b * d1) / den
    folga = 1.0
    ok &= (s >= -sobra - folga) & (s <= L1 + sobra + folga) & (t >= -sobra - folga) & (t <= L2 + sobra + folga)
    s, t = np.clip(s, 0.0, L1), np.clip(t, 0.0, L2)
    d = a1 + s[:, None] * u1 - A2 - t[:, None] * U2
    ok &= np.einsum("ij,ij->i", d, d) <= (dist_max + folga) ** 2
    return np.flatnonzero(ok) + i + 1


def _limite(dist_max: float, diam) -> callable:
    """Distância máxima entre eixos do par (i, j): dist_max; com diam (Ø de cada tubo), FATOR × (Di + Dj)/2 —
    encostados ficam a (Di + Dj)/2 (16/dez: um tubo Ø500 no conjunto fazia o limite de TODOS os pares 625 mm)."""
    if diam is None:
        return lambda i, j: dist_max
    return lambda i, j: min(dist_max, FATOR * (diam[i] + diam[j]) / 2)


def pares(tubos: list[tuple], dist_max: float, sobra: float, diam=None) -> list[tuple]:
    """[(k1, s1, k2, s2, d)] — k1 = tubo 1 (vertical, senão o mais comprido) e s = posição ao longo do tubo (mm).
    Filtro numpy por tubo (antes: todos os pares em Python, 16/dez) e o mesmo teste exato de antes nos candidatos.
    diam: Ø de cada tubo → limite do par = FATOR × (Di + Dj)/2 (até dist_max)."""
    lim = _limite(dist_max, diam)
    geo = _geo(tubos)
    A, U, L = _matrizes(geo)
    out = []
    for i in range(len(geo)):
        for j in _cand_pares(i, A, U, L, sobra, dist_max):
            j = int(j)
            r = _mais_proximos(*geo[i], *geo[j], sobra)
            if r is None or r[2] > lim(i, j):
                continue
            s, t, d = r
            vi, vj = abs(geo[i][1][2]) > 0.99, abs(geo[j][1][2]) > 0.99
            if vj and not vi or (vi == vj and geo[j][2] > geo[i][2]):
                out.append((j, t, i, s, d))
            else:
                out.append((i, s, j, t, d))
    return out


def paralelos(tubos: list[tuple], dist_max: float, tol: float = 1.0, diam=None) -> list[tuple]:
    """[(k1, k2, s0, s1)] — tubos paralelos encostados (eixos a até dist_max, trechos que se sobrepõem): tubos
    "coligados" (travessa dupla/tripla). s0–s1 = trecho comum, ao longo do tubo k1. Filtro numpy + teste exato."""
    lim = _limite(dist_max, diam)
    geo = _geo(tubos)
    A, U, L = _matrizes(geo)
    out = []
    for i in range(len(geo)):
        ai, ui, Li = geo[i]
        w = A[i + 1:] - ai
        par = np.abs(U[i + 1:] @ ui) >= 1 - 2e-6
        sw = w @ ui
        perp2 = np.einsum("ij,ij->i", w, w) - sw * sw
        fim = (A[i + 1:] + L[i + 1:, None] * U[i + 1:] - ai) @ ui
        sobre = np.minimum(np.maximum(sw, fim), Li) - np.maximum(np.minimum(sw, fim), 0.0)
        cand = par & (perp2 <= (dist_max + 0.01) ** 2) & (perp2 > max(tol - 0.01, 0.0) ** 2 - 1e-6) & (sobre > tol - 0.01)
        for j in np.flatnonzero(cand) + i + 1:
            j = int(j)
            aj, uj, Lj = geo[j]
            if abs(float(ui @ uj)) < 1 - 1e-6:
                continue
            w = aj - ai
            perp = w - (w @ ui) * ui
            if not tol < float(np.linalg.norm(perp)) <= lim(i, j):
                continue
            t0, t1 = sorted((float(w @ ui), float((aj + Lj * uj - ai) @ ui)))
            s0, s1 = max(t0, 0.0), min(t1, Li)
            if s1 - s0 > tol:
                out.append((i, j, s0, s1))
    return out


def _nos_do_tubo(m, barras: list, a, u) -> list[float]:
    return [float((np.asarray(m.juntas[m.barras[f][k]], float) - a) @ u) for f in barras for k in ("i", "j")]


def _no_no_tubo(m, barras: list, a, u, s: float, tol: float, indice=None) -> int:
    """Nó no ponto s do tubo (parte a barra que o contém); barras = lista viva das barras do tubo. indice
    (filtro_geo.IndiceNos): acha o nó existente pela grade, o mesmo que adicionar_no acharia, sem varrer o modelo."""
    from nucleo.modelador import adicionar_no as _novo, partir_barra

    def adicionar_no(m, x, y, z, tol):                     # pela grade, se houver: o mesmo nó, sem varrer o modelo
        return indice.no((x, y, z), tol) if indice is not None else _novo(m, x, y, z, tol=tol)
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


def _na_linha(tubo: tuple, p) -> tuple[float, np.ndarray]:
    """(s, ponto) do ponto da linha do tubo mais perto de p (s dentro do tubo)."""
    a, b = (np.asarray(x, float) for x in tubo[:2])
    L = float(np.linalg.norm(b - a))
    u = (b - a) / L
    s = min(max(float((np.asarray(p, float) - a) @ u), 0.0), L)
    return s, a + s * u


def _pares_nas_linhas(orig: list, tubos: list, grupo: dict, ps: list, passo) -> list[tuple]:
    """Pares achados nos tubos REAIS (antes de juntar os feixes) levados às linhas: [(L1, s1, L2, s2, d, r2)], com
    s na linha e r2 = do ponto da linha 2 até o eixo real do tubo 2 (≠ 0 se o tubo 2 é de um feixe). Tubo encostado
    em mais de um tubo do mesmo feixe, no mesmo lugar: uma abraçadeira só (a do tubo mais perto)."""
    out: list = []
    por_par: dict = {}                                  # (linha menor, linha maior) → índices em out
    for k1, s1, k2, s2, d in ps:
        L1, L2 = grupo[k1], grupo[k2]
        if L1 == L2:
            continue
        g1, g2 = _geo([orig[k1], orig[k2]])
        p2 = g2[0] + s2 * g2[1]
        t1, _ = _na_linha(tubos[L1], g1[0] + s1 * g1[1])
        t2, q2 = _na_linha(tubos[L2], p2)
        novo = (L1, t1, L2, t2, d, p2 - q2)
        lst = por_par.setdefault((min(L1, L2), max(L1, L2)), [])
        for i in lst:
            x = out[i]
            pa = dict(((x[0], x[1]), (x[2], x[3])))
            if abs(pa[L1] - t1) < passo(L1, L2) and abs(pa[L2] - t2) < passo(L1, L2):
                if d < x[4]:
                    out[i] = novo
                break
        else:
            lst.append(len(out))
            out.append(novo)
    return out


def ligar(m, dist_max: float | None = None, sobra: float = 200.0, tol: float = 1.0, progresso=None) -> dict:
    """Liga os tubos soltos do modelo. dist_max (mm): sem valor, cada par usa FATOR × (D1 + D2)/2 (encostados ficam
    a (D1 + D2)/2; o tubo de fora, encostado no do meio, fica a ~2·D e liga pelo do meio). Devolve {"abracadeiras",
    "barras_novas", "coincidentes", "isolados" (tubos que não tocam em nenhum outro), "grupos_soltos" (partes que
    não se ligam ao resto)}, "feixes"}. Tubos paralelos encostados que correm juntos viram uma linha com N tubos
    (feixes, no centro dos tubos); os pares e as abraçadeiras saem das posições REAIS dos tubos (antes de juntar):
    tubo encostado em qualquer tubo do feixe liga no feixe, e a barra vai do eixo dele até a linha do feixe — a
    excentricidade real. Os que só se sobrepõem num trecho ganham abraçadeira paralela nas pontas do trecho comum e
    onde um deles já tem nó. Grupos marcados em nucleo.ligar_grupos (só dentro do grupo / não ligar com) não se
    ligam entre si. progresso(k, n, etapa): andamento (barra de progresso da interface)."""
    def avisar(k, n, etapa):
        if progresso:
            progresso(k, n, etapa)
    avisar(0, 100, "Ligando tubos: tubos encostados")
    from nucleo import abracadeiras as AB
    from nucleo.esboco import esboco_do_modelo
    from nucleo import trelica3d as T3
    from nucleo.modelador import adicionar_barra
    usadas = set()
    for t in T3.lista(esboco_do_modelo(m)):
        usadas |= set(t.get("barras", []))
    soltos = AB._tubos_soltos(m, usadas)
    tubos = sorted(((a, b, p, list(g)) for (a, b, p), g in soltos),      # ordem fixa: o resultado não depende
                   key=lambda t: sorted((tuple(np.round(t[0], 1)), tuple(np.round(t[1], 1)))))   # da ordem da leitura
    def diametros(lst):
        return [float(m.secoes[m.barras[g[0]]["secao"]].get("t3", 48.3)) for *_, g in lst]
    diam = diametros(tubos) if dist_max is None else None          # padrão: limite por par, pelo Ø dos dois
    if dist_max is None:
        dist_max = FATOR * max(diam, default=48.3)
    orig = [(np.asarray(a, float), np.asarray(b, float)) for a, b, *_ in tubos]
    ps0, par0, grupo = pares(tubos, dist_max, sobra, diam), paralelos(tubos, dist_max, tol, diam), {}
    from nucleo.ligar_grupos import filtro
    ok = filtro(m, [t[3] for t in tubos])               # grupos que não se ligam (padrão: todos se ligam)
    ps0, par0 = [p for p in ps0 if ok(p[0], p[2])], [p for p in par0 if ok(p[0], p[1])]
    avisar(10, 100, "Ligando tubos: feixes (tubos lado a lado)")
    juntos = feixes(m, tubos, dist_max, tol, grupo=grupo, paral=par0)   # lado a lado: uma linha com N tubos
    passo = _limite(dist_max, diametros(tubos) if diam is not None else None)       # por linha (depois dos feixes)
    novas, coinc = [], 0
    from nucleo.edicao.filtro_geo import IndiceNos
    ind = IndiceNos(m)                                  # daqui em diante os nós só entram por _no_no_tubo
    ja = {frozenset((b["i"], b["j"])) for f, b in m.barras.items() if eh_ligacao(m, f)}   # ligar 2× não duplica
    ps = _pares_nas_linhas(orig, tubos, grupo, ps0, passo)
    ligados = {k for p in ps for k in (p[0], p[2])}
    for ip, (k1, s1, k2, s2, d, r2) in enumerate(ps):
        if ip % 50 == 0:
            avisar(20 + int(75 * ip / max(len(ps), 1)), 100, f"Ligando tubos: abraçadeira {ip}/{len(ps)}")
        geo = []
        for k, s in ((k1, s1), (k2, s2)):
            a, b, _, barras = tubos[k]
            a, b = np.asarray(a, float), np.asarray(b, float)
            u = (b - a) / np.linalg.norm(b - a)
            geo.append(_no_no_tubo(m, barras, a, u, s, tol, ind))
        n1, n2 = geo
        if n1 == n2:
            coinc += 1
            continue
        if frozenset((n1, n2)) in ja:
            continue
        ja.add(frozenset((n1, n2)))
        novas.append(adicionar_barra(m, n1, n2, _secao(m, m.barras[tubos[k1][3][0]]["secao"])))
        if np.linalg.norm(r2) > tol:                    # tubo 2 de um feixe: onde está a abraçadeira de verdade
            m.barras[novas[-1]]["exc_j"] = [round(float(x), 3) for x in r2]
    trechos: dict = {}
    for i, j, s0, s1 in par0:                           # paralelos só num trecho, nas posições reais → linhas
        L1, L2 = sorted((grupo[i], grupo[j]))
        if L1 == L2:
            continue
        a, b = orig[i]
        u = (b - a) / np.linalg.norm(b - a)
        t = sorted(_na_linha(tubos[L1], a + x * u)[0] for x in (s0, s1))
        x = trechos.get((L1, L2))
        trechos[(L1, L2)] = (min(x[0], t[0]), max(x[1], t[1])) if x else tuple(t)
    for (k1, k2), (s0, s1) in sorted(trechos.items(),        # de baixo para cima: o de cima pega os nós
                                     key=lambda p: min(tubos[p[0][0]][0][2], tubos[p[0][1]][0][2])):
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
            if feitas and s - feitas[-1] < passo(k1, k2):     # uma abraçadeira por trecho de ~1 Ø
                continue
            feitas.append(s)
            p = a1 + s * u1
            n1 = _no_no_tubo(m, b1, a1, u1, s, tol, ind)
            n2 = _no_no_tubo(m, b2, a2, u2, float((p - a2) @ u2), tol, ind)
            if n1 != n2 and frozenset((n1, n2)) not in ja:
                ja.add(frozenset((n1, n2)))
                novas.append(adicionar_barra(m, n1, n2, _secao(m, m.barras[b1[0]]["secao"])))
        ligados |= {k1, k2}
    avisar(99, 100, "Ligando tubos: conferindo partes soltas")
    presos = {n for par in ja for n in par}             # já ligados (abraçadeira de antes ou de agora)
    ligados |= {k for k in range(len(tubos)) if any(m.barras[f][q] in presos for f in tubos[k][3] for q in "ij")}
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
