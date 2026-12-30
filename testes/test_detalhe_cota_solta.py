"""Rodada 7 (29/dez, usuário: "algumas cotas estão soltas"): o triângulo de inclinação 100/67 dos detalhes de ligação
era só número com traço, sem setas nem extensões, amontoado sobre as peças (detalhes D e K do galpão). Agora a
inclinação é uma nota com seta apontando a diagonal e a conferência nucleo/detalhe/conferir_textos acusa número
solto, cota sem setas/extensões, texto de cota sobre peça, cota repetida e texto sobre texto (marca do corte A sobre
o símbolo de solda "TÍP. 5")."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import conferir_detalhe as CD, conferir_textos as CTX, estado as E
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos_tipicos import galpao


def _vista(cotas):
    geo = SimpleNamespace(barras=[1], eixos=np.array([[(0, -50), (0, 50)]], float),
                          contorno=np.array([[(-1, -50), (-1, 50)], [(1, -50), (1, 50)]], float))
    v = SimpleNamespace(id="lig:1", titulo="DETALHE X", escala=1.0, cx=0.0, cy=0.0, circulo=60.0, geo=geo,
                        meia=(60.0, 60.0), cotas=cotas)
    fo = SimpleNamespace(numero=1, vistas=[v])
    return SimpleNamespace(folhas=[fo])


def test_numero_solto_e_acusado():
    d = _vista([{"id": "x", "tipo": "dgeo", "lado": 0.0, "texto": "",
                 "prims": [("l", 0, 0, 10, 0, 0.18), ("t", 5, 1, 2.0, "67", "cb", 0.0)]}])
    assert any("número solto" in s for s in CTX.cota_solta(d))


def test_cota_sem_extensao_repetida_e_sobre_peca():
    c = {"id": "a", "tipo": "h", "a": -20.0, "b": 20.0, "lado": 0.0, "texto": "40", "base": -2.0}
    d = _vista([c, dict(c, id="b")])
    r = CTX.cota_solta(d)
    assert any("sem setas" in s for s in r)
    assert any("repetida" in s for s in r)
    c2 = {"id": "c", "tipo": "h", "a": -20.0, "b": 20.0, "lado": 0.0, "texto": "40", "base": 2.0,
          "pa": 0.0, "pb": 0.0}
    assert any("sobre a linha" in s for s in CTX.cota_solta(_vista([c2])))


def test_marca_sobre_solda_e_acusada():
    solda = {"id": "s", "tipo": "dsolda", "texto": "5", "ponta": (0.0, 0.0), "pos": (20.0, 20.0), "lado": 0.0}
    marca = {"id": "m", "tipo": "dgeo", "lado": 0.0, "texto": "",
             "prims": [("t", 28.0, 18.0, 2.5, "A", "db", 0.0)]}
    assert CTX.texto_sobre_texto(_vista([solda, marca]))


def test_galpao_sem_cota_solta_e_inclinacao_com_seta():
    m = galpao()
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d = detalhar(m, est)[0]
    assert CTX.conferir(d) == []
    assert CD.conferir(d) == []
    inc = [c for fo in d.folhas for v in fo.vistas for c in v.cotas         # 29/dez: a inclinação pode ser a 2ª
           if c["tipo"] == "dinc" or (c["tipo"] == "drot" and "Inclinação" in c["texto"])]   # linha do rótulo
    assert inc and all(c.get("pos") and c.get("ponta") and "Inclinação 100 :" in c["texto"] for c in inc)
