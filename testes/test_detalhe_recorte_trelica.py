"""Detalhe que não corta a peça (pedido do usuário 29/dez, "detalhamento ainda está cortado"): o círculo desenhado
sobre um trecho de treliça cortava as diagonais antes do nó e as cotas (243/257/500) mediam nós de passagem do banzo,
onde não há peça. Agora: a região do detalhe cresce até conter os nós inteiros (ampliado.regiao), as cotas só medem
pontos reais (detalhe_auto.visivel; cotas_coerencia acusa ponto sem peça), o círculo sobre uma treliça aponta para a
treliça INTEIRA (trelicas_tipo.da_chamada) e treliças iguais de comprimentos diferentes são UM tipo (T1) com a tabela
de comprimentos e a marca na vista mãe."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import ampliado as AM, cotas_coerencia as CC, trelicas as TR, trelicas_tipo as TT
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos_tipicos import galpao


def _trecho():
    """Banzo superior em trechos (nós de passagem em 1250/1750), montante e duas diagonais até o nó de baixo."""
    segs = [((750, 700), (1250, 700)), ((1250, 700), (1500, 700)), ((1500, 700), (1750, 700)),
            ((1750, 700), (2250, 700)), ((1500, 0), (1500, 700)), ((1000, 700), (1500, 0)), ((2000, 700), (1500, 0))]
    return SimpleNamespace(eixos=np.array(segs, float))


def test_regiao_cresce_ate_os_nos_inteiros():
    geo = _trecho()
    (cx, cy), R = AM.regiao(geo, (1500.0, 700.0), 525.0)
    assert R > 525.0
    for p in [(1500, 0), (1000, 700), (2000, 700)]:                       # o nó de baixo das diagonais entra
        assert np.hypot(p[0] - cx, p[1] - cy) <= R
    longe = SimpleNamespace(eixos=np.array([((-9000, 0), (9000, 0))], float))   # barra longa: continua recortada
    assert AM.regiao(longe, (0.0, 0.0), 500.0) == ((0.0, 0.0), 500.0)


def test_cota_em_no_de_passagem_e_acusada():
    geo = _trecho()
    S = np.concatenate([geo.eixos])
    assert not CC._ponto_real(S, np.array([1250.0, 700.0]), 0)            # banzo contínuo: nada ali
    assert CC._ponto_real(S, np.array([1500.0, 700.0]), 0)                # montante
    assert CC._ponto_real(S, np.array([750.0, 700.0]), 0)                 # ponta livre do trecho
    v = SimpleNamespace(geo=SimpleNamespace(eixos=geo.eixos, contorno=np.zeros((0, 2, 2)), quebras=None),
                        circulo=900.0, id="d:1")
    cs = [{"tipo": "h", "id": "d:1:d:h:1250:1750", "a": 1250.0, "b": 1750.0, "pa": 700.0, "pb": 700.0,
           "texto": "500"}]
    assert CC._pontos_reais(SimpleNamespace(tipo="detalhes"), v, cs)


def test_galpao_sem_cota_no_vazio_e_detalhe_com_nos_inteiros():
    m = galpao()
    d, _e = detalhar(m)
    assert CC.conferir(m, d) == []
    for fo in d.folhas:
        for v in fo.vistas:
            if getattr(v, "circulo", None):
                assert v.circulo >= 7.0 * 1.0                               # nunca menor que o pedido


def test_chamada_sobre_trelica_aponta_a_trelica_inteira_e_tipos_iguais_juntos():
    from nucleo.detalhe import estado as E
    m = galpao()                         # vãos 3000/6000: treliças de 1500 e 4500 (2 e 6 painéis de 750): um tipo
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d, est = detalhar(m, est)
    tipos = TR.tipos(m, list(m.barras))
    assert len(tipos) == 1 and {TT.comprimento(t) for t in tipos[0]} == {1500.0, 4500.0}
    vs = [v for fo in d.folhas for v in fo.vistas if v.id.startswith("tre:")]
    assert len(vs) == 1 and "T1" in vs[0].titulo
    assert TT.comprimento(vs[0].trelica) == 4500.0                        # a menor com >= 4 painéis
    textos = [c["texto"] for c in vs[0].cotas]
    assert any(t.startswith("n × 750") for t in textos)
    tab = next(c for c in vs[0].cotas if c["tipo"] == "dtab")
    assert [r[3] for r in tab["linhas"]] == ["1500", "4500"] and [r[2] for r in tab["linhas"]] == ["2 × 750", "6 × 750"]
    letra = vs[0].titulo.split()[1]
    if any(c.get("numero") == letra for c in est["chamadas"]):            # a chamada B do nó do topo virou a treliça
        assert not any(v.titulo == f"DETALHE {letra}" for fo in d.folhas for v in fo.vistas)
    marcas = [c for fo in d.folhas if fo.tipo in ("vistas", "unica") for v in fo.vistas for c in v.cotas
              if c["tipo"] == "dmarca" and ":tre:" in c["id"]]       # as das famílias de ligação são D1, D2…
    assert marcas and all(c["texto"].startswith("T1 (") and letra in c["texto"] for c in marcas)
    assert CC.conferir(m, d) == []


def test_largura_real_do_texto_e_rotulos_dentro_da_moldura():
    from nucleo.detalhe import ocupacao as OC
    from nucleo.detalhe.largura import largura
    assert largura("BANZO SUPERIOR", 3.0) > 0.6 * 3.0 * len("BANZO SUPERIOR")     # maiúsculas: mais largas
    assert largura("iiii", 3.0) < largura("MMMM", 3.0)
    from nucleo.detalhe import estado as E
    m = galpao()
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    d, _e = detalhar(m, est)
    for k, fo in enumerate(d.folhas):
        assert not [s for s in OC.sobreposicoes(d, k) if "moldura" in s], fo.tipo
