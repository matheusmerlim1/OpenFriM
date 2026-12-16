"""Reforço (Gusset do SOLIDWORKS), núcleo (16/dez): canto em L de dois perfis I com tratamento de canto, seleção
pelo nó ou pelas duas barras, posição na seção (mesa de cima/baixo, alma, ambos), forma (triangular, poligonal,
curva, chanfro do canto) e gravar/abrir."""
import numpy as np
import pytest

from nucleo import acessorios as ACC
from nucleo import cantos as K
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo import reforco as RF
from nucleo.esboco_modelo.membros import membro_estrutural

XY = "Plano XY (Z = 0)"
H, BF, TW = 207.0, 133.0, 5.8                     # W200X26.6 (altura, largura da mesa, alma)


def _l_planta(tratamento="esquadria"):
    """Duas vigas W200 em L no plano XY (o plano das barras corta a alma), feitas do esboço, com canto tratado."""
    m = MD.novo_modelo()
    pts = [np.array(p, float) for p in ((0, 0, 0), (2000, 0, 0), (2000, 2000, 0))]
    S.adicionar_linha(m, pts[0], pts[1], XY)
    S.adicionar_linha(m, pts[1], pts[2], XY)
    membro_estrutural(m, [0, 1], "W200X26.6", material="A36")
    no = next(j for j, p in m.juntas.items() if np.allclose(p, pts[1]))
    f1, f2 = sorted(f for f, _ in K.barras_no(m, no))
    if tratamento:
        K.definir(m, S.esboco_do_modelo(m), no, tratamento)
    return m, no, (f1, f2)


def _chapas(m, a):
    return RF.geometria(m, a)["chapas"]


def test_canto_em_l_com_tratamento_cria_o_reforco_e_a_casca():
    """O caso do pedido: canto de dois perfis I em L com meia-esquadria — o reforço existe, tem chapa e casca."""
    for trat in ("esquadria", "topo1", "topo2"):
        m, no, (f1, f2) = _l_planta(trat)
        a = ACC.reforco(m, S.esboco_do_modelo(m), None, [f1, f2], 150.0, 150.0, 8.0)
        assert a["no"] == no
        (anel, vet), = _chapas(m, a)
        assert len(anel) == 3 and np.linalg.norm(vet) == pytest.approx(8.0)
        assert RF.area(anel) == pytest.approx(150 * 150 / 2)
        assert any(x.get("reforco") == a["nome"] for x in m.areas.values())
        assert ACC.triangulo_reforco(m, a)[1].shape == (3, 3)


def test_selecionar_pelo_no_ou_pelas_duas_barras_da_o_mesmo():
    m, no, (f1, f2) = _l_planta()
    e = S.esboco_do_modelo(m)
    a = ACC.reforco(m, e, no, [f1, f2], 200.0, 120.0, 8.0)
    b = ACC.reforco(m, e, None, [f1, f2], 200.0, 120.0, 8.0)       # só as barras: o nó é achado
    assert b["no"] == no and np.allclose(_chapas(m, a)[0][0], _chapas(m, b)[0][0])
    with pytest.raises(ValueError):
        RF.no_comum(m, f1, f1)


def test_no_com_tres_barras_escolhe_as_que_formam_canto():
    """Antes pegava as duas primeiras do nó — podiam ser alinhadas (viga que continua) e o reforço não saía."""
    m, no, (f1, f2) = _l_planta(None)
    g = MD.adicionar_barra(m, no, MD.adicionar_no(m, 3000, 0, 0), m.barras[f1]["secao"])
    assert set(RF.par_no(m, no, [f1, g])) in ({f1, f2}, {g, f2})
    assert f2 in RF.par_no(m, no)


def test_mesa_de_cima_de_baixo_alma_e_ambos():
    m, no, (f1, f2) = _l_planta()
    e = S.esboco_do_modelo(m)
    t = 8.0

    def chapa(pos, lado="meio"):
        a = ACC.reforco(m, e, no, [f1, f2], 150.0, 150.0, t, posicao=pos, lado=lado, nome="R")
        return _chapas(m, a)
    (anel, vet), = chapa("cima")                                # rente à face de cima da mesa de cima
    assert anel[:, 2].min() == pytest.approx(H / 2 - t, abs=0.1) and vet[2] == pytest.approx(t)
    assert np.allclose(anel[0][:2], [2000 - BF / 2, BF / 2], atol=0.5)    # encosta na ponta das mesas
    (anel, vet), = chapa("baixo")
    assert anel[:, 2].min() == pytest.approx(-H / 2, abs=0.1)
    (anel, vet), = chapa("centro")                              # na altura da alma: encosta na alma
    assert anel[:, 2].min() == pytest.approx(-t / 2, abs=0.1)
    assert np.allclose(anel[0][:2], [2000 - TW / 2, TW / 2], atol=0.3)
    (anel, _), = chapa("centro", "positivo")
    assert anel[:, 2].min() == pytest.approx(0.0, abs=0.1)
    ch = chapa("ambos")
    assert len(ch) == 2 and ch[0][0][:, 2].min() < 0 < ch[1][0][:, 2].min()
    k, = [k for k, x in m.areas.items() if x.get("reforco") == "R"]
    assert m.secoes_area[m.areas[k]["secao"]]["espessura"] == pytest.approx(2 * t)   # 2 chapas → casca 2t


def test_forma_poligonal_curva_e_chanfro_mudam_a_geometria():
    m, no, (f1, f2) = _l_planta()
    e = S.esboco_do_modelo(m)

    def contorno(**kw):
        return RF.geometria(m, ACC.reforco(m, e, no, [f1, f2], 300.0, 200.0, 8.0, nome="R", **kw))["contorno"]
    tri = contorno()
    pol = contorno(forma="poligonal", d3=40.0, d4=60.0)          # pontas de tamanhos diferentes
    cur = contorno(forma="curva", d3=40.0, d4=60.0, raio=400.0)
    cha = contorno(forma="poligonal", d3=40.0, d4=60.0, chanfro=20.0)
    assert len(tri) == 3 and len(pol) == 5 and len(cur) > 10 and len(cha) == 6
    assert RF.area(tri) < RF.area(pol) and RF.area(cur) < RF.area(pol)     # a borda curva entra para o canto
    lados = np.linalg.norm(np.roll(pol, -1, axis=0) - pol, axis=1)
    assert 40.0 == pytest.approx(lados[1]) and 60.0 == pytest.approx(lados[3])
    assert RF.area(cha) == pytest.approx(RF.area(pol) - 20 * 20 / 2)
    with pytest.raises(ValueError, match="raio"):
        contorno(forma="curva", d3=40.0, d4=60.0, raio=50.0)
    with pytest.raises(ValueError):
        contorno(forma="poligonal", d3=250.0, d4=60.0)


def test_gravar_e_abrir_mantem_a_forma(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, no, (f1, f2) = _l_planta()
    e = S.esboco_do_modelo(m)
    ACC.reforco(m, e, None, [f1, f2], 250.0, 180.0, 10.0, forma="curva", d3=30.0, d4=45.0, raio=500.0,
                chanfro=15.0, posicao="cima")
    escrever_s2k(m, tmp_path / "r.$2k")
    m2 = ler_sap(tmp_path / "r.$2k")
    a2, = S.esboco_do_modelo(m2)["acessorios"]
    assert (a2["forma"], a2["d3"], a2["d4"], a2["raio"], a2["chanfro"], a2["posicao"]) == \
        ("curva", 30.0, 45.0, 500.0, 15.0, "cima")
    assert np.allclose(RF.geometria(m2, a2)["contorno"], RF.geometria(m, e["acessorios"][0])["contorno"], atol=1e-6)
    assert RF.massa(m2, a2) > 0
