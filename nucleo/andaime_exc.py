"""Andaime com os tubos afastados como na obra (pedido de 16/dez): os tubos que se cruzam não se tocam no eixo — a
abraçadeira deixa um ao lado do outro, com os eixos a (D1 + D2)/2. O desenho do andaime (nucleo/andaime.py) continua
no eixo (é por ele que cada tubo é identificado: removidos, ajustes, incluídos); aqui cada tubo é deslocado:

- montante: no lugar (eixo da grade);
- longarina: ao lado dos montantes, para dentro do andaime (horizontal, perpendicular a ela);
- travessa: ao lado do montante (para dentro) e apoiada EM CIMA da longarina;
- diagonal das faces: para fora da face;
- diagonal de planta: no eixo dos montantes (liga direto no nó do montante).

Depois cada encontro permitido ganha uma barra curta entre os dois eixos — a ABRAÇADEIRA (nucleo.ligar_tubos):
montante–longarina e longarina–travessa (ortogonais), montante–diagonal (giratória). Feixe de N tubos (tubos lado a
lado) continua UMA linha, com a seção de N tubos (nucleo.andaime.secao_tubo) — a quantidade entra no cálculo."""
from __future__ import annotations

import numpy as np

from nucleo.edicao.filtro_geo import cruz

# pares de papéis que levam abraçadeira (o 1º é o tubo 1 — o que passa)
LIGA = {("montante", "longarina"), ("longarina", "travessa"), ("montante", "diagonal"), ("montante", "planta")}
PRIORIDADE = ("montante", "longarina", "travessa", "diagonal", "planta")


def _para_cima(tubos) -> np.ndarray:
    for a, b, p in tubos:
        if p == "montante":
            d = (np.asarray(b, float) - np.asarray(a, float))
            d /= np.linalg.norm(d)
            return d if d[2] >= 0 else -d
    return np.array([0.0, 0, 1])


def deslocamentos(tubos: dict, d_ref: float, diametro) -> dict:
    """{chave: vetor (mm)} do deslocamento de cada tubo inteiro. tubos = {chave: (a, b, papel)} no eixo; d_ref = Ø do
    montante (o tubo do andaime); diametro(chave) = Ø do tubo."""
    lst = list(tubos.values())
    n = _para_cima(lst)
    c = np.mean([np.asarray(q, float) for a, b, _ in lst for q in (a, b)], axis=0) if lst else np.zeros(3)
    out = {}
    for k, (a, b, p) in tubos.items():
        a, b = np.asarray(a, float), np.asarray(b, float)
        e = (d_ref + float(diametro(k))) / 2
        w = cruz(n, (b - a) / np.linalg.norm(b - a))
        if p not in ("longarina", "travessa", "diagonal") or np.linalg.norm(w) < 1e-6:
            out[k] = np.zeros(3)
            continue
        w /= np.linalg.norm(w)
        dentro = 1.0 if float((c - (a + b) / 2) @ w) >= -1e-6 else -1.0       # sinal que aponta para o centro
        if p == "longarina":
            out[k] = dentro * e * w
        elif p == "travessa":
            out[k] = dentro * e * w + e * n
        else:
            out[k] = -dentro * e * w                                           # diagonal: para fora da face
    return out


RECUO = 0.25          # × Ø: a ponta da diagonal recua no próprio eixo — duas diagonais que chegam no mesmo nó do
#                       montante ficam cada uma com a SUA abraçadeira (zigue-zague: uma termina onde a outra começa)


def mover(pecas: list, desl: dict, diametro) -> list:
    """Pedaços (a, b, papel, chave) no lugar real: deslocados (deslocamentos) e, na diagonal, a ponta do tubo inteiro
    recuada RECUO × Ø no eixo. Sem deslocamentos (andaime no eixo): os mesmos pedaços."""
    if not desl:
        return list(pecas)
    from nucleo.andaime import pontas_da_chave
    z, out = np.zeros(3), []
    for a, b, p, k in pecas:
        d = desl.get(k, z)
        a, b = np.asarray(a, float) + d, np.asarray(b, float) + d
        if p == "diagonal" and k in desl:
            A, B = (q + d for q in pontas_da_chave(k))
            u = (B - A) / np.linalg.norm(B - A)
            r = RECUO * float(diametro(k))
            a, b = (q + r * u if np.linalg.norm(q - A) <= 1.0 else q - r * u if np.linalg.norm(q - B) <= 1.0 else q
                    for q in (a, b))
        out.append((a, b, p, k))
    return out


def _na_reta(m, f, a, u, L, tol=1.0) -> bool:
    for q in ("i", "j"):
        p = np.asarray(m.juntas[m.barras[f][q]], float)
        if np.linalg.norm(np.cross(p - a, u)) > tol or not -tol <= float((p - a) @ u) <= L + tol:
            return False
    return True


def barras_por_tubo(m, tubos: list, barras, bloco: int = 32, tol: float = 1.0) -> list[list[int]]:
    """Barras de cada tubo (a, b, papel) — as que ficam sobre a reta dele, dentro do trecho (o mesmo teste de
    _na_reta, na ordem de `barras`). Por tubo, só as barras com a ponta I na caixa do tubo (folga 2·tol: quem passa
    no teste exato está nela) — pela ordem em x, com searchsorted — e nelas o mesmo teste numpy de antes (16/dez:
    blocos de tubos × todas as barras; 18/dez: 1 s por chamada no andaime de 6 900 barras). `bloco` ficou na
    assinatura por compatibilidade."""
    fs = [f for f in barras if f in m.barras]
    if not tubos:
        return []
    if not fs:
        return [[] for _ in tubos]
    A = np.array([np.asarray(a, float) for a, _, _ in tubos])
    B = np.array([np.asarray(b, float) for _, b, _ in tubos])
    D = B - A
    L = np.linalg.norm(D, axis=1)
    U = D / L[:, None]
    P = np.array([[m.juntas[m.barras[f][q]] for q in ("i", "j")] for f in fs], float)      # (nb, 2, 3)
    ordem = np.argsort(P[:, 0, 0], kind="stable")
    xs = P[ordem, 0, 0]
    folga = 2.0 * tol + 0.01
    lo, hi = np.minimum(A, B) - folga, np.maximum(A, B) + folga
    out = []
    for k in range(len(tubos)):
        c = ordem[np.searchsorted(xs, lo[k, 0], "left"):np.searchsorted(xs, hi[k, 0], "right")]
        Pi = P[c, 0, :]
        c = np.sort(c[np.all((Pi >= lo[k]) & (Pi <= hi[k]), axis=1)])
        ok = np.ones(len(c), bool)
        for q in (0, 1):
            d = P[c, q, :] - A[k]
            s_ = np.einsum("bx,x->b", d, U[k])                                          # a conta de antes
            perp = np.linalg.norm(cruz(d, U[k]), axis=1)
            ok &= (perp <= tol) & (s_ >= -tol) & (s_ <= L[k] + tol)
        out.append([fs[i] for i in c[ok]])
    return out


def ligar(m, tubos: list, barras, sobra: float = 1.0, tol: float = 1.0, liga=None, prioridade=None,
          d_max: float | None = None) -> tuple[list[int], list[int]]:
    """Abraçadeiras entre os tubos afastados (a, b, papel): barra curta do tubo 1 ao tubo 2 nos pontos mais próximos,
    só nos pares de `liga` (padrão LIGA, do andaime; a mão francesa passa os seus pares, a ordem dos papéis e a
    distância máxima entre eixos). Devolve (barras de abraçadeira novas, pedaços novos dos tubos partidos)."""
    from nucleo.edicao.filtro_geo import IndiceNos
    from nucleo.ligar_tubos import _no_no_tubo, _secao, pares
    from nucleo.modelador import adicionar_barra
    if not tubos:
        return [], []
    vivas = barras_por_tubo(m, tubos, barras)
    antes = {f for g in vivas for f in g}
    liga, prio = liga or LIGA, prioridade or PRIORIDADE
    d_max = d_max or 1.25 * max(float(m.secoes[m.barras[g[0]]["secao"]].get("t3", 48.3)) for g in vivas if g)
    novas, feitas = [], set()
    ind = None                                    # nós só entram por _no_no_tubo: grade (o mesmo nó de adicionar_no)
    for k1, s1, k2, s2, _ in pares([(a, b) for a, b, _ in tubos], d_max, max(sobra, 0.5 * d_max)):
        p1, p2 = tubos[k1][2], tubos[k2][2]
        if p1 not in prio or p2 not in prio:
            continue
        if prio.index(p2) < prio.index(p1):
            k1, s1, k2, s2, p1, p2 = k2, s2, k1, s1, p2, p1
        if (p1, p2) not in liga or not vivas[k1] or not vivas[k2]:
            continue
        nos = []
        for k, s in ((k1, s1), (k2, s2)):
            a, b = (np.asarray(x, float) for x in tubos[k][:2])
            pega = 0.8 * d_max if k == k1 and p2 == "diagonal" else tol       # diagonal: no nó do montante
            ind = ind or IndiceNos(m)
            nos.append(_no_no_tubo(m, vivas[k], a, (b - a) / np.linalg.norm(b - a), s, pega, ind))
        if nos[0] != nos[1] and frozenset(nos) not in feitas:     # montante em trechos: o nó do nível é um só
            feitas.add(frozenset(nos))
            novas.append(adicionar_barra(m, nos[0], nos[1], _secao(m, m.barras[vivas[k1][0]]["secao"])))
    pedacos = [f for g in vivas for f in g if f not in antes]
    return novas, pedacos


def rotular(m, tubos: list, barras, acopl: list[int], continuos) -> None:
    """Braçadeiras rotuladas com os tubos afastados: a rótula de cada ponta do tubo vai para a abraçadeira daquela
    ponta — a própria ponta, se a abraçadeira está nela, ou a mais perto, se a ponta fica solta além dela (a travessa
    passa ~1 Ø da longarina). Ponta presa em outro tubo (travessa de um vão emendada na do vão vizinho) continua
    contínua. Rótula só de flexão (M2, M3) no pedaço que segue para dentro; a torção passa (senão o tubo gira solto
    no próprio eixo)."""
    nos_abr = {m.barras[f][q] for f in acopl if f in m.barras for q in ("i", "j")}
    uso: dict = {}
    for f, b in m.barras.items():
        for q in ("i", "j"):
            uso.setdefault(b[q], set()).add(f)
    for (a, b, p), fs in zip(tubos, barras_por_tubo(m, tubos, barras)):
        if p in continuos or not fs:
            continue
        a, b = np.asarray(a, float), np.asarray(b, float)
        u = (b - a) / np.linalg.norm(b - a)

        def s(n):
            return float((np.asarray(m.juntas[n], float) - a) @ u)
        nos = sorted({n for f in fs for n in (m.barras[f]["i"], m.barras[f]["j"])}, key=s)
        presos = [n for n in nos if n in nos_abr]
        for f in fs:                                          # tira as rótulas das pontas do tubo
            m.barras[f]["rel_i"], m.barras[f]["rel_j"] = (), ()
        pinos = []
        for ponta, perto, dentro in ((nos[0], presos[:1], 1.0), (nos[-1], presos[-1:], -1.0)):
            if ponta in nos_abr:
                pinos.append((ponta, dentro))
            elif perto and not (uso.get(ponta, set()) - set(fs)):     # ponta solta: na abraçadeira mais perto
                pinos.append((perto[0], dentro))
        if len(pinos) == 2 and pinos[0][0] == pinos[1][0]:
            pinos = []                                        # uma abraçadeira só e pontas soltas: sem rótula
        for n, dentro in pinos:
            for f in fs:
                bb = m.barras[f]
                for q, outro in (("i", "j"), ("j", "i")):
                    if bb[q] == n and (s(bb[outro]) - s(n)) * dentro > 0:
                        bb[f"rel_{q}"] = ("M2I", "M3I") if q == "i" else ("M2J", "M3J")
