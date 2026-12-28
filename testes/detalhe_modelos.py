"""Modelos de teste do detalhamento (gerados pelo próprio código): pórtico espacial pequeno de 2 × 1 vãos com vigas
I, pilares I, contraventamento em tubo e uma viga partida (2 peças iguais), apoios na base."""
from nucleo import modelador as MD
from nucleo.edicao.secoes import secao_parametrica


def portico(vaos_x=(4000.0, 3000.0), vao_y=2500.0, altura=3000.0):
    m = MD.novo_modelo()
    m.secoes["I200"] = secao_parametrica("I200", "I", "A36", 200, 100, 8, 5)
    m.secoes["T60"] = secao_parametrica("T60", "Pipe", "A36", 60.3, tw=3.0)
    xs = [0.0]
    for v in vaos_x:
        xs.append(xs[-1] + v)
    base, topo = {}, {}
    for x in xs:
        for y in (0.0, vao_y):
            base[x, y] = MD.adicionar_no(m, x, y, 0.0)
            topo[x, y] = MD.adicionar_no(m, x, y, altura)
            MD.adicionar_barra(m, base[x, y], topo[x, y], "I200")
            m.restricoes[base[x, y]] = (True,) * 6
    for y in (0.0, vao_y):
        for a, b in zip(xs[:-1], xs[1:]):
            MD.adicionar_barra(m, topo[a, y], topo[b, y], "I200")
    for x in xs:
        MD.adicionar_barra(m, topo[x, 0.0], topo[x, vao_y], "I200")
    MD.adicionar_barra(m, base[xs[0], 0.0], topo[xs[1], 0.0], "T60")
    MD.adicionar_barra(m, base[xs[0], vao_y], topo[xs[1], vao_y], "T60")
    return m
