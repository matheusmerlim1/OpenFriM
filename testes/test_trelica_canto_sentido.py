"""Treliça (22/dez) — o que faltava para um modelo vindo do SOLIDWORKS virar feature editável sem mudar a análise:
montantes nas pontas opcionais (as pontas ficam para a coluna), U com o nó no canto do dorso (alma toda de um lado
do plano, os dois banzos do mesmo lado ou defasados), deslocamento nos eixos locais por função (U + L com o nó fora
do centroide), giro das diagonais no mesmo sentido ("/" e "\\" com as abas para o mesmo lado) e o composto que se
orienta como a peça-base. Cada caso: gerar → soltar as barras → Combinar em treliça → mesmos sólidos."""
import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import trelica3d as T3
from nucleo import trelica_combinar as C
from nucleo import trelica_geo as TG
from nucleo import trelica_perfis as TP
from nucleo.trelica_s2k import ler_s2k, linhas_s2k
from testes.test_trelica_combinar import U3, soltar, solidos, trelica

U4 = 'U 4"x1.1/2"x1/8"'
WEB = dict(tubos=2, h0=700.0, p_banzo=U4, p_montante=U3, p_diagonal=U3, mont_pontas=False)


@pytest.mark.parametrize("extra", [dict(i_banzo="canto3", g_diagonal=90.0), dict(i_banzo="canto9", g_diagonal=270.0),
                                   dict(i_banzo="cantoA", g_montante=90.0), dict(i_banzo="cantoB"),
                                   dict(l2_banzo=50.8, l3_banzo=2.4, g_diagonal=90.0)],
                         ids=["canto3", "canto9", "cantoA", "cantoB", "local"])
def test_combinar_reproduz_o_original(extra):
    m, t = trelica(6000.0, **WEB, **extra)
    antes, fs = solidos(m, t["barras"]), soltar(m, t)
    r = C.reconhecer(m, fs)
    assert not r["avisos"], r["avisos"]
    assert r["par"]["mont_pontas"] is False and r["par"]["padrao"] == "warren_m"
    t2 = C.combinar(m, fs, r["par"], r["a"], r["b"])
    assert solidos(m, t2["barras"]) == antes


def _lado_banzos(m, t) -> set:
    """Lado (+/−) do plano da treliça (y) onde fica o centro do sólido de cada banzo."""
    from nucleo import perfil_3d as P3
    out = set()
    for f in t["barras"]:
        a, b = m.juntas[m.barras[f]["i"]], m.juntas[m.barras[f]["j"]]
        if abs(a[2] - b[2]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
            anel = np.asarray(P3.solido(m, f)[0][0]) - a
            out.add((round(float(a[2])), bool(anel[:, 1].max() + anel[:, 1].min() > 0)))
    return out


def test_canto_do_dorso_mesmo_lado_ou_defasado():
    m, t = trelica(3000.0, **WEB, i_banzo="canto3")
    assert len({lado for _, lado in _lado_banzos(m, t)}) == 1           # cima e baixo do mesmo lado
    m, t = trelica(3000.0, **WEB, i_banzo="cantoA")
    lados = dict(_lado_banzos(m, t))
    assert len(set(lados.values())) == 2                                 # defasados: um de cada lado


def test_diagonais_com_as_abas_para_o_mesmo_lado():
    """Giro 90° nas diagonais: "/" e "\\" com as abas viradas para o mesmo lado ao longo da treliça."""
    from nucleo import perfil_3d as P3
    m, t = trelica(3000.0, **WEB, g_diagonal=90.0)
    lados = set()
    for f in t["barras"]:
        a, b = np.asarray(m.juntas[m.barras[f]["i"]]), np.asarray(m.juntas[m.barras[f]["j"]])
        if abs(a[0] - b[0]) > 1 and abs(a[2] - b[2]) > 1:                # diagonal
            anel = np.asarray(P3.solido(m, f)[0][0]) - a                     # seção na ponta i, a partir do nó
            lados.add(bool(anel[:, 0].max() + anel[:, 0].min() > 0))         # abas: o lado mais comprido em x
    assert len(lados) == 1


def test_montantes_nas_pontas_opcional_e_gravado():
    def montantes(mp):
        return sum(1 for *_, p in TG.trelica_linha((0, 0, 0), (3000, 0, 0), 2, 0, 700, painel=500, padrao="warren_m",
                                                   mont_pontas=mp) if p == "montante")
    assert montantes(True) == 7 and montantes(False) == 5
    m, t = trelica(3000.0, **WEB, l2_banzo=12.5)
    e = S.esboco_do_modelo(m)
    t2 = ler_s2k(linhas_s2k(e))[0]
    assert t2["mont_pontas"] is False and t2["l2_banzo"] == pytest.approx(12.5)
    assert T3.PADRAO["mont_pontas"] is True                              # arquivos antigos: como antes


def test_composto_se_orienta_pela_peca_base():
    base = {"forma": "C", "x": 0.0, "y": 0.0, "rot": 0, "espelho": False}
    s = {"Shape": "General", "Composto": [base, {"forma": "L", "x": -21.3, "y": 0.0, "rot": 225}]}
    assert TP.forma_orient(s) == "Channel"
    assert TP.forma_orient({**s, "Composto": [{**base, "rot": 90}]}) == "General"   # peça-base girada: não
    assert TP.forma_orient({"Shape": "Angle"}) == "Angle"


# ---- altura a partir do banzo de baixo e "o resto acompanha" (22/dez) -------------------------------------------
def _niveis(m, t) -> list:
    return sorted({round(float(m.juntas[m.barras[f][k]][2]), 1) for f in t["barras"] for k in ("i", "j")})


def test_ref_h_baixo_mantem_o_banzo_de_baixo_na_linha():
    m, t = trelica(3000.0, **WEB, ref_h="baixo")
    assert _niveis(m, t) == [0.0, 700.0]
    T3.editar(m, t["nome"], h0=750.0)
    assert _niveis(m, t) == [0.0, 750.0]                                 # só o de cima sobe


def test_reconhecer_poe_a_linha_no_banzo_de_baixo():
    m, t = trelica(3000.0, **WEB)                                        # gerada no eixo (centro)
    fs = soltar(m, t)
    r = C.reconhecer(m, fs)
    assert r["par"]["ref_h"] == "baixo" and abs(r["a"][2] - (-350.0)) < 1e-6


def test_editar_leva_colunas_e_vizinha_junto():
    """Coluna presa no banzo de cima e treliça vizinha na mesma ponta: ao subir a altura, o nó vai junto (nada
    fica solto no nó antigo) e a vizinha é avisada."""
    from nucleo import modelador as M
    m, t = trelica(3000.0, **WEB, ref_h="baixo")
    e = S.esboco_do_modelo(m)
    ln2 = S.nova_linha(e, (3000, 0, 0), (3000, 3000, 0))
    viz = T3.nova(m, "linha", [ln2["id"]], **{**WEB, "painel": 500.0, "padrao": "warren_m", "pontas": "nenhuma",
                                                 "ref_h": "baixo"})
    topo = M.adicionar_no(m, 3000, 0, 700)                                # ponta comum, banzo de cima
    pe = M.adicionar_no(m, 3000, 0, 2000)
    col = M.adicionar_barra(m, topo, pe, m.barras[t["barras"][0]]["secao"])
    meio = M.adicionar_no(m, 1500, 0, 700)                                # tubo preso no meio do banzo de cima
    tubo = M.adicionar_barra(m, meio, M.adicionar_no(m, 1500, -800, 700), m.barras[t["barras"][0]]["secao"])
    t2 = T3.editar(m, t["nome"], h0=800.0)
    assert t2["_vizinhas"] == [viz["nome"]]
    assert tuple(m.juntas[m.barras[col]["i"]]) == (3000.0, 0.0, 800.0)
    assert tuple(m.juntas[m.barras[tubo]["i"]]) == (1500.0, 0.0, 800.0)
    usados = {m.barras[f][k] for f in m.barras for k in ("i", "j")}
    assert not [j for j in m.juntas if j not in usados]                   # nenhum nó solto
    assert m.barras[tubo]["i"] in {m.barras[f][k] for f in t2["barras"] for k in ("i", "j")}   # ligado à treliça
