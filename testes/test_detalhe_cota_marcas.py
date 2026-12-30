"""Cotas do detalhamento, rodada 8c (29/dez, usuário, recortes ampliados do galpão):
1) EC A: "100 (hef)" acima do EL ±0, longe da sua linha de cota → a linha continua até o texto e a seta sai para
   fora; conferência "texto longe da sua cota";
2) CT C / CT A: cadeias curtas 66|84|84|66 e 41|41 com as setas fundidas num borrão → traço oblíquo nos pontos
   internos; conferência "setas fundidas";
3) CT J / CT K: cota 250 da divisão do banzo contínuo (nó do modelo onde a peça continua além do recorte) → o nó não
   é ponta da peça e a cota sai."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import cota_linear as CL, cotas as C, detalhe_auto as DA, primitivas as P


def _ps(c, escala=10.0):
    return P.prims_cota(c, 50.0, 50.0, escala, 0.0, 0.0)


def _hef():
    """Cadeia vertical da base do EC: 50 (fundo do concreto à ponta do chumbador) + 100 (hef) até o EL ±0."""
    cs = C._cadeia("t:b", "v", [-150.0, -100.0, 0.0], (-150.0, 0.0), C.PASSO)
    for c in cs:
        c["base"] = 0.0
        if c["a"] == -100.0 and c["b"] == 0.0 and "T" not in c["id"]:
            c["texto"] = "100 (hef)"
    C.vizinhos([c for c in cs if "viz" in c])
    return next(c for c in cs if c["texto"] == "100 (hef)")


def test_texto_que_nao_cabe_fica_junto_da_sua_linha():
    c = _hef()
    ps = _ps(c)
    assert not CL.longe(ps, "v")
    linha = next(p for p in ps if p[0] == "l" and p[1] == p[3])
    assert max(linha[2], linha[4]) > 0.0 + 3.0                    # a linha passa do EL ±0 até o texto
    setas = [p[1] for p in ps if p[0] == "p" and len(p[1]) == 3]
    topo = next(s for s in setas if abs(s[0][1]) < 1e-6)          # seta no EL ±0 (b = 0 no papel)
    assert min(q[1] for q in topo) >= -1e-6                       # vem de cima: por fora da cota


def test_conferencia_pega_texto_solto():
    c = _hef()
    ps = _ps(c)
    solto = [("l", p[1], -10.0, p[3], 0.0, p[5]) if p[0] == "l" and p[1] == p[3] else p for p in ps]
    assert CL.longe(solto, "v")                                   # linha só entre as extensões: texto solto
    longe = [(*p[:1], p[1] - 9.0, *p[2:]) if p[0] == "t" else p for p in ps]
    assert CL.longe(longe, "v")                                   # texto ao lado, mas longe da linha


def _cadeia_curta(viz=True):
    cs = C._cadeia("t:b", "h", [0.0, 66.0, 150.0, 234.0, 300.0], (0.0, 300.0), C.PASSO)[:4]
    for c in cs:
        c["base"] = 0.0
        if not viz:
            c.pop("viz")
    return [_ps(c, 20.0) for c in cs]


def test_cadeia_curta_traco_nos_pontos_internos():
    ls = _cadeia_curta()
    assert CL.fundidas(ls) == 0
    for k, ps in enumerate(ls):
        n3 = sum(1 for p in ps if p[0] == "p" and len(p[1]) == 3)
        n4 = sum(1 for p in ps if p[0] == "p" and len(p[1]) == 4)
        assert (n3, n4) == ((1, 1) if k in (0, 3) else (0, 2))   # seta só nas pontas externas
    assert CL.fundidas(_cadeia_curta(viz=False)) > 0               # setas em todos os pontos: borrão (a conferência)


def test_cadeia_com_lugar_mantem_setas():
    cs = C._cadeia("t:b", "h", [0.0, 3000.0, 6000.0], (0.0, 6000.0), C.PASSO)[:2]
    for c in cs:
        assert CL.marcas(c, c["a"] / 20.0, c["b"] / 20.0, 20.0) == ("seta", "seta")


def test_divisao_do_banzo_continuo_nao_e_ponta():
    j = {1: np.array([0.0, 0.0, 0.0]), 2: np.array([250.0, 0.0, 0.0]), 3: np.array([500.0, 0.0, 0.0])}
    m = SimpleNamespace(juntas=j, barras={"a": {"i": 1, "j": 2}, "b": {"i": 2, "j": 3}})
    v = SimpleNamespace(nome="frontal")
    assert not DA.visivel(m, v, 2, ["b"])                         # só "b" no recorte; "a" continua no modelo
    m.barras.pop("a")
    assert DA.visivel(m, v, 2, ["b"])                             # ponta livre de verdade (balanço): cota fica


def test_bases_sinteticas_sem_texto_longe_nem_setas_fundidas():
    from testes.test_detalhe_base_tipica import _bases
    for lig in ("placa", "ressalto"):
        _m, d, _vs = _bases(lig)
        assert [x for x in CL.conferir(d) if "BASE DO PILAR" in x] == []
