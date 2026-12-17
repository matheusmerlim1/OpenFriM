"""Opções a mais da Mão francesa (17/dez, nucleo/mao_francesa_extra.py): várias inclinadas e início afastado da raiz,
pendurais até a inclinada mais alta (ou curtos, fora dela), suporte por cabos até a ancoragem, transversais em
posições dadas por cima/por baixo, diagonais em planta, coluna na raiz e guarda-corpo. Valores genéricos (não os de
nenhum projeto); com os padrões a mão francesa continua a de antes."""
import numpy as np
import pytest

from nucleo import cabos as CB
from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import mao_francesa as MF
from nucleo import trelica3d as T3
from nucleo.modelador import escrever_s2k, novo_modelo

LINHA = {"a": np.array([0.0, 0.0, 3000.0]), "b": np.array([4000.0, 0.0, 3000.0])}


def _t(**par):
    return {**T3.PADRAO, "tipo": MF.TIPO, "nome": "x", "linhas": [], "afastados": True, **par}


def test_padrao_igual_ao_de_antes():
    segs = MF.segmentos(_t(mf_qtd=2, mf_pendurais=2), LINHA)
    assert MF.resumo(segs) == {"viga": 2, "diagonal": 2, "pendural": 4, "transversal": 1}


def test_varias_inclinadas_e_inicio_afastado():
    t = _t(mf_inclinada="cima", mf_inc_ini=500, mf_alturas="800; 1600", mf_pontos="2500; 3800", mf_qtd=1,
           mf_pend_pos="1500; 3000; 3900")
    g = MF.geometria(t, LINHA)
    assert [(H, xe) for H, xe, _ in g["incs"]] == [(800, 2500), (1600, 3800)]
    segs = MF.segmentos(t, LINHA)
    dg = [(a, b) for a, b, p in segs if p == "diagonal"]
    assert len(dg) == 2 and all(np.isclose(a[0], 500) for a, _ in dg)
    pend = sorted(((a, b) for a, b, p in segs if p == "pendural"), key=lambda ab: ab[0][0])
    topo = [max(a[2], b[2]) for a, b in pend]
    # em x = 1500 a mais alta é a 2ª (1600·(1 − 1000/3300) = 1115 acima da viga) — acima da 1ª (480)
    assert topo[0] > 3000 + 1100 and topo[1] < topo[0] and topo[2] < 3000 + 300   # o 3º (fora): montante curto
    with pytest.raises(ValueError, match="mesmo número"):
        MF.geometria(_t(mf_alturas="800; 900", mf_pontos="1000; 2000; 3000"), LINHA)
    with pytest.raises(ValueError, match="encontro"):
        MF.geometria(_t(mf_inc_ini=2000, mf_pontos="1500"), LINHA)


def test_transversais_em_posicoes_dos_dois_lados_e_planta():
    t = _t(mf_qtd=3, mf_dist=700, mf_transv_pos="1000; 2000; 3000", mf_transv_lado="ambos", mf_planta="ambos")
    segs = MF.segmentos(t, LINHA)
    n = MF.resumo(segs)
    assert n["transversal"] == 3 and n["transv_inf"] == 3 and n["planta"] == 2 * 2 and n["planta_inf"] == 2 * 2
    z = {p: {round(q[2]) for a, b, pp in segs if pp == p for q in (a, b)} for p in ("transv_inf", "planta",
                                                                                      "planta_inf")}
    assert max(z["transv_inf"]) < 3000 and min(z["planta"]) > 3000 and max(z["planta_inf"]) < min(z["transv_inf"])
    with pytest.raises(ValueError, match="transversal fora"):
        MF.geometria(_t(mf_transv_pos="4500"), LINHA)


def _modelo(**par):
    m = novo_modelo()
    e = S.esboco_do_modelo(m)
    ln = S.nova_linha(e, LINHA["a"], LINHA["b"])["id"]
    return m, T3.nova(m, MF.TIPO, [ln], afastados=True, **par)


def test_cabos_ate_a_ancoragem():
    m, t = _modelo(mf_suporte="cabos", mf_qtd=2, mf_dist=800, mf_pend_pos="1200; 2600; 3700",
                   mf_cabo_pos="1200; 3700", mf_anc_x=-1500, mf_anc_y=0, mf_anc_z=6000, mf_anc_dz=150,
                   mf_cabo_d=12, mf_ligacao="engaste")
    cab = [f for f in t["barras"] if f in m.barras and m.barras[f].get("cabo")]
    assert len(cab) == 2 * 2 and set(CB.cabos(m)) == set(cab)
    anc = sorted({round(float(m.juntas[m.barras[f]["j"]][2])) for f in cab})
    assert anc == [6000, 6150]
    assert all(all(m.restricoes[m.barras[f]["j"]]) for f in cab)          # ancoragem engastada (olhal)
    assert not any(p == "diagonal" for *_, p in MF.segmentos(t, S.esboco_do_modelo(m)["linhas"][0]))
    assert not LT.grupos_soltos(m)
    T3.editar(m, t["nome"], mf_anc_dz=0.0)                                   # refazer: sem cabos repetidos
    assert len([f for f in t["barras"] if m.barras[f].get("cabo")]) == 4
    with pytest.raises(ValueError, match="ancoragem"):
        MF.geometria(_t(mf_suporte="cabos", mf_cabo_pos="1000"), LINHA)


def test_coluna_e_guarda_corpo():
    m, t = _modelo(mf_qtd=3, mf_dist=900, mf_repetir="esq", mf_inclinada="baixo", mf_altura=900, mf_inc_ini=200,
                   mf_ponto=3000, mf_pendurais=0, mf_transv=0, mf_coluna=1800, mf_n_col=2, mf_gc_h=1100,
                   mf_gc_alt="1100; 550; 100", mf_gc_onde="ambas", mf_gc_recuo=150, mf_balanco=200)
    n = MF.resumo(MF.segmentos(t, S.esboco_do_modelo(m)["linhas"][0]))
    assert n["coluna"] == 3 and n["poste"] == 3 and n["corrimao"] == 3 * 2
    pes = [j for j, r in m.restricoes.items() if any(r)]
    assert len(pes) == 3 and all(np.isclose(m.juntas[j][2], 3000 - 1800) for j in pes)
    assert all(all(m.restricoes[j]) for j in pes)                         # pé engastado: a coluna segura o balanço
    assert any("x2" in m.barras[f]["secao"] for f in t["barras"])
    assert not LT.grupos_soltos(m)
    with pytest.raises(ValueError, match="corrimão"):
        MF.geometria(_t(mf_gc_h=900, mf_gc_alt="1000"), LINHA)


def test_opcoes_gravadas_no_s2k(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m, t = _modelo(mf_suporte="cabos", mf_cabo_pos="1500", mf_anc_z=5000, mf_anc_x=-800, mf_transv_lado="baixo",
                   mf_planta="cima", mf_gc_h=1000, mf_coluna=500, mf_alturas="", mf_inc_ini=100, lig_ext="sim")
    arq = tmp_path / "m.$2k"
    escrever_s2k(m, arq)
    t2 = S.esboco_do_modelo(ler_sap(arq))["trelicas"][0]
    from nucleo.andaime import lista_vaos
    assert lista_vaos(t2["mf_cabo_pos"]) == [1500.0]
    for k in ("mf_suporte", "mf_anc_z", "mf_anc_x", "mf_transv_lado", "mf_planta", "mf_gc_h",
              "mf_coluna", "mf_inc_ini", "lig_ext"):
        assert t2[k] == t[k], k
