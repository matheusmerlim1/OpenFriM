"""Tempo r62 (2): estações da tabela de esforços (saida_sap._estrutura) com o centro de cisalhamento do U calculado
uma vez por seção — antes, uma vez por barra (~2 ms cada: a consulta à biblioteca do SAP2000 em _e_biblioteca);
no galpão de 926 barras U eram 1,7 s na 1ª verificação. As mesmas estações."""
import numpy as np

from nucleo import saida_sap as S
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import secao_parametrica
from nucleo.projeto import Projeto
from nucleo.sap.geometria import centro_cisalhamento_u


def _projeto(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.modelo_sap import Padrao
    m = NB.novo_modelo()
    m.padroes.clear()
    m.secoes["U3"] = secao_parametrica("U3", "C", "A36", 76.2, 38.1, 3.175, 3.175)
    m.secoes["U4"] = secao_parametrica("U4", "C", "A36", 101.6, 38.1, 3.175, 3.175)
    p = Padrao("P", 0.0)
    for k in range(12):
        i, j = NB.adicionar_no(m, 0, 1000 * k, 0), NB.adicionar_no(m, 500, 1000 * k, 0)
        NB.adicionar_barra(m, i, j, "U3" if k % 2 else "U4")
        m.restricoes[i] = (True,) * 6
        p.nos.append((j, np.array([0, 300.0, -1000.0, 0, 0, 0])))
    m.padroes["P"] = p
    return Projeto.abrir(escrever_s2k(m, tmp_path / "u.$2k", limpo=True), tmp_path / "t")


def test_centro_uma_vez_por_secao_mesmas_estacoes(tmp_path, monkeypatch):
    pj = _projeto(tmp_path)
    combo = pj.combos[0]
    _, mapa = pj.malha(combo)
    chamadas = []
    monkeypatch.setattr(S, "centro_cisalhamento_u", lambda s: (chamadas.append(s["SectionName"]),
                                                              centro_cisalhamento_u(s))[1])
    S.limpar()
    est = S._estrutura(pj.sap, mapa)
    assert sorted(chamadas) == ["U3", "U4"]
    e_barra = {f: centro_cisalhamento_u(pj.sap.secoes[pj.sap.barras[f]["secao"]]) for f in pj.sap.barras}
    assert est["u"].all()
    assert np.array_equal(est["e"], np.array([e_barra[f] for f in est["frame"]], float))
