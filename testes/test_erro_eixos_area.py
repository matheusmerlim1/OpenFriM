"""Erros-38 (decisão do usuário, 28/dez): tensões e momentos das áreas (S11, S22, S12, M11, M22, M12) nos EIXOS DA
ÁREA, como o SAP2000 — antes saíam nos eixos do ELEMENTO da malha (1º lado), e um elemento girado/torto dava outro
tensor (nucleo/casca_eixos_area).

× SAP2000 26 (testes/bateria_sap_erros38 → erros38_sap.json; ELEMENT FORCES - AREA SHELLS, média dos nós; pior
diferença ÷ maior valor do componente, antes → depois):
- placa girada de 30° em planta ("ax_girada")       135 %  → 0,13 %;
- a mesma com AREA LOCAL AXES de 20° ("ax_ang")       36 %  → 0,11 %;
- elementos tortos ("ax_torta")                       78 %  → membrana 0,1 %; momentos 2,4 % (é a flecha: a placa
  DKQ do programa no quadrilátero torto fica 2,4 % fora da do Shell-Thin do SAP2000 — à parte, não é eixo);
- inclinada ("ax_incl"), parede vertical ("ax_vertical") e placa8: iguais antes e depois (1º lado já horizontal).
Os momentos do programa têm o sinal oposto ao do SAP2000 (topo = σ + 6M/t²), como antes."""
import json
import math
import tempfile
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros38_sap.json").read_text(encoding="utf-8"))
CH = ("s11", "s22", "s12", "m11", "m22", "m12")


def _projeto(m, t):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(m, Path(t) / "m.$2k"), Path(t) / "t")
    return pj, pj.rodar("C1", "1a", "interno")


def _forcas(nome):
    from testes.bateria_sap_erros38 import modelo_eixos
    with tempfile.TemporaryDirectory() as t:
        pj, r = _projeto(modelo_eixos(nome)[0], t)
        cs = pj.cascas("C1", r)
    return {f"{int(a):g}": [float(cs[c][k]) * (10.0 if i < 3 else -1.0) for i, c in enumerate(CH)]
            for k, a in enumerate(cs["area"])}


@pytest.mark.parametrize("nome", ["ax_girada", "ax_ang", "ax_incl", "ax_vertical", "ax_torta", "placa8"])
def test_forcas_de_area_nos_eixos_da_area_iguais_ao_sap2000(nome):
    s, o = SAP[nome]["forcas"], _forcas(nome)
    ref = np.abs(np.array(list(s.values()))).max(axis=0)
    dif = np.array([np.abs(np.array(o[a]) - v) for a, v in s.items()]).max(axis=0) / np.maximum(ref, 1e-9)
    assert dif[:3].max() < 2e-3, dif                                   # F (N/mm): o SAP2000 imprime 2 casas
    assert dif[3:].max() < (3e-2 if nome == "ax_torta" else 1e-3), dif


def test_lote_igual_ao_elemento():
    """casca_tensoes (lote do desenho e das lajes) = Projeto.cascas (um a um), bit a bit, já nos eixos da área."""
    from nucleo.casca_tensoes import cascas
    from testes.bateria_sap_erros38 import modelo_eixos
    with tempfile.TemporaryDirectory() as t:
        pj, r = _projeto(modelo_eixos("ax_torta")[0], t)
        a, b = pj.cascas("C1", r), cascas(pj, "C1", r)
    for k in CH + ("vm", "normal", "normal_topo", "normal_fundo", "normal_meio"):
        assert np.array_equal(a[k], b[k]), k


def _placa_flexao(th: float, ang: float, M0: float = 2000.0, nx: int = 4, ny: int = 2, L=2000.0, B=1000.0):
    """Placa L × B (Shell-Thin) girada de th em planta, momento M0 (N·mm/mm) nas bordas x = 0 e x = L: flexão pura
    (Kirchhoff exato: m_x = M0, m_y = m_xy = 0 nos eixos da placa)."""
    from nucleo.edicao import areas as EA
    from nucleo.edicao import nos_barras as NB
    from testes.bateria_sap_modelos import _base, _combo
    m = _base(0.0)
    EA.definir_secao_area(m, "CH", "casca", "A36", 10.0)
    m.secoes_area["CH"]["sap_tipo"] = "Shell-Thin"
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
    T = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    ids = {(i, j): NB.adicionar_no(m, *map(float, T @ [L * i / nx, B * j / ny, 0.0]))
           for i in range(nx + 1) for j in range(ny + 1)}
    for i in range(nx):
        for j in range(ny):
            k = EA.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "CH")
            if ang:
                m.areas[k]["ang"] = ang
    m.malha_area = 1e6
    for q in ids.values():
        m.restricoes[q] = (False,) * 6
    m.restricoes[ids[0, 0]] = (True, True, True, False, False, False)
    m.restricoes[ids[0, ny]] = (True, False, True, False, False, False)
    m.restricoes[ids[nx, 0]] = (False, False, True, False, False, False)
    ey = T @ [0, 1.0, 0]
    for j in range(ny + 1):
        w = B / ny * (0.5 if j in (0, ny) else 1.0) * M0
        m.padroes["DEAD"].nos += [(ids[nx, j], np.r_[0, 0, 0, w * ey]), (ids[0, j], np.r_[0, 0, 0, -w * ey])]
    m.padroes["DEAD"].peso_proprio = 0.0
    _combo(m, [("DEAD", 1.0)])
    return m


@pytest.mark.parametrize("th, ang", [(30.0, 0.0), (30.0, 30.0), (0.0, 0.0), (-50.0, 10.0)])
def test_flexao_pura_e_wood_armer_contra_a_teoria(th, ang):
    """Momentos conhecidos: nos eixos da área (1 = X + ang) m11 = M0·c², m22 = M0·s², m12 = M0·c·s, c/s do ângulo
    da placa menos o da área. Antes (eixos do elemento, ao longo da placa) saía m11 = M0, m22 = m12 = 0 em qualquer
    caso. Wood–Armer (lajes.momentos_projeto) dos momentos da análise = o da teoria."""
    from nucleo.concreto.lajes import momentos_projeto
    M0 = 2000.0
    with tempfile.TemporaryDirectory() as t:
        pj, r = _projeto(_placa_flexao(th, ang, M0), t)
        cs = pj.cascas("C1", r)
    c, s = math.cos(math.radians(th - ang)), math.sin(math.radians(th - ang))
    teo = {"m11": M0 * c * c, "m22": M0 * s * s, "m12": M0 * c * s}
    for k, v in teo.items():
        assert cs[k] == pytest.approx(np.full(len(cs[k]), v), abs=1e-6 * M0), k
    md, mt = momentos_projeto(cs["m11"], cs["m22"], cs["m12"]), momentos_projeto(*map(np.array, teo.values()))
    for k in md:
        assert md[k] == pytest.approx(np.full(len(md[k]), float(mt[k])), abs=1e-6 * M0), k


def test_laje_de_concreto_girada_wood_armer_nos_eixos_da_area():
    """Laje 6 × 3 m de concreto (120 mm, vigas engastadas, malha de 500 mm) girada de 30° em planta: a armadura das
    direções 1/2 passa a ser X/Y (eixos da área). Antes (eixos do elemento, ao longo da laje): razão 0,200 na
    camada 2_sup (Md 3 358 N·mm/mm); agora 0,2117 na 2_inf (Md 2 437)."""
    from nucleo import modelador as M
    from nucleo.concreto import armadura as AR, lajes as LJ, materiais as MA, secoes as SC
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    nos = [M.adicionar_no(m, c * x - s * y, s * x + c * y, 0) for x, y in ((0, 0), (6000, 0), (6000, 3000), (0, 3000))]
    SC.criar(m, "V", "Rectangular", 200, 400, mat, AR.padrao("viga"))
    fs = [M.adicionar_barra(m, nos[k], nos[(k + 1) % 4], "V") for k in range(4)]
    for n in nos:
        M.definir_apoio(m, n, M.APOIOS["Engaste"])
    ch = LJ.criar(m, 120, mat, barras=fs, malha=500)
    ch["laje"]["armadura"].update({"1_sup": [10.0, 150.0], "2_sup": [10.0, 150.0]})
    M.definir_combinacao(m, "C1", [("DEAD", 1.4)])
    with tempfile.TemporaryDirectory() as t:
        p = Projeto(Path(t) / "l.$2k", Path(t) / "t", m)
        p.rodar("C1", "1a", motor="interno")
        r = LJ.verificar(p, ["C1"])[ch["nome"]]
    assert r["camada"] == "2_inf" and r["razao"] == pytest.approx(0.2117, abs=2e-4)
    assert r["Md"] == pytest.approx(2437.1, rel=1e-3)


def test_parede_de_barra_convertida_tem_o_eixo_1_ao_longo_da_barra():
    """Análise em CASCAS: as paredes das barras convertidas têm eixo1 = "lado" (1º lado = ao longo da barra), não a
    regra do SAP2000 (que daria o eixo 1 horizontal numa alma de pilar)."""
    from nucleo.sap import modificadores_area as MA
    from nucleo.sap.constantes import SAP_PARA_MASTAN

    class _M:
        juntas = {1: (0.0, 0.0, 0.0), 2: (0.0, 0.0, 1000.0), 3: (0.0, 100.0, 1000.0), 4: (0.0, 100.0, 0.0)}
    a = {"nos": [1, 2, 3, 4]}
    assert abs((SAP_PARA_MASTAN.T @ MA.eixo1(_M, a))[2]) < 1e-12                 # SAP2000: horizontal
    assert np.allclose(SAP_PARA_MASTAN.T @ MA.eixo1(_M, dict(a, eixo1="lado")), [0, 0, 1])   # ao longo do pilar
