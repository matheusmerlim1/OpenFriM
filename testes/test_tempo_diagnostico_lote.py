"""Diagnóstico mais rápido (rodada 7 de tempo, 18/dez) com resultado IGUAL ao de antes:
- cortante de todas as barras em lote (diagnostico_sugestoes.cortantes_acima) = cortante() barra a barra;
- estações de UMA barra pela faixa da tabela (detalhes_barra.estacoes_barra) = o índice de todas as barras;
- flechas com a parte da malha guardada (memoria_calculo.calculos._geo_flechas) = a conta de antes (cópia abaixo);
- candidatos da família do catálogo guardados (diagnostico_sugestoes._familia) = a lista de antes."""
import numpy as np

from nucleo import diagnostico as D
from nucleo import diagnostico_sugestoes as SG
from nucleo import modelador as M
from nucleo.detalhes_barra import estacoes_por_barra, estacoes_barra
from nucleo.memoria_calculo import calculos as C
from testes.test_diagnostico import _modelo


def _portico(tmp_path):
    """Pórtico de 2 vãos com balanço, 3 combinações; área de cisalhamento pequena em metade das barras (cortante > 1)."""
    nos = [(0, 0, 0), (0, 0, 3000), (4000, 0, 3000), (4000, 0, 0), (8000, 0, 3000), (8000, 0, 0), (10000, 0, 3000)]
    barras = [(0, 1), (1, 2), (2, 3), (2, 4), (4, 5), (4, 6)]
    p = _modelo(tmp_path, nos, barras, [(2, (5000, 0, -40000, 0, 0, 0)), (6, (0, 0, -15000, 0, 0, 0))],
                apoios=((0, "Engaste"), (3, "Engaste"), (5, "Rótula (fixo)")))
    m = p.sap
    m.secoes["F"] = dict(m.secoes["S"], AS2=12.0, AS3=0.05)
    for f in list(m.barras)[::2]:
        m.barras[f]["secao"] = "F"
    m.padroes["V"] = M.Padrao("V", 0.0)
    M.carga_nodal(m, "V", 4, (-20000, 0, 3000, 0, 0, 0))
    M.definir_combinacao(m, "C2", [("CARGA", 0.5), ("V", 1.2)])
    M.definir_combinacao(m, "C3", [("CARGA", -1.0), ("V", -0.7)])
    p.atualizar()
    a = p.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1", "C2", "C3"])
    return p, a


def _flechas_antigo(proj, rod, passo=-1):
    """memoria_calculo.calculos.flechas antes de 18/dez (geometria refeita a cada combinação)."""
    g = proj.geometria(rod.combo)
    Dd = proj.deslocamentos_sap(rod, passo)[:, :3]
    P = np.asarray(g["pontos"], float)
    m = proj.sap
    E = np.asarray(g["elementos"], np.int64).reshape(-1, 2)
    bar = np.asarray(g["barra"], np.int64)
    ok = np.isin(bar, np.fromiter(m.barras, np.int64, len(m.barras)))
    if not ok.any():
        return {}
    nn = max(len(P), 1)
    chave = np.unique(np.concatenate([bar[ok] * nn + E[ok, 0], bar[ok] * nn + E[ok, 1]]))
    fb, no = chave // nn, chave % nn
    barras, ini, seg = np.unique(fb, return_index=True, return_inverse=True)
    pi = np.array([m.juntas[m.barras[int(f)]["i"]] for f in barras], float)
    pj = np.array([m.juntas[m.barras[int(f)]["j"]] for f in barras], float)
    L = np.linalg.norm(pj - pi, axis=1)
    U = (pj - pi) / np.where(L < 1e-6, 1.0, L)[:, None]
    t = np.clip(np.einsum("kx,kx->k", P[no] - P[no[ini]][seg], U[seg]) / np.where(L < 1e-6, 1.0, L)[seg], 0, 1)

    def primeiro(v):
        o = np.lexsort((v, seg))
        return o[np.r_[0, np.flatnonzero(np.diff(seg[o])) + 1]]
    ni, nj = no[primeiro(t)][seg], no[primeiro(-t)][seg]
    rel = Dd[no] - ((1 - t)[:, None] * Dd[ni] + t[:, None] * Dd[nj])
    rel = rel - np.einsum("kx,kx->k", rel, U[seg])[:, None] * U[seg]
    d = np.linalg.norm(rel, axis=1)
    k = primeiro(-d)
    res = {int(f): ((float(d[q]), float(L[s]), float(t[q] * L[s])) if d[q] > 0 else (0.0, float(L[s]), 0.0))
           for s, (f, q) in enumerate(zip(barras, k)) if L[s] >= 1e-6}
    return {f: res[f] for f in m.barras if f in res}


def test_estacoes_de_uma_barra_iguais_ao_indice(tmp_path):
    p, _ = _portico(tmp_path)
    for (c, _), rod in p.rodadas.items():
        novas = {f: estacoes_barra(p, f, rod) for f in p.sap.barras}
        assert "_estacoes" not in rod.__dict__                              # não montou o índice de todas
        idx = estacoes_por_barra(p, rod)
        assert novas == {f: [dict(x) for x in idx.get(f, ())] for f in p.sap.barras}
        assert estacoes_barra(p, 999, rod) == []


def test_cortante_em_lote_igual_barra_a_barra(tmp_path):
    p, a = _portico(tmp_path)
    aco = p.combos_aco()
    for norma, metodo in (("AISC 360-16", "ASD"), ("AISC 360-16", "LRFD"), ("NBR 8800", "")):
        lote = SG.cortantes_acima(p, list(p.sap.barras), "1a", aco, norma, metodo)
        ref = {}
        for f in p.sap.barras:
            v = SG.cortante(p, f, SG.estacoes_todas(p, f, "1a", aco), norma, metodo)
            if v and v["razao"] > 1.0:
                ref[f] = v
        assert ref and lote == ref and len(ref) < len(p.sap.barras)
        for f, v in lote.items():
            assert type(v["razao"]) is type(ref[f]["razao"]) and type(v["estacao"]) is type(ref[f]["estacao"])
    d = D.diagnosticar(p, a)
    assert any(x["tipo"] == "cortante" for x in d["falhas"])


def test_flechas_com_malha_guardada_iguais_as_de_antes(tmp_path):
    p, _ = _portico(tmp_path)
    for rod in p.rodadas.values():
        assert C.flechas(p, rod) == _flechas_antigo(p, rod)
    assert "_flechas_geo" in p.__dict__
    g = p.__dict__["_flechas_geo"]
    for rod in p.rodadas.values():                                          # 2ª vez: a mesma parte da malha
        assert C.flechas(p, rod) == _flechas_antigo(p, rod)
    assert p.__dict__["_flechas_geo"] is g
    p.atualizar()                                       # edição sem mudar a estrutura (r28): a mesma malha
    rod = p.rodar("C1", "1a", "interno")
    assert C.flechas(p, rod) == _flechas_antigo(p, rod) and p.__dict__["_flechas_geo"] is g
    j = next(iter(p.sap.juntas))
    p.sap.juntas[j] = p.sap.juntas[j] + np.array([0.0, 0.0, 1.0])
    p.atualizar()                                                           # modelo mudou: malha nova, conta nova
    rod = p.rodar("C1", "1a", "interno")
    assert C.flechas(p, rod) == _flechas_antigo(p, rod) and p.__dict__["_flechas_geo"] is not g


def test_candidatos_da_familia_iguais(tmp_path):
    from nucleo.edicao.constantes import FORMAS
    from nucleo.edicao.secoes import catalogo
    p, _ = _portico(tmp_path)
    cat = catalogo()
    for f in p.sap.barras:
        nome, s, cands = SG._familia(p, f)
        fam = cat[nome].get("familia") if nome else None
        forma = str(s.get("Shape", ""))
        assert cands == [k for k, q in cat.items() if "forma" in q and FORMAS.get(q["forma"]) == forma and "A" in q
                         and (fam is None or q.get("familia") == fam)]
        cands.clear()                                                       # quem recebe pode mexer
        assert SG._familia(p, f)[2]


def test_json_sem_coletor_mesmo_resultado_e_religa():
    """Catálogo do SOLIDWORKS lido com o coletor de lixo parado (nucleo.sem_gc): o mesmo dict; o coletor volta ao
    estado de antes, mesmo com erro."""
    import gc
    import json

    import pytest

    from nucleo.sem_gc import sem_gc
    txt = json.dumps({"a": [[1.5, 2.0], [3.25, -4.0]], "b": {"c": "ç"}})

    def ler(t):                                       # como o perfis_sw lê o catálogo
        with sem_gc():
            return json.loads(t)
    assert gc.isenabled() and ler(txt) == json.loads(txt) and gc.isenabled()
    with pytest.raises(ValueError):
        ler("{x")
    assert gc.isenabled()
    gc.disable()
    try:
        with sem_gc():
            pass
        assert not gc.isenabled()                                           # estava desligado: continua
    finally:
        gc.enable()
