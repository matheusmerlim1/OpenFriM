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


def test_geometria_sem_barras_tem_elementos_2d(portico_cascas):
    """Modelo todo em CASCAS: elementos (0, 2) — a geometria cinza da deformada (GraficoMixin._linhas) caía."""
    from interface.janela.grafico import GraficoMixin
    pj, _, _ = portico_cascas
    g = pj.geometria("DEAD")
    assert g["elementos"].shape == (0, 2)
    assert GraficoMixin._linhas(g["pontos"], g["elementos"]).n_lines == 0


def test_paredes_da_barra_guardadas_pela_secao(monkeypatch):
    from nucleo import casca_conversao as CV
    from nucleo import modelador as MD
    from nucleo.casca_perfil import secao
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    secoes = [secao_para(m, n, "A36") for n in ("W200X26.6", "C200X17.1", "Pipe100STD", "W200X26.6")]
    nos = [MD.adicionar_no(m, 1000 * i, 0, 0) for i in range(len(secoes) * 2)]
    fs = [MD.adicionar_barra(m, nos[2 * i], nos[2 * i + 1], s) for i, s in enumerate(secoes)]
    CV._LINHAS.clear()
    chamadas = []
    monkeypatch.setattr(CV, "secao", lambda s, tam: chamadas.append(tam) or secao(s, tam))
    for _ in range(3):
        for f in fs:
            ps = CV.paredes_da_barra(m, f)
            g = secao(m.secoes[m.barras[f]["secao"]], CV.tamanho(m, f))
            assert [(p["nome"], p["t"]) for p in ps] == [(n, t) for n, _, t in g["linhas"]]
    assert len(chamadas) == 3                                # uma por seção diferente (a 4ª barra repete a 1ª)
    CV.definir(m, f"{fs[0]}:alma", t=9.5)
    assert [p["t"] for p in CV.paredes_da_barra(m, fs[0]) if p["nome"] == "alma"] == [9.5]
    CV.definir(m, str(fs[1]), malha=40.0)                    # outro tamanho: outra chave
    CV.paredes_da_barra(m, fs[1])
    assert chamadas[-1] == 40.0 and len(chamadas) == 4


def test_fatorada_hash_da_matriz_nova_junto_com_a_fatoracao(monkeypatch):
    """Matriz nova (nenhuma guardada com a mesma forma/nnz): o hash vai numa thread enquanto fatora; a mesma matriz
    de novo usa a guardada; outra matriz com a mesma forma e nnz é fatorada de novo (chave pelo conteúdo)."""
    import threading

    import scipy.sparse as sp

    from nucleo import solver_casca_cache as SCC
    from nucleo import solver_rapido as SR
    n = 3000
    A = (sp.diags([4.0] * n) - sp.diags([1.0] * (n - 1), 1) - sp.diags([1.0] * (n - 1), -1)).tocsc()
    B = A.copy()
    B.data = B.data * 2.0
    SCC.limpar()
    fatorou, onde = [], []
    orig_lu, orig_hash = SR.lu_simetrica, SCC._hash
    monkeypatch.setattr(SR, "lu_simetrica", lambda M, **k: fatorou.append(1) or orig_lu(M, **k))
    monkeypatch.setattr(SCC, "_hash", lambda *a: onde.append(threading.current_thread().name) or orig_hash(*a))
    b = np.arange(n, dtype=float)
    x = SCC.fatorada(A)(b)
    assert onde == ["openfrim-hash-lu"] and len(fatorou) == 1
    assert np.array_equal(SCC.fatorada(A.copy())(b), x) and len(fatorou) == 1      # guardada (hash na thread
    assert onde[-1] == threading.current_thread().name                              # de quem chamou)
    y = SCC.fatorada(B)(b)
    assert len(fatorou) == 2 and np.allclose(y, x / 2.0)
    assert np.array_equal(x, orig_lu(A.copy())(b))
    SCC.limpar()
