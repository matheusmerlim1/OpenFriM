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


def ligar(m, dist_max: float | None = None, sobra: float = 200.0, tol: float = 1.0) -> dict:
    """Liga os tubos soltos do modelo. dist_max (mm): padrão 1,25 × o maior Ø dos tubos (encostados ficam a
    (D1 + D2)/2; o tubo de fora, encostado no do meio, fica a ~2·D e liga pelo do meio). Devolve {"abracadeiras",
    "barras_novas", "coincidentes", "isolados" (tubos que não tocam em nenhum outro)}."""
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
    return {"abracadeiras": len(novas) + coinc, "barras_novas": novas, "coincidentes": coinc, "dist_max": dist_max,
            "isolados": [tubos[k][3] for k in range(len(tubos)) if k not in ligados]}
