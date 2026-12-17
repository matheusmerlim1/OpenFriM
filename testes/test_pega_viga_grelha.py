"""Grelha trava-viga do Pega viga (pedido de 17/dez — nucleo/pega_viga_grelha.py): padrão neutro (sai igual ao de
antes), encher o trecho (pv_n = 0), ponta própria da fileira de dentro, feixes por papel empilhados para longe da
mesa (seções de N tubos e abraçadeiras alcançando o eixo do feixe, sem atravessar a mesa), longarinas na fileira de
dentro, montantes ao lado da mesa ligados às duas fileiras, "Outras peças" para a Mão francesa ancorar na grelha
(ligação "torre" deixa de cair no apoio), .$2k e análise rodando."""
import numpy as np
import pytest

from nucleo import ligar_tubos as LT
from nucleo import mao_francesa as MF
from nucleo import modelador as M
from nucleo import pega_viga as PV
from nucleo import pega_viga_conf as PVC
from nucleo import pega_viga_grelha as PG
from nucleo import trelica3d as T3

W = "W310X38.7"              # d 310, bf 165, tf 9,65, tw 5,84
D = 48.3
GRELHA = dict(pv_n=0, pv_esp=400.0, pv_ini=2000.0, pv_fim=4000.0, pv_mont_lado="ambos", pv_n_fora=2)


def _viga(apoio=False):
    m = M.novo_modelo()
    f = M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 3000), M.adicionar_no(m, 6000, 0, 3000), M.secao_para(m, W))
    if apoio:
        for n in (m.barras[f]["i"], m.barras[f]["j"]):
            M.definir_apoio(m, n, (True,) * 6)
    return m, f


def _t(m, f, **par):
    return {**T3.PADRAO, **PV.dados_da_barra(m, f), **par, "tipo": PV.TIPO}


def _segs(t, papel=None, fila=None):
    return [(np.array(p), np.array(q), fil) for p, q, pp, fil in PV.geometria(t)["segs"]
            if papel in (None, pp) and fila in (None, fil)]


def test_padrao_neutro():
    """Sem as opções novas (arquivo antigo) e com elas no padrão: a mesma geometria, sem montantes."""
    m, f = _viga()
    velho = {k: v for k, v in _t(m, f).items() if k not in PG.PADRAO}
    assert PV.geometria(velho)["segs"] == PV.geometria(_t(m, f))["segs"]
    assert "montante" not in PV.resumo(_t(m, f)) and PG.d_max(_t(m, f)) is None


def test_encher_o_trecho_e_ponta_da_fileira_de_dentro():
    m, f = _viga()
    t = _t(m, f, pv_n=0, pv_esp=400.0, pv_ini=2000.0, pv_fim=4000.0, pv_proj_dentro=120.0)
    assert PV.geometria(t)["xs"] == pytest.approx([2000.0, 2400.0, 2800.0, 3200.0, 3600.0, 4000.0])
    pontas = sorted({round(v, 2) for p, q, _ in _segs(t, "travessa", "dentro") for v in (p[1], q[1])})
    assert pontas[0] == pytest.approx(-82.5 - 120) and pontas[-1] == pytest.approx(82.5 + 120)
    fora = _segs(t, "travessa", "fora")[0]
    assert (fora[0][1], fora[1][1]) == pytest.approx((-382.5, 382.5))
    with pytest.raises(ValueError, match="dentro não pode ser negativa"):
        PV.geometria({**t, "pv_proj_dentro": -1.0})


def test_feixes_empilhados_secoes_e_abracadeiras():
    """Fileira de fora com 3 tubos e longarina com 2: eixos a N × Ø/2 da mesa; seção de N tubos por papel; cada
    longarina presa em cada transversal, mesmo com os eixos a (3 + 2) × Ø/2."""
    m, f = _viga()
    par = dict(pv_n_fora=3, pv_n_dentro=2, pv_n_long=2)
    z_o, z_i, z_l = PV.geometria(_t(m, f, **par))["zs"]
    assert z_o == pytest.approx(-155 - 3 * D / 2) and z_i == pytest.approx(-155 + 9.65 + 2 * D / 2)
    assert z_l == pytest.approx(-155 - 3 * D - 2 * D / 2)
    t = T3.nova(m, PV.TIPO, [], **PV.dados_da_barra(m, f), **par)
    secs = {}
    for g in t["barras"]:
        if not LT.eh_ligacao(m, g):
            zs = round(float(np.mean([m.juntas[m.barras[g][q]][2] for q in ("i", "j")])) - 3000, 1)
            secs.setdefault(zs, set()).add(m.barras[g]["secao"])
    assert secs[round(z_o, 1)] == {"TUBO 48.3x3.2 x3"} and secs[round(z_i, 1)] == {"TUBO 48.3x3.2 x2"}
    assert secs[round(z_l, 1)] == {"TUBO 48.3x3.2 x2"}
    assert sum(LT.eh_ligacao(m, g) for g in t["barras"]) == 2 * 3 and t["_aviso"] == ""
    with pytest.raises(ValueError, match="pelo menos 1 tubo"):
        PV.geometria(_t(m, f, pv_n_fora=0))


def test_longarinas_na_fileira_de_dentro():
    """Longarinas do lado de dentro da fileira partida (acima dela, pendurado): presas só nos pedaços de dentro — a
    abraçadeira não atravessa a mesa até a fileira de fora; aviso conta as pontas da fileira de dentro."""
    m, f = _viga()
    par = dict(pv_long_pos="dentro", pv_n_long=2, pv_n_fora=3, pv_proj_dentro=250.0)
    t0 = _t(m, f, **par)
    z_o, z_i, z_l = PV.geometria(t0)["zs"]
    assert z_l == pytest.approx(z_i + 3 * D / 2)
    lo = _segs(t0, "longarina")
    assert [round(p[1], 2) for p, _, _ in lo] == [round(-82.5 - 250 + D, 2), round(82.5 + 250 - D, 2)]
    assert {fil for *_, fil in lo} == {"longarina dentro"} and PVC.avisos(t0) == []
    assert any("fora das transversais" in a for a in PVC.avisos({**t0, "pv_long_y": 350.0}))
    t = T3.nova(m, PV.TIPO, [], **PV.dados_da_barra(m, f), **par)
    abr = [g for g in t["barras"] if LT.eh_ligacao(m, g)]
    assert len(abr) == 2 * 3                                   # 2 longarinas × 3 estações, só nos pedaços de dentro
    assert all(min(m.juntas[m.barras[g][q]][2] for q in ("i", "j")) > 3000 + z_i - 1 for g in abr)


def test_montantes_ao_lado_da_mesa():
    """Montantes dos dois lados da alma em cada estação: encostados na ponta da mesa e na transversal (1 Ø ao longo
    da viga), 100 mm além da fileira de fora, 500 mm; sem colisão; presos nas duas fileiras."""
    m, f = _viga()
    t0 = _t(m, f, **GRELHA)
    assert PV.resumo(t0) == {"travessa": 18, "longarina": 2, "montante": 12, "grampos": 12}
    z_o = PV.geometria(t0)["zs"][0]
    mont = _segs(t0, "montante")
    p, q, _ = mont[0]
    assert p[0] == pytest.approx(2000 + D) and abs(p[1]) == pytest.approx(82.5 + D / 2)
    assert p[2] == pytest.approx(z_o - 100) and q[2] - p[2] == pytest.approx(500)
    assert PVC.colisoes(t0) == [] and PVC.avisos(t0) == []
    um = _t(m, f, **{**GRELHA, "pv_mont_lado": "mais", "pv_mont_y": 200.0, "pv_mont_dx": -60.0})
    assert {(round(p[0]), round(p[1])) for p, _, _ in _segs(um, "montante")} == \
        {(x - 60, 200) for x in (2000, 2400, 2800, 3200, 3600, 4000)}
    with pytest.raises(ValueError, match="comprimento maior que zero"):
        PV.geometria({**t0, "pv_mont_L": 0.0})
    t = T3.nova(m, PV.TIPO, [], **PV.dados_da_barra(m, f), **GRELHA)
    abr = [g for g in t["barras"] if LT.eh_ligacao(m, g)]
    assert len(abr) == 12 * 2 + 2 * 6                          # montante × 2 fileiras + longarina × transversal


def test_mao_francesa_ancora_na_grelha():
    """Ligação "torre" da Mão francesa: sem a grelha, nenhuma barra ao alcance (as raízes caem no apoio, com aviso);
    com o Pega viga ("Outras peças"), as raízes se prendem nos tubos dele e a análise roda."""
    from nucleo.projeto import Projeto
    mao = dict(afastados=True, rotuladas=True, mf_comp=1500.0, mf_dir=90.0, mf_ox=3000.0, mf_oy=600.0, mf_oz=2700.0,
               mf_suporte="cabos", mf_anc_x=3000.0, mf_anc_y=600.0, mf_anc_z=6000.0, mf_qtd=2, mf_dist=600.0,
               mf_repetir="centro", mf_pendurais=0, mf_transv=0, mf_ligacao="torre", mf_alcance=300.0, lig_ext="sim")
    m, f = _viga(apoio=True)
    assert "2 raiz(es) sem barra" in T3.nova(m, MF.TIPO, [], **mao)["_aviso"]
    m, f = _viga(apoio=True)
    pv = T3.nova(m, PV.TIPO, [], **PV.dados_da_barra(m, f), **GRELHA, lig_ext="sim")
    t = T3.nova(m, MF.TIPO, [], **mao)
    assert t["_aviso"] == "" and len(m.restricoes) == 2        # só os apoios da viga
    nos_pv = {m.barras[g][q] for g in pv["barras"] if g in m.barras for q in ("i", "j")}
    assert sum(1 for g in t["barras"] if LT.eh_ligacao(m, g) and {m.barras[g]["i"], m.barras[g]["j"]} & nos_pv) >= 2
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    import tempfile
    from pathlib import Path
    d = Path(tempfile.mkdtemp())
    r = Projeto(d / "a.$2k", d / "t", m).rodar("D", "1a", "interno")
    assert np.isfinite(r.final.desloc).all()


@pytest.mark.parametrize("lig", ["rigido", "rotulado"])
def test_salvar_reabrir_e_analise(tmp_path, lig):
    from nucleo import esboco as S
    from nucleo.projeto import Projeto
    m, f = _viga(apoio=True)
    par = {**GRELHA, "pv_long_pos": "dentro", "pv_n_long": 2, "pv_mont_ext": 80.0, "pv_ligacao": lig}
    t = T3.nova(m, PV.TIPO, [], **PV.dados_da_barra(m, f), **par)
    M.escrever_s2k(m, tmp_path / "p.$2k")
    m2 = Projeto.abrir(tmp_path / "p.$2k").sap
    t2 = S.esboco_do_modelo(m2)["trelicas"][0]
    for k, v in par.items():
        assert t2[k] == pytest.approx(v) if isinstance(v, float) else str(t2[k]) == str(v) or float(t2[k]) == v, k
    assert len(T3.segmentos(m2, t2)) == len(T3.segmentos(m, t)) and len(m2.links) == len(m.links)
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    r = Projeto(tmp_path / "a.$2k", tmp_path / "t", m).rodar("D", "1a", "interno")
    assert np.isfinite(r.final.desloc).all() and np.abs(r.final.desloc[:, :3]).max() < 10.0
