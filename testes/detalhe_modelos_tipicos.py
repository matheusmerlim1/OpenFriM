"""Modelos sintéticos típicos para o detalhamento (montados aqui, genéricos): escada inclinada com degraus,
guarda-corpo com montantes, corrimão e links rígidos, dois patamares afastados e cesto com lingas de içamento."""
from nucleo import modelador as MD
from nucleo.edicao.secoes import secao_parametrica


def _barra(m, a, b, sec):
    return MD.adicionar_barra(m, MD.adicionar_no(m, *a), MD.adicionar_no(m, *b), sec)


def escada(L=3000.0, H=3000.0, larg=800.0, n=12):
    """Duas longarinas U subindo em x (largura em y) e n degraus em cantoneira — o plano da escada contém a
    direção (1, 1, 1): na isométrica padrão ela fica de topo."""
    m = MD.novo_modelo()
    m.secoes["U200"] = secao_parametrica("U200", "C", "A36", 200, 60, 10, 6)
    m.secoes["L50"] = secao_parametrica("L50", "Box", "A36", 50, 50, 5, 5)
    for y in (0.0, larg):
        _barra(m, (0, y, 0), (L, y, H), "U200")
    for k in range(1, n + 1):
        t = k / (n + 1)
        _barra(m, (t * L, 0, t * H), (t * L, larg, t * H), "L50")
    return m


def guarda_corpo(n=5, vao=1500.0, h=1100.0, com_aux=True):
    """Corrimão e travessa em tubo, montantes; com_aux: links rígidos no pé dos montantes (AMod 100, WMod 0),
    uma barra de material sem peso e um cabo."""
    m = MD.novo_modelo()
    m.secoes["T50"] = secao_parametrica("T50", "Pipe", "A36", 48.3, tw=3.7)
    m.secoes["M60"] = secao_parametrica("M60", "Box", "A36", 60, 60, 4, 4)
    xs = [k * vao for k in range(n)]
    for x in xs:
        _barra(m, (x, 0, 0), (x, 0, h), "M60")
    for x0, x1 in zip(xs[:-1], xs[1:]):
        _barra(m, (x0, 0, h), (x1, 0, h), "T50")
        _barra(m, (x0, 0, h / 2), (x1, 0, h / 2), "T50")
    if com_aux:
        s = secao_parametrica("LINK", "Box", "A36", 100, 100, 10, 10)
        s.update(AMod=100.0, I2Mod=100.0, I3Mod=100.0, JMod=100.0, WMod=0.0, MMod=0.0)
        m.secoes["LINK"] = s
        m.materiais["A36 ZERO"] = dict(m.materiais["A36"], gama=0.0)
        m.secoes["PT"] = secao_parametrica("PT", "Pipe", "A36 ZERO", 60.3, tw=3.9)
        m.materiais["CABO"] = {"E": 100000.0, "nu": 0.3, "gama": 0.0}
        m.secoes["ESLINGA"] = secao_parametrica("ESLINGA", "Pipe", "CABO", 20, tw=10)
        for x in xs:
            _barra(m, (x, 0, -300), (x, 0, 0), "LINK")
        _barra(m, (0, 0, h), (0, 0, h + 200), "PT")
        f = _barra(m, (0, 0, h + 200), (vao / 2, 0, h + 1500), "ESLINGA")
        m.barras[f]["cabo"] = True
    return m


def patamar(m, x0, y0, z, a=1500.0, b=1000.0):
    m.secoes.setdefault("U150", secao_parametrica("U150", "C", "A36", 150, 50, 8, 5))
    m.secoes.setdefault("T60", secao_parametrica("T60", "Pipe", "A36", 60.3, tw=3.9))
    cs = [(x0, y0), (x0 + a, y0), (x0 + a, y0 + b), (x0, y0 + b)]
    for p, q in zip(cs, cs[1:] + cs[:1]):
        _barra(m, (*p, z), (*q, z), "U150")
    for p in cs:
        _barra(m, (*p, 0), (*p, z), "T60")


def dois_patamares(dist=6800.0):
    """Dois patamares iguais (1,5 × 1,0 m) sem ligação entre si, afastados de `dist` em x."""
    m = MD.novo_modelo()
    patamar(m, 0, 0, 1200)
    patamar(m, 1500 + dist, 0, 1200)
    return m


def cesto(a=6000.0, b=2500.0, h=1500.0):
    """Cesto de carga em tubo retangular com 4 lingas (cabo, material sem peso) até o gancho."""
    m = MD.novo_modelo()
    m.secoes["R150"] = secao_parametrica("R150", "Box", "A36", 150, 100, 6, 6)
    m.secoes["L50"] = secao_parametrica("L50", "Box", "A36", 50, 50, 5, 5)
    m.materiais["CABO"] = {"E": 100000.0, "nu": 0.3, "gama": 0.0}
    m.secoes["LINGA"] = secao_parametrica("LINGA", "Pipe", "CABO", 25, tw=12)
    cs = [(0, 0), (a, 0), (a, b), (0, b)]
    for z in (0.0, h):
        for p, q in zip(cs, cs[1:] + cs[:1]):
            _barra(m, (*p, z), (*q, z), "R150")
    for p in cs:
        _barra(m, (*p, 0), (*p, h), "R150")
    for k in range(1, 4):
        _barra(m, (k * a / 4, 0, 0), (k * a / 4, b, 0), "L50")
        _barra(m, (k * a / 4, 0, 0), (k * a / 4, 0, h), "L50")
    for p in cs:
        f = _barra(m, (*p, h), (a / 2, b / 2, h + 4000), "LINGA")
        m.barras[f]["cabo"] = True
    return m


def galpao(vaos=(3000.0, 6000.0), prof=(2000.0, 5000.0), h=6000.0, passo=750.0):
    """Galpão genérico: pilares em tubo, treliças planas de banzos em U com diagonais/montantes em tubo no topo das
    filas de pilares (direção x) e vigas de ligação em y — muitos itens, como o de verdade, sem os dados dele."""
    m = MD.novo_modelo()
    m.secoes["P150"] = secao_parametrica("P150", "Pipe", "A36", 168.3, tw=4.8)
    m.secoes["U100"] = secao_parametrica("U100", "C", "A36", 101.6, 40, 3.2, 3.2)
    m.secoes["U75"] = secao_parametrica("U75", "C", "A36", 76.2, 35, 3.2, 3.2)
    m.secoes["T33"] = secao_parametrica("T33", "Pipe", "A36", 33.4, tw=4.5)
    xs = [0.0]
    for v in vaos:
        xs.append(xs[-1] + v)
    ys = [0.0]
    for v in prof:
        ys.append(ys[-1] + v)
    ht = 700.0
    for y in ys:
        for x in xs:
            n = MD.adicionar_no(m, x, y, 0.0)
            m.restricoes[n] = (True,) * 6
            _barra(m, (x, y, 0), (x, y, h), "P150")
        for x0, x1 in zip(xs[:-1], xs[1:]):
            k = max(2, int(round((x1 - x0) / passo)))
            pts = [x0 + (x1 - x0) * i / k for i in range(k + 1)]
            for a, b in zip(pts[:-1], pts[1:]):
                _barra(m, (a, y, h), (b, y, h), "U100")
                _barra(m, (a, y, h - ht), (b, y, h - ht), "U75")
                _barra(m, (a, y, h - ht), (b, y, h), "T33")
            for a in pts[1:-1]:
                _barra(m, (a, y, h - ht), (a, y, h), "T33")
    for x in xs:
        for y0, y1 in zip(ys[:-1], ys[1:]):
            _barra(m, (x, y0, h), (x, y1, h), "U100")
            _barra(m, (x, y0, 0.6 * h), (x, y1, h), "T33")
    return m
