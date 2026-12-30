"""Detalhes típicos de ligação (nucleo/detalhe/ligacoes): pórtico sintético com contraventamento em X nos dois
vãos de cada lado e mão francesa nos pilares — cada tipo de ligação vira um detalhe "TÍPICO — n LOCAIS" no plano
do contraventamento, com solda, rótulos e nota de execução, na folha "Detalhes de ligação", sem sobreposição."""
import pytest

from nucleo import modelador as MD
from nucleo.detalhe import estado as E, folha as FO, ligacoes as LG, ocupacao as OC
from nucleo.edicao.secoes import secao_parametrica


def _b(m, a, b, s):
    return MD.adicionar_barra(m, MD.adicionar_no(m, *a), MD.adicionar_no(m, *b), s)


def portico(n=3, vao=5000.0, h=4000.0, prof=6000.0):
    """n pórticos (pilar W + viga W) espaçados em y; X de cantoneira em todos os vãos laterais (plano xz e yz não:
    só nos planos x = 0 e x = vao) e mão francesa (tubo) entre pilar e viga em cada pórtico."""
    m = MD.novo_modelo()
    m.secoes["W200"] = secao_parametrica("W200", "I", "A36", 200, 100, 8, 6)
    m.secoes["L64"] = secao_parametrica("L64", "Box", "A36", 64, 64, 6, 6)
    m.secoes["T60"] = secao_parametrica("T60", "Pipe", "A36", 60.3, tw=3.9)
    ys = [k * prof for k in range(n)]
    for y in ys:
        for x in (0.0, vao):                                       # pilar com nó no pé da mão francesa
            _b(m, (x, y, 0), (x, y, h - 800), "W200")
            _b(m, (x, y, h - 800), (x, y, h), "W200")
            m.restricoes[MD.adicionar_no(m, x, y, 0)] = (True,) * 6
        for x0, x1 in ((0, 800), (800, vao - 800), (vao - 800, vao)):
            _b(m, (x0, y, h), (x1, y, h), "W200")
        _b(m, (0, y, h - 800), (800, y, h), "T60")               # mão francesa nos dois cantos
        _b(m, (vao, y, h - 800), (vao - 800, y, h), "T60")
    for x in (0.0, vao):
        for y0, y1 in zip(ys[:-1], ys[1:]):
            _b(m, (x, y0, h), (x, y1, h), "W200")
            _b(m, (x, y0, 0), (x, y1, h), "L64")
            _b(m, (x, y1, 0), (x, y0, h), "L64")
    return m


def test_tipos_agrupados_com_tolerancia():
    m = portico()
    ts = LG.tipos(m, list(m.barras))
    assert ts and len(ts) <= LG.MAX_TIPOS
    assert sum(len(t.nos) for t in ts) == len({n for t in ts for n in t.nos})          # cada nó num tipo só
    mf = [t for t in ts if any(s == "T60" for s, _a in t.assinatura)]
    assert mf and max(len(t.nos) for t in mf) >= 4                                     # espelhada = mesmo tipo
    xs = [t for t in ts if any(s == "L64" for s, _a in t.assinatura)]
    assert xs and all(abs(t.normal[0]) > 0.99 for t in xs)                             # X no plano x = cte
    # ±2°: deslocar um nó 1 mm não cria tipo novo
    m2 = portico()
    n0 = ts[0].no
    m2.juntas[n0] = tuple(v + (1.0 if k == 0 else 0.0) for k, v in enumerate(m2.juntas[n0]))
    assert len(LG.tipos(m2, list(m2.barras))) == len(ts)


def test_folha_de_ligacoes_com_detalhes_anotados():
    m = portico()
    assert not [fo for fo in FO.gerar(m, E.novo(), pref={}).folhas if any(v.id.startswith("lig:") for v in fo.vistas)]   # desligada
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d = FO.gerar(m, est, pref={})
    fls = [fo for fo in d.folhas if any(v.id.startswith("lig:") for v in fo.vistas)]
    assert fls and fls[0].titulo
    vs = [v for fo in fls for v in fo.vistas]
    assert len(vs) == len(LG.tipos(m, list(m.barras)))
    for v in vs:
        assert v.nome.startswith("lig:") and v.circulo and "TÍPICO" in v.titulo
        tipos = {c["tipo"] for c in v.cotas}
        assert {"dsolda", "drot", "dtxt"} <= tipos, (v.titulo, tipos)
    for k, fo in enumerate(d.folhas):
        if any(v.id.startswith("lig:") for v in fo.vistas):
            assert OC.sobreposicoes(d, k) == []
    assert [fo.numero for fo in d.folhas] == list(range(1, len(d.folhas) + 1))


def test_editar_apagar_e_desligar():
    m = portico()
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    est["vistas"]["lig:1"] = {"titulo": "LIGAÇÃO DO X", "escala": 5}
    d = FO.gerar(m, est, pref={})
    v = next(v for fo in d.folhas for v in fo.vistas if v.id == "lig:1")
    assert v.titulo == "LIGAÇÃO DO X" and v.escala == 5
    est["vistas"]["lig:1"] = {"apagada": True}
    ids = [v.id for fo in FO.gerar(m, est, pref={}).folhas for v in fo.vistas]
    assert "lig:1" not in ids and "lig:2" in ids
    est["opcoes"]["ligacoes"] = False
    assert not [fo for fo in FO.gerar(m, est, pref={}).folhas if any(v.id.startswith("lig:") for v in fo.vistas)]


def test_letras_seguem_as_chamadas():
    est = E.novo()
    est["chamadas"] = [{"numero": "C"}]
    assert LG._letras(est)[0] == "D"
    assert LG.titulo("D", 1).endswith("1 LOCAL")


@pytest.mark.parametrize("nome", ["escada", "cesto", "galpao"])
def test_outros_modelos_sem_erro(nome):
    from testes import detalhe_modelos_tipicos as MT
    m = getattr(MT, nome)()
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d = FO.gerar(m, est, pref={})
    for k, fo in enumerate(d.folhas):
        if any(v.id.startswith("lig:") for v in fo.vistas):
            assert OC.sobreposicoes(d, k) == []
