"""Cascas automáticas de cantoneira (L), T, U enrijecido (Ue) e perfil soldado (VS) × a barra (beam) do próprio
programa (casca-2, 27/dez). L = 6 m, biapoiada (1 N/mm) e balanço (1 kN na ponta), malha automática. Medido:

| perfil                       | caso      | barra (mm) | casca (mm) | dif.    |
|------------------------------|-----------|------------|------------|---------|
| L_ANGLE_100x75x10 (z / y)    | biapoiada | −82,86 / −69,66 | −83,05 / −70,45 | +0,2 % / +1,1 % |
| L_ANGLE_100x75x10 (z / y)    | balanço   | −353,3 / −297,2 | −354,4 / −299,8 | +0,3 % / +0,9 % |
| WT100x11                     | biapoiada | −62,11     | −61,92     | −0,3 %  |
| WT100x11                     | balanço   | −264,7     | −263,7     | −0,4 %  |
| VS 300×23 (soldado)          | biapoiada | −2,050     | −2,020     | −1,5 %  |
| VS 300×23 (soldado)          | balanço   | −8,627     | −8,486     | −1,6 %  |
| Ue 150×60×20×2 (lateral, y)  | balanço   | 1969,3     | 1955,2     | −0,7 %  |
| Ue 150×60×20×2 (vertical)    | balanço   | −324,8     | −257,8     | −20,6 % |

- L assimétrica: a casca flete nas duas direções como a barra (I23 do perfil) — z (1 %) e y (1,5 %) conferidos;
- soldado: a superfície média sobrepõe a alma às mesas (o trecho de alma até a linha média da mesa, sem raios) →
  I33 da casca +1,5 % (como o "converter em casca" do SOLIDWORKS); tolerância 2,5 %;
- Ue: o programa (decisão do usuário, erros-11) calcula o Ue como U simples — a casca também (as dobras ficam de
  fora, igual à barra). Carga lateral (no eixo de simetria, sem torção): −0,7 %. Carga vertical no centroide (fora do
  centro de cisalhamento): a barra torce só por St. Venant (J = 699 mm⁴) e a casca tem o empenamento impedido nas
  pontas (seção presa ao nó por corpo rígido) — a casca torce bem menos (−20,6 %; refinar a malha não muda:
  −20,4 % com 7,5 mm). A flecha da casca fica entre a de flexão pura (P·L³/3EI = 196 mm) e a da barra.
"""
import numpy as np
import pytest

from nucleo import casca_conversao as CV
from nucleo import modelador as MD
from nucleo.conversor_sap import montar_mastan
from nucleo.saida_sap import mastan_para_sap6 as S6
from nucleo.solver import resolver_1a_ordem

UE, VS, L, T = "UE150X60X20X2", "VS300X23", "L100X75X10", "WT100X11"
# seções como a biblioteca do SOLIDWORKS as dá (nucleo/perfis_sw) — o catálogo próprio não tem L nem T; Ue e VS pelas
# dimensões (Ue = U simples, como o programa o calcula)
SECOES = {L: {"Shape": "Angle", "t3": 100.0, "t2": 75.0, "tf": 9.5, "tw": 9.5, "Area": 1575.2594491889822,
              "I33": 1545003.5152897222, "I22": 742715.6889509875, "I23": 624803.5950805133,
              "TorsConst": 43877.59458333334, "AS2": 950.0, "AS3": 712.5, "S33Top": 22641.640253623882,
              "S33Bot": 48642.011475629486, "S22Left": 13351.449853703967, "S22Right": 38339.832729483445,
              "Z33": 41308.16149536976, "Z22": 24309.861708814537, "Cw": 0.0, "CGOffset2": -18.237260992716216,
              "CGOffset3": 18.12809261085177},
           T: {"Shape": "Tee", "t3": 103.0, "t2": 102.0, "tf": 8.0, "tw": 6.2, "Area": 1429.8322550222265,
               "I33": 1360825.6955724992, "I22": 709981.3669059663, "TorsConst": 23784.59027733333, "AS2": 638.6,
               "AS3": 680.0, "S33Top": 53758.44793323446, "S33Bot": 17516.934767290768,
               "S22Left": 13921.203272666005, "S22Right": 13921.203272666005, "Z33": 31183.52329774431,
               "Z22": 21840.12926162064, "Cw": 0.0, "CGOffset2": 26.186291217659733, "CGOffset3": 0.0}}


def _secao(m, perfil):
    from nucleo.edicao.secoes import garantir_material, secao_parametrica
    garantir_material(m, "A36")
    if perfil in SECOES:
        m.secoes[perfil] = dict(SECOES[perfil], SectionName=perfil, Material="A36")
    else:
        m.secoes[perfil] = secao_parametrica(perfil, "C" if perfil == UE else "I", "A36",
                                             *((150.0, 60.0, 2.0, 2.0) if perfil == UE else (300.0, 120.0, 6.3, 4.75)))
    return perfil


def _viga(perfil, caso, L=6000.0, F=(0, 0, -1000.0)):
    m = MD.novo_modelo()
    sec = _secao(m, perfil)
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, L, 0, 0)
    f = MD.adicionar_barra(m, a, b, sec)
    m.padroes["DEAD"].peso_proprio = 0.0
    if caso == "bi":
        MD.definir_apoio(m, a, (True, True, True, True, False, False))
        MD.definir_apoio(m, b, (False, True, True, True, False, False))
        MD.carga_distribuida(m, "DEAD", f, "Gravity", 1.0)
    else:
        MD.definir_apoio(m, a, (True,) * 6)
        MD.carga_nodal(m, "DEAD", b, [*F, 0, 0, 0])
    return m, f, b


def _desloc(m, f, b, caso):
    """(u da barra, u da casca) [x, y, z]: ponta do balanço / média da seção do meio do vão."""
    mod, mapa = montar_mastan(m, "DEAD")
    r = resolver_1a_ordem(mod)
    if caso == "bal":
        ub = S6(r.desloc[mapa["juntas"][b] - 1])[:3]
    else:
        g = mapa["barras"][f]["elementos"]
        ub = S6(r.desloc[mod.barras[g[len(g) // 2] - 1].ni - 1])[:3]
    mc = CV.converter(m)
    mod, mapa = montar_mastan(mc, "DEAD")
    r = resolver_1a_ordem(mod)
    if caso == "bal":
        uc = S6(r.desloc[mapa["juntas"][b] - 1])[:3]
    else:
        J = mc.casca_mapa[f]["juntas"]
        uc = np.mean([S6(r.desloc[mapa["juntas"][int(j)] - 1])[:3] for j in J[(J.shape[0] - 1) // 2]], axis=0)
    return np.asarray(ub, float), np.asarray(uc, float)


@pytest.mark.parametrize("perfil,caso,tol", [(L, "bi", 0.01), (L, "bal", 0.01), (T, "bi", 0.01),
                                             (T, "bal", 0.01),
                                             (VS, "bi", 0.025), (VS, "bal", 0.025)])
def test_casca_igual_a_barra(perfil, caso, tol):
    ub, uc = _desloc(*_viga(perfil, caso), caso)
    assert uc[2] == pytest.approx(ub[2], rel=tol)
    if perfil == L:                                # cantoneira: flete também de lado, como a barra
        assert abs(ub[1]) > 0.5 * abs(ub[2]) and uc[1] == pytest.approx(ub[1], rel=0.015)
    else:
        assert abs(uc[1]) < 1e-3 * abs(uc[2])


def test_paredes_l_t_ue():
    m = MD.novo_modelo()
    nomes = {p: [x[0] for x in CV.secao(m.secoes[_secao(m, p)], 1e3)["linhas"]] for p in (L, T, UE)}
    assert nomes[L] == ["aba horizontal", "aba vertical"]
    assert nomes[T] == ["mesa (lado −3)", "mesa (lado +3)", "alma"]
    assert nomes[UE] == ["mesa superior", "mesa inferior", "alma"]             # Ue = U simples (erros-11)


@pytest.mark.parametrize("perfil,tol", [(UE, 0.01), (VS, 0.025)])
def test_carga_lateral_sem_torcao(perfil, tol):
    ub, uc = _desloc(*_viga(perfil, "bal", F=(0, 1000.0, 0)), "bal")
    assert uc[1] == pytest.approx(ub[1], rel=tol)


def test_ue_vertical_empenamento_impedido_entre_flexao_pura_e_barra():
    m, f, b = _viga(UE, "bal")
    ub, uc = _desloc(m, f, b, "bal")
    s = m.secoes[m.barras[f]["secao"]]
    E = m.materiais["A36"]["E"]
    flexao = 1000.0 * 6000.0 ** 3 / (3 * E * s["I33"])
    assert flexao < -uc[2] < -ub[2]
    assert uc[2] / ub[2] == pytest.approx(0.794, abs=0.02)
