"""Bateria OpenFriM × SAP2000 (r24): modelos pequenos e genéricos (N, mm) para comparar reações, deslocamentos,
esforços nas pontas, λ da flambagem e razões com o SAP2000 26. Cada função devolve um ModeloSAP com a combinação C1.
Os valores do SAP2000 ficam gravados em bateria_sap_valores.json (gerados por ferramentas fora do repositório com a
instância própria e oculta do SAP2000, malha automática de 500 mm nos nós); o teste test_bateria_sap.py não precisa
do SAP2000."""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import CargaBarra, CargaPonto, Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.links_cargas import adicionar_link, definir_prop_link
from nucleo.edicao.secoes import secao_catalogo, secao_parametrica
from nucleo.sap.props_sap import _cantoneira

FIXO = (True,) * 6
ROTULA = (True, True, True, False, False, False)
BAIXO = np.array([0.0, 0.0, -1.0])


def _base(pp: float = 1.0):
    m = NB.novo_modelo()
    m.materiais["A36"]["E"] = 200000.0
    m.padroes.clear()
    m.padroes["DEAD"] = Padrao("DEAD", pp)
    return m


def _sec(m, nome: str, perfil: str):
    m.secoes[nome] = dict(secao_catalogo(perfil, "A36"), SectionName=nome)


def cantoneira(nome: str, d: float, b: float, t: float) -> dict:
    """Cantoneira (Angle) com as propriedades que o SAP2000 recalcula pelas dimensões (canto vivo) e I23 > 0
    (talão no canto −2, +3; CGOffset2/3 = centroide − centro da caixa, como o SAP2000)."""
    p = _cantoneira(d, b, t, t)
    a1, a2 = b * t, (d - t) * t
    y1, y2, z1, z2 = t / 2, t + (d - t) / 2, b / 2, t / 2
    yc, zc = (a1 * y1 + a2 * y2) / (a1 + a2), (a1 * z1 + a2 * z2) / (a1 + a2)
    i23 = -(a1 * (y1 - yc) * (z1 - zc) + a2 * (y2 - yc) * (z2 - zc))
    return dict(SectionName=nome, Material="A36", Shape="Angle", t3=d, t2=b, tf=t, tw=t, I23=i23, Cw=0.0,
                CGOffset2=yc - d / 2, CGOffset3=b / 2 - zc,
                S33=p["I33"] / (d - yc), S22=p["I22"] / (b - zc), Z33=0.0, Z22=0.0, **p)


def _combo(m, casos):
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": list(casos)}


def _dist(barra, q, a=None, b=None, L=None, dirv=BAIXO):
    return CargaBarra(barra, np.asarray(dirv, float), [(a or 0.0, b if b is not None else L, q, q)])


def viga():
    """Viga biapoiada W200X26.6 de 6 m em 3 barras: q = 5 N/mm, P = 10 kN a 1 m, momento nodal 4 kN·m, PP."""
    m = _base()
    _sec(m, "W", "W200X26.6")
    ns = [NB.adicionar_no(m, x, 0, 0) for x in (0, 2000, 4000, 6000)]
    fs = [NB.adicionar_barra(m, a, b, "W") for a, b in zip(ns, ns[1:])]
    m.restricoes[ns[0]] = (True, True, True, True, False, False)
    m.restricoes[ns[-1]] = (False, True, True, True, False, False)
    p = Padrao("P", 0.0)
    p.barras += [_dist(f, 5.0, L=2000.0) for f in fs]
    p.pontos.append(CargaPonto(fs[0], BAIXO, 1000.0, 10000.0))
    p.nos.append((ns[2], np.array([0, 0, 0, 0, 4e6, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def portico_plano():
    """Pórtico plano 6 m × 4 m (W), base engastada e rotulada, viga com carga distribuída, força lateral e PP."""
    m = _base()
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 6000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 4000), NB.adicionar_no(m, 6000, 0, 4000)
    NB.adicionar_barra(m, a, c, "P")
    f2 = NB.adicionar_barra(m, b, d, "P")
    m.barras[f2]["ang"] = 90.0
    v = NB.adicionar_barra(m, c, d, "V")
    m.restricoes[a] = FIXO
    m.restricoes[b] = ROTULA
    for n in (c, d):
        m.restricoes[n] = (False, True, False, True, False, True)
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 8.0, L=6000.0))
    p.nos.append((c, np.array([15000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def portico_espacial():
    """Pórtico espacial 4 pilares (3 × 4 m, 3,5 m de altura), pilares girados, cargas em X, Y e Z e PP."""
    m = _base()
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X22.5")
    base = [(0, 0), (3000, 0), (3000, 4000), (0, 4000)]
    topo = []
    for k, (x, y) in enumerate(base):
        a, t = NB.adicionar_no(m, x, y, 0), NB.adicionar_no(m, x, y, 3500)
        f = NB.adicionar_barra(m, a, t, "P")
        m.barras[f]["ang"] = 90.0 * (k % 2)
        m.restricoes[a] = FIXO if k % 2 == 0 else ROTULA
        topo.append(t)
    vs = [NB.adicionar_barra(m, topo[k], topo[(k + 1) % 4], "V") for k in range(4)]
    p = Padrao("P", 0.0)
    p.barras += [_dist(f, 4.0, L=3000.0 if k % 2 == 0 else 4000.0) for k, f in enumerate(vs)]
    p.pontos.append(CargaPonto(vs[1], np.array([1.0, 0, 0]), 1500.0, 6000.0))
    p.nos.append((topo[2], np.array([5000.0, -8000.0, -12000.0, 0, 0, 0])))
    p.nos.append((topo[0], np.array([0, 0, 0, 2e6, 0, 3e6])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def trelica_u(card_banzo=1, card_alma=7):
    """Treliça plana de U (C100X10.8 banzos, C75X6.1 alma), 6 painéis de 1 m × 0,8 m, pontos de inserção
    variados, fora do plano travada nos nós; 15 kN em cada nó de cima e PP."""
    m = _base()
    _sec(m, "BS", "C100X10.8")
    _sec(m, "AL", "C75X6.1")
    inf = [NB.adicionar_no(m, k * 1000.0, 0, 0) for k in range(7)]
    sup = [NB.adicionar_no(m, k * 1000.0, 0, 800.0) for k in range(7)]
    for k in range(6):
        for a, b in ((inf[k], inf[k + 1]), (sup[k], sup[k + 1])):
            f = NB.adicionar_barra(m, a, b, "BS")
            m.barras[f]["cardinal"] = card_banzo
        a, b = (inf[k], sup[k + 1]) if k < 3 else (inf[k + 1], sup[k])
        f = NB.adicionar_barra(m, a, b, "AL")
        m.barras[f].update(cardinal=card_alma, ang=90.0 if k % 2 else 0.0)
    for k in range(7):
        f = NB.adicionar_barra(m, inf[k], sup[k], "AL")
        m.barras[f]["cardinal"] = card_alma
    m.restricoes[inf[0]] = ROTULA
    m.restricoes[inf[-1]] = (False, True, True, False, False, False)
    for n in sup + inf[1:-1]:
        m.restricoes[n] = (False, True, False, True, False, True)
    p = Padrao("P", 0.0)
    p.nos += [(n, np.array([0, 0, -15000.0, 0, 0, 0])) for n in sup]
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def trelica_u_param(card_banzo=10, card_alma=10):
    """trelica_u com U paramétricos (101,6 × 50,8 × 4,76 e 76,2 × 38,1 × 3,175): sem modificadores no SAP2000."""
    m = trelica_u(card_banzo, card_alma)
    for k, (d, b, t) in {"BS": (101.6, 50.8, 4.76), "AL": (76.2, 38.1, 3.175)}.items():
        m.secoes[k] = secao_parametrica(k, "C", "A36", d, b, t, t)
    return m


def trelica_l(card=1):
    """Treliça espacial triangular de cantoneiras L 63,5 × 63,5 × 6,35 (banzos) e L 50,8 × 50,8 × 4,76 (alma),
    4 painéis de 1 m, base de 600 mm e altura de 600 mm; apoios nas pontas; cargas nos nós de cima e PP."""
    m = _base()
    m.secoes["LB"] = cantoneira("LB", 63.5, 63.5, 6.35)
    m.secoes["LA"] = cantoneira("LA", 50.8, 50.8, 4.76)
    n = 5
    e = [NB.adicionar_no(m, k * 1000.0, -300.0, 0) for k in range(n)]
    d = [NB.adicionar_no(m, k * 1000.0, 300.0, 0) for k in range(n)]
    s = [NB.adicionar_no(m, k * 1000.0, 0.0, 600.0) for k in range(n)]
    for k in range(n - 1):
        for lin in (e, d, s):
            f = NB.adicionar_barra(m, lin[k], lin[k + 1], "LB")
            m.barras[f].update(cardinal=card, ang=45.0 * (lin is s))
        for a, b in ((e[k], s[k + 1]), (d[k], s[k + 1]), (e[k], d[k + 1])):
            f = NB.adicionar_barra(m, a, b, "LA")
            m.barras[f]["cardinal"] = card
    for k in range(n):
        for a, b in ((e[k], d[k]), (e[k], s[k]), (d[k], s[k])):
            f = NB.adicionar_barra(m, a, b, "LA")
            m.barras[f]["cardinal"] = card
    m.restricoes[e[0]] = ROTULA
    m.restricoes[d[0]] = ROTULA
    m.restricoes[e[-1]] = (False, False, True, False, False, False)
    m.restricoes[d[-1]] = (False, True, True, False, False, False)
    p = Padrao("P", 0.0)
    p.nos += [(q, np.array([500.0, 0, -6000.0, 0, 0, 0])) for q in s[1:-1]]
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def portico_tubos():
    """Pórtico de tubos (Ø 168,3 × 7,1 pilares, Ø 114,3 × 6 viga e diagonal inclinada), PP × 1,4 e cargas."""
    m = _base(1.4)
    m.secoes["T1"] = secao_parametrica("T1", "Pipe", "A36", 168.3, 0, 0, 7.1)
    m.secoes["T2"] = secao_parametrica("T2", "Pipe", "A36", 114.3, 0, 0, 6.0)
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 5000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 3000), NB.adicionar_no(m, 5000, 1000, 3500)
    NB.adicionar_barra(m, a, c, "T1")
    NB.adicionar_barra(m, b, d, "T1")
    v = NB.adicionar_barra(m, c, d, "T2")
    NB.adicionar_barra(m, a, d, "T2")
    m.restricoes[a] = FIXO
    m.restricoes[b] = FIXO
    p = Padrao("P", 0.0)
    L = float(np.linalg.norm(m.juntas[d] - m.juntas[c]))
    p.barras.append(_dist(v, 3.0, 0.25 * L, 0.75 * L))
    p.nos.append((c, np.array([4000.0, 3000.0, -20000.0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def releases(mola: bool = False):
    """Viga contínua sobre 4 pilares com rótulas: M3 e M2 soltos na ponta J da 1ª viga, M2 e M3 na ponta I da 3ª,
    M3 na ponta J da 2ª (mola: com rigidez parcial 1e9 N·mm/rad — só o OpenSees); carga distribuída e pontual, PP."""
    m = _base()
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X22.5")
    xs = (0, 3000, 6000, 9000)
    bs = [NB.adicionar_no(m, x, 0, 0) for x in xs]
    ts = [NB.adicionar_no(m, x, 0, 3000) for x in xs]
    for a, t in zip(bs, ts):
        NB.adicionar_barra(m, a, t, "P")
        m.restricoes[a] = FIXO
    vs = [NB.adicionar_barra(m, ts[k], ts[k + 1], "V") for k in range(3)]
    m.barras[vs[0]]["rel_j"] = ("M2J", "M3J")
    m.barras[vs[2]]["rel_i"] = ("M2I", "M3I")
    m.barras[vs[1]]["rel_j"] = ("M3J",)
    if mola:
        m.barras[vs[1]]["mola"] = {"M3J": 1e9}
    p = Padrao("P", 0.0)
    p.barras += [_dist(f, 6.0, L=3000.0) for f in vs]
    p.pontos.append(CargaPonto(vs[1], np.array([0, 1.0, -1.0]) / 2 ** 0.5, 1200.0, 9000.0))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def inclinada():
    """Barra inclinada (tesoura a 30°, W200X22.5 girada 30°) com carga distribuída vertical, pontual e PP."""
    m = _base()
    _sec(m, "V", "W200X22.5")
    a = NB.adicionar_no(m, 0, 0, 0)
    b = NB.adicionar_no(m, 4000, 1000, 4000 * np.tan(np.radians(30)))
    f = NB.adicionar_barra(m, a, b, "V")
    m.barras[f]["ang"] = 30.0
    m.restricoes[a] = FIXO
    m.restricoes[b] = (False, False, True, False, False, False)
    L = float(np.linalg.norm(m.juntas[b] - m.juntas[a]))
    p = Padrao("P", 0.0)
    p.barras.append(_dist(f, 4.0, L=L))
    p.barras.append(CargaBarra(f, np.array([0, 1.0, 0]), [(0.0, 0.5 * L, 0.0, 2.0)]))
    p.pontos.append(CargaPonto(f, np.array([1.0, 0, 0]), 0.3 * L, 5000.0))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def apoio_elastico():
    """Pórtico com um pé em mola (link linear de comprimento nulo, de 5 000 N/mm e 2e10 N·mm/rad a um nó fixo) e o
    outro rotulado."""
    m = _base()
    _sec(m, "P", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 5000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 3000), NB.adicionar_no(m, 5000, 0, 3000)
    g = NB.adicionar_no(m, 0, 0, 0, tol=-1.0)          # nó do chão no mesmo lugar: link de comprimento nulo
    v = [NB.adicionar_barra(m, i, j, "P") for i, j in ((a, c), (b, d), (c, d))][-1]
    definir_prop_link(m, "MOLA", [5000.0, 5000.0, 5000.0, 2e10, 2e10, 2e10])
    adicionar_link(m, g, a, "MOLA")
    m.restricoes[g] = FIXO
    m.restricoes[b] = ROTULA
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 10.0, L=5000.0))
    p.nos.append((c, np.array([8000.0, 2000.0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def combinacao():
    """Pórtico de 2 pavimentos com DEAD (PP), SC e vento; C1 = 1,25·DEAD + 1,5·SC + 0,84·VENTO."""
    m = _base()
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X19.3")
    cols = []
    for x in (0, 5000):
        ns = [NB.adicionar_no(m, x, 0, z) for z in (0, 3000, 6000)]
        for a, b in zip(ns, ns[1:]):
            NB.adicionar_barra(m, a, b, "P")
        m.restricoes[ns[0]] = FIXO
        for n in ns[1:]:
            m.restricoes[n] = (False, True, False, True, False, True)
        cols.append(ns)
    vs = [NB.adicionar_barra(m, cols[0][k], cols[1][k], "V") for k in (1, 2)]
    sc, vt = Padrao("SC", 0.0), Padrao("VENTO", 0.0)
    sc.barras += [_dist(f, 7.0, L=5000.0) for f in vs]
    vt.nos += [(cols[0][k], np.array([6000.0 * k, 0, 0, 0, 0, 0])) for k in (1, 2)]
    m.padroes.update(SC=sc, VENTO=vt)
    _combo(m, [("DEAD", 1.25), ("SC", 1.5), ("VENTO", 0.84)])
    return m


CASOS = {"viga": viga, "portico_plano": portico_plano, "portico_espacial": portico_espacial,
         "trelica_u_1_7": lambda: trelica_u(1, 7), "trelica_u_10_10": lambda: trelica_u(10, 10),
         "trelica_u_2_8": lambda: trelica_u(2, 8), "trelica_up_10_10": trelica_u_param,
         "trelica_up_1_7": lambda: trelica_u_param(1, 7), "trelica_up_2_8": lambda: trelica_u_param(2, 8),
         "trelica_l_1": lambda: trelica_l(1),
         "trelica_l_10": lambda: trelica_l(10), "portico_tubos": portico_tubos, "releases": releases,
         "releases_mola": lambda: releases(True),
         "inclinada": inclinada, "apoio_elastico": apoio_elastico, "combinacao": combinacao}
FLAMB = ("portico_plano", "portico_espacial", "trelica_u_1_7", "trelica_u_10_10", "trelica_u_2_8", "trelica_up_10_10",
         "trelica_up_1_7", "trelica_l_1",
         "trelica_l_10", "portico_tubos", "combinacao")
MOTOR = {"releases_mola": "opensees"}          # ligação semirrígida (o interno tem desde a erros-16: teste próprio)
RAZOES = ("viga", "portico_plano", "portico_espacial", "portico_tubos", "combinacao", "inclinada", "trelica_up_10_10",
          "trelica_l_10")
