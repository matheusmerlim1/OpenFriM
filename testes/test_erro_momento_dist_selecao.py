"""Erros-39: depois do merge (erros-38 × r56), a seleção de UMA barra com momento distribuído.

nucleo.saida_sap: a correção do momento distribuído (sap/momento_distribuido.corrigir) roda em esforcos_colunas
depois de _colunas, e tabela_esforcos_barra usa a tabela inteira quando há mapa["momento_dist"] — senão a barra
selecionada mostraria o V2/V3/T sem o ΔM das estações (135 % fora do SAP2000 dentro do trecho carregado).
Conferido × SAP2000 26 (erros38_sap.json "mdist") barra a barra e × tabela_esforcos (os mesmos valores)."""
import tempfile

import numpy as np

from testes.test_erro_momento_distribuido_sap import SAP, C, _pior, _projeto


def test_barra_selecionada_igual_ao_sap2000_e_a_tabela():
    from nucleo.saida_sap import tabela_esforcos, tabela_esforcos_barra
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t)
        r = pj.rodar("C1", "1a", "interno")
        mapa = pj.mapa("C1")
        assert mapa.get("momento_dist")
        todas = tabela_esforcos(pj.sap, mapa, r.final, "C1")
        of = []
        for f in pj.sap.barras:
            linhas = tabela_esforcos_barra(pj.sap, mapa, r.final, "C1", f)
            assert linhas == [x for x in todas if x["Frame"] == f]
            of += [(f"{float(pj.sap.nome_barra(f)):g}", float(x["Station"]), np.array([float(x[k]) for k in C]))
                   for x in linhas]
    assert len(of) >= len(SAP["forcas"])
    assert _pior(of).max() < 1e-4
