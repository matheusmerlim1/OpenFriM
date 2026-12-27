"""Rodada 54 de tempo: pós-processamento da análise em CASCAS.

- tensões no centro das cascas em lote (nucleo/casca_tensoes): bit a bit as de casca_formulacao.tensoes elemento a
  elemento (casca, membrana, placa, plano médio deslocado, faces invertidas, quadrilátero degenerado) e o mesmo
  dicionário de Projeto.cascas;
- esforços integrados (casca_esforcos._k_todas): a K dos elementos de todas as barras convertidas em poucas
  chamadas de k_cascas_modelo, igual bit a bit à de uma chamada por barra."""
import numpy as np
import pytest


def _cascas_sorteadas(n=60, semente=3):
    rng = np.random.default_rng(semente)
    X, cascas = [], []
    tipos = ["casca", "membrana", "placa"]
    for i in range(n):
        base = np.array([[0, 0, 0], [400, 0, 0], [420, 300, 0], [-10, 310, 0]], float)
        P = base + rng.normal(0, 15, (4, 3))                 # quadrilátero torto (fora do plano)
        if i % 17 == 5:
            P[2] = P[1]                                     # nó repetido: conta de um por vez
        R = np.linalg.qr(rng.normal(size=(3, 3)))[0]
        P = P @ R.T + rng.normal(0, 1000, 3)
        o = len(X)
        X.extend(P)
        c = {"nos": [o + 1, o + 2, o + 3, o + 4], "E": 200000.0, "nu": 0.3, "t": [6.0, 8.0, 12.5][i % 3],
             "tipo": tipos[i % 3]}
        if i % 7 == 2:
            c["exc"] = 3.0
        if i % 5 == 1:
            c["inv"] = True
        cascas.append(c)
    X = np.array(X)
    d = rng.normal(0, 1, (len(X), 6)) * np.array([1, 1, 1, 1e-3, 1e-3, 1e-3])
    return X, cascas, d


def test_tensoes_em_lote_iguais_ao_laco():
    from nucleo import casca_formulacao as CF
    from nucleo.casca_tensoes import CHAVES, tensoes
    X, cascas, d = _cascas_sorteadas()
    lote = tensoes(X, cascas, d)
    for i, c in enumerate(cascas):
        q = np.asarray(c["nos"]) - 1
        r = CF.tensoes(X[q], d[q], c)
        for k in CHAVES:
            assert lote[k][i] == r[k], (i, k, lote[k][i], r[k])


@pytest.fixture(scope="module")
def portico_cascas(tmp_path_factory):
    from nucleo import casca_config as CC
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.test_casca_esforcos_norma import _portico
    m, fs = _portico()
    CC.definir_modelo(m, "cascas")
    tmp = tmp_path_factory.mktemp("r54")
    pj = Projeto.abrir(escrever_s2k(m, tmp / "p.$2k"), tmp / "calc")
    return pj, pj.rodar("DEAD", "1a", "interno"), fs


def test_cascas_em_lote_igual_ao_projeto(portico_cascas):
    from nucleo.casca_tensoes import cascas
    pj, rod, _ = portico_cascas
    a, b = pj.cascas("DEAD", rod), cascas(pj, "DEAD", rod)
    assert sorted(a) == sorted(b)
    for k in a:
        if k == "tipo":
            assert a[k] == b[k]
        else:
            assert np.array_equal(np.asarray(a[k]), np.asarray(b[k])), k
    sem = cascas(pj, "DEAD")
    assert sorted(sem) == ["area", "quads", "tipo"]


def test_k_das_barras_convertidas_em_lote(portico_cascas, monkeypatch):
    import nucleo.areas_lote as AL
    from nucleo import casca_esforcos as CE
    pj, rod, fs = portico_cascas
    cb = pj.mapa("DEAD")[CE.CHAVE]
    geo = cb["_geo"]
    um = {f: np.array(AL.k_cascas_modelo(geo, [geo.cascas[i] for i in cb[f]["el"]])) for f in fs}
    novo = {f: {k: v for k, v in cb[f].items() if k != "_K"} for f in fs}
    novo["_geo"] = geo
    orig, chamadas = AL.k_cascas_modelo, []
    monkeypatch.setattr(AL, "k_cascas_modelo", lambda mod, cs: chamadas.append(len(cs)) or orig(mod, cs))
    tam = [len(cb[f]["el"]) for f in fs]
    monkeypatch.setattr(CE, "LOTE_K", tam[0] + tam[1])       # 2 lotes: as 2 primeiras barras e a 3ª
    CE._k_todas(novo)
    assert chamadas == [tam[0] + tam[1], tam[2]]
    for f in fs:
        assert np.array_equal(novo[f]["_K"], um[f]), f
    CE._k_todas(novo)                                        # já feitas: nada de novo
    assert len(chamadas) == 2
