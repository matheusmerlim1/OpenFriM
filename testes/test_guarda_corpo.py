"""Guarda-corpo sobre linha (pedido de 22/dez: "adiciona um icone para modelar guarda corpo. seleciona uma linha ...
e ele gera o guarda corpo . com isso pode ajustar tamanho altura, comprimento maximo, pertfil"): postes nas pontas e
nos cantos com vão ≤ máximo (iguais em cada trecho), corrimão/travessas/rodapé nas alturas, afastamento em
esquadria, polilinha aberta e fechada, perfis por papel, pé ligado na barra de baixo, "só como peso" (carga = peso
dos perfis / comprimento da linha, tirada ao refazer/apagar), .$2k e dependência da linha."""
import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import guarda_corpo as GC
from nucleo import guarda_corpo_peso as GCP
from nucleo import modelador as M
from nucleo import trelica3d as T3

L_ = [(0, 0, 0), (5000, 0, 0), (5000, 3000, 0)]
RET = [(0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (0, 2000, 0)]


def _t(**par):
    return {**T3.PADRAO, **GC.PADRAO, "tipo": GC.TIPO, **par}


def _linhas(P, fechada=False):
    n = len(P)
    return GC.cadeias([(P[k], P[(k + 1) % n]) for k in range(n if fechada else n - 1)])


def _feature(P, fechada=False, ret_ids=False, m=None, **par):
    m = m or M.novo_modelo()
    e = S.esboco_do_modelo(m)
    n = len(P)
    ids = [S.nova_linha(e, P[k], P[(k + 1) % n])["id"] for k in range(n if fechada else n - 1)]
    t = T3.nova(m, GC.TIPO, ids, **par)
    return (m, t, ids) if ret_ids else (m, t)


def _xy(segs, papel):
    return sorted({(round(float(a[0])), round(float(a[1]))) for a, b, p in segs if p == papel})


def test_postes_nas_pontas_e_cantos_com_vao_maximo():
    """5 m + 3 m, vão máx. 2 m: 3 vãos de 1667 e 2 de 1500 — 6 postes (o canto conta uma vez)."""
    segs = GC.segmentos_linhas(_t(), _linhas(L_))
    assert _xy(segs, "poste") == [(0, 0), (1667, 0), (3333, 0), (5000, 0), (5000, 1500), (5000, 3000)]
    vaos = [float(np.linalg.norm(b - a)) for a, b, p in segs if p == "corrimao"]
    assert len(vaos) == 5 and max(vaos) <= 2000.0 and sorted({round(v) for v in vaos}) == [1500, 1667]
    assert GC.resumo(segs) == {"poste": 6, "corrimao": 5, "travessao": 5}
    exato = GC.segmentos_linhas(_t(gc_vao=2500.0), _linhas(L_))     # 5000 / 2500 = 2 vãos exatos
    assert _xy(exato, "poste")[:3] == [(0, 0), (2500, 0), (5000, 0)]


def test_alturas_do_corrimao_travessas_e_rodape():
    zs = {p: sorted({round(float(a[2]), 1) for a, b, q in segs if q == p})
          for segs in [GC.segmentos_linhas(_t(gc_h=1200.0, gc_rodape=200.0), _linhas(L_))]
          for p in ("corrimao", "travessao", "rodape")}
    assert zs == {"corrimao": [1200.0], "travessao": [600.0], "rodape": [100.0]}   # rodapé: eixo na metade
    segs = GC.segmentos_linhas(_t(gc_trav="400; 750"), _linhas(L_))
    assert sorted({round(float(a[2])) for a, b, q in segs if q == "travessao"}) == [400, 750]
    assert "travessao" not in GC.resumo(GC.segmentos_linhas(_t(gc_trav="0"), _linhas(L_)))
    postes = [(a, b) for a, b, p in segs if p == "poste"]
    assert all(b[2] - a[2] == pytest.approx(1100.0) and a[2] == 0 for a, b in postes)
    for ruim in ("1100", "abc", "-5"):
        with pytest.raises(ValueError):
            GC.segmentos_linhas(_t(gc_trav=ruim), _linhas(L_))
    with pytest.raises(ValueError):
        GC.segmentos_linhas(_t(gc_rodape=1100.0), _linhas(L_))


def test_afastamento_e_canto_em_esquadria():
    """+200 = esquerda de quem anda de (0,0) para (5000,0) → y = +200; no canto, (4800, 200)."""
    segs = GC.segmentos_linhas(_t(gc_afast=200.0), _linhas(L_))
    ps = _xy(segs, "poste")
    assert (0, 200) in ps and (4800, 200) in ps and (4800, 3000) in ps
    dir_ = _xy(GC.segmentos_linhas(_t(gc_afast=-150.0), _linhas(L_)), "poste")
    assert (0, -150) in dir_ and (5150, -150) in dir_


def test_polilinha_fechada_e_linhas_fora_de_ordem():
    cad = GC.cadeias([(RET[1], RET[2]), (RET[0], RET[1]), (RET[3], RET[0]), (RET[2], RET[3])])
    assert len(cad) == 1 and cad[0][1] and len(cad[0][0]) == 4
    segs = GC.segmentos_linhas(_t(), cad)
    assert GC.resumo(segs)["poste"] == 2 * (2 + 1) and GC.resumo(segs)["corrimao"] == 6
    aberta = GC.cadeias([(L_[2], L_[1]), (L_[0], L_[1])])         # 2ª linha desenhada ao contrário
    assert len(aberta) == 1 and not aberta[0][1] and len(aberta[0][0]) == 3
    assert GC.comprimento(aberta) == pytest.approx(8000.0)


def test_feature_com_os_perfis_escolhidos_e_rotulas():
    m, t = _feature(L_, p_poste="Pipe50STD", p_corrimao="Pipe40STD", p_travessao="TUBO 33.4x3", rotuladas=True,
                    gc_rodape=150.0, p_rodape="CHATA 150x6")
    papeis = {p: set() for p in GC.PAPEIS}
    for f in t["barras"]:
        b = m.barras[f]
        z = sorted((m.juntas[b["i"]][2], m.juntas[b["j"]][2]))
        papeis["poste" if z[1] - z[0] > 1 else "corrimao" if z[0] == 1100 else "travessao" if z[0] == 550
               else "rodape"].add(b["secao"])
    assert papeis["poste"] == {"Pipe50STD"} and papeis["corrimao"] == {"Pipe40STD"}
    assert len(papeis["travessao"]) == 1 and "33.4" in next(iter(papeis["travessao"]))
    assert "CHATA" in next(iter(papeis["rodape"]))
    # postes partidos onde a travessa e o rodapé chegam: 6 × 3 pedaços + 5 vãos × 3 papéis
    assert len(t["barras"]) == 6 * 3 + 5 * 3
    corr = [f for f in t["barras"] if m.barras[f]["secao"] == "Pipe40STD"]
    assert all(m.barras[f].get("rel_i") or m.barras[f].get("rel_j") for f in corr)
    T3.editar(m, t["nome"], rotuladas=False, gc_h=1200.0)
    assert not any(m.barras[f].get("rel_i") for f in t["barras"])
    assert max(c[2] for c in m.juntas.values()) == pytest.approx(1200.0)


def test_pe_do_poste_parte_a_viga_de_baixo_e_apoio():
    m = M.novo_modelo()
    M.importar_linhas(m, [((0, 0, 0), (6000, 0, 0))], _sec(m))
    viga = set(m.barras)
    m, t = _feature([(0, 0, 0), (6000, 0, 0)], m=m)
    na_viga = {m.barras[f][q] for f in m.barras if f not in t["barras"] for q in ("i", "j")}
    pes = {n for n, c in m.juntas.items() if c[2] == 0}
    assert len(m.barras) - len(t["barras"]) == 3 and pes <= na_viga    # viga partida nos 4 postes (3 vãos)
    assert not viga & set(t["barras"]) and not m.restricoes
    T3.editar(m, t["nome"], apoio="rotula")
    assert set(m.restricoes) == pes


def _sec(m):
    from nucleo import trelica_perfis as TP
    return TP.secao(m, "Pipe100STD")


def _carga_total(m, p="DEAD"):
    return sum(q * (b - a) for c in m.padroes[p].barras for a, b, q, _ in c.trechos)


def test_so_peso_carga_na_viga_e_volta_a_estrutura():
    m = M.novo_modelo()
    M.importar_linhas(m, [((0, 0, 0), (3000, 0, 0)), ((3000, 0, 0), (6000, 0, 0))], _sec(m))
    n_viga = len(m.barras)
    m, t = _feature([(0, 0, 0), (6000, 0, 0)], m=m, gc_analise="peso", gc_rodape=150.0)
    assert t["barras"] == [] and len(m.barras) == n_viga
    segs = T3.segmentos(m, t)
    from nucleo.trelica_perfis import secao_dict
    W = sum(GCP.GAMA_ACO * float(secao_dict(m, t[f"p_{p}"])["Area"]) * float(np.linalg.norm(b - a))
            for a, b, p in segs)
    assert t["gc_w"] == pytest.approx(W / 6000.0) and _carga_total(m) == pytest.approx(W)
    assert len(m.padroes["DEAD"].barras) == 2 and t["gc_padrao"] == "DEAD"
    T3.editar(m, t["nome"], gc_h=1200.0)                       # refazer: a carga velha sai, a nova entra
    assert len(m.padroes["DEAD"].barras) == 2 and _carga_total(m) > W
    T3.editar(m, t["nome"], gc_analise="barras")
    assert not m.padroes["DEAD"].barras and t["barras"] and t["gc_cargas"] == ""
    T3.editar(m, t["nome"], gc_analise="peso")                  # a viga partida nos postes volta às 2 barras
    assert len(m.barras) == n_viga and len(m.padroes["DEAD"].barras) == 2
    assert _carga_total(m) == pytest.approx(t["gc_w"] * 6000.0)
    T3.apagar(m, t["nome"])
    assert not m.padroes["DEAD"].barras and {b["secao"] for b in m.barras.values()} == {_sec(m)}


def test_so_peso_trecho_da_barra_nos_e_erro():
    m = M.novo_modelo()
    M.importar_linhas(m, [((-1000, 0, 0), (7000, 0, 0))], _sec(m))
    f = next(iter(m.barras))
    m, t = _feature([(0, 0, 0), (6000, 0, 0)], m=m, gc_analise="peso")
    c = m.padroes["DEAD"].barras[0]
    assert c.barra == f and c.trechos[0][:2] == pytest.approx((1000.0, 7000.0))
    m2 = M.novo_modelo()                                       # sem barra: nós da linha
    M.importar_linhas(m2, [((0, 0, 0), (0, 0, -3000)), ((6000, 0, 0), (6000, 0, -3000))], _sec(m2))
    m2, t2 = _feature([(0, 0, 0), (6000, 0, 0)], m=m2, gc_analise="peso")
    assert len(m2.padroes["DEAD"].nos) == 2 and t2["gc_cargas"].startswith("n:")
    T3.apagar(m2, t2["nome"])
    assert not m2.padroes["DEAD"].nos
    with pytest.raises(ValueError, match="só como peso"):
        _feature([(0, 0, 0), (6000, 0, 0)], gc_analise="peso")


def test_salvar_e_reabrir(tmp_path):
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    M.importar_linhas(m, [((0, 0, 0), (5000, 0, 0))], _sec(m))
    m, t = _feature(L_, m=m, gc_h=1200.0, gc_vao=1800.0, gc_trav="400; 800", gc_afast=50.0, p_poste="Pipe50STD")
    _feature([(0, 0, 0), (5000, 0, 0)], m=m, gc_analise="peso")
    M.escrever_s2k(m, tmp_path / "g.$2k")
    m2 = Projeto.abrir(tmp_path / "g.$2k").sap
    t2, p2 = S.esboco_do_modelo(m2)["trelicas"]
    assert t2["tipo"] == GC.TIPO and t2["gc_trav"] in ("400;800", "400; 800")
    assert (t2["gc_h"], t2["gc_vao"], t2["gc_afast"], t2["p_poste"]) == (1200.0, 1800.0, 50.0, "Pipe50STD")
    assert len(T3.segmentos(m2, t2)) == len(T3.segmentos(m, t)) and sorted(t2["barras"]) == sorted(t["barras"])
    assert p2["gc_analise"] == "peso" and p2["gc_w"] > 0 and p2["gc_cargas"]
    n = len(m2.padroes["DEAD"].barras)
    T3.editar(m2, p2["nome"], gc_h=900.0)                      # reaberto: a carga dele é achada e trocada
    assert len(m2.padroes["DEAD"].barras) == n


def test_dependencia_da_linha():
    from nucleo import dependencias as D
    m, t, ids = _feature(L_, ret_ids=True)
    ln = next(x for x in S.esboco_do_modelo(m)["linhas"] if x["id"] == ids[0])
    item = ("linha", ln.get("esboco", ""), ids[0])
    assert ("trelica", t["nome"]) in [x["item"] for x in D.dependentes(m, item)]
    D.excluir(m, item, "erro")
    assert any(x["item"] == ("trelica", t["nome"]) for x in D.erros(m))
    D.excluir(m, ("trelica", t["nome"]), "dependentes")
    assert not S.esboco_do_modelo(m)["trelicas"] and not m.barras
