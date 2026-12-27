"""Erros-36: forças/tensões de área com modificadores, eixo local girado, flexão do Shell-Thin e WeightMod como no
SAP2000 26 (testes/bateria_sap_erros36 → erros36_sap.json; quadrado de 1 m, um elemento Shell-Thin, chapa de 10 mm).

Antes: (1) a rigidez usava a D modificada e as tensões não — σ11 1,958 contra 1,000 do SAP2000 (f11 0,5); (2) o
ângulo do eixo local da área (AREA LOCAL AXES) não girava os modificadores — deslocamentos no plano até 38 % fora;
(3) m11, m22, m12 só davam aviso (Shell-Thin: placa DKQ, a regra da membrana a 3e-7); (4) o peso próprio da área
ignorava o WeightMod (×2 nas reações); (5) o M12 da DKQ era o do ponto (0, 0): 8 % acima do SAP2000, que mostra a
média dos pontos de Gauss. Os momentos do programa têm o sinal oposto ao do SAP2000 (topo = σ + 6M/t²)."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros36_sap.json").read_text(encoding="utf-8"))
CH = ("s11", "s22", "s12", "m11", "m22", "m12")


def _rodar(nome, tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros36 import TENS, modelo_tens
    mod, ang = TENS.get(nome, ([1.0] * 8 + [0.3, 0.5], 0.0))
    m, ids = modelo_tens(nome)
    a = m.areas[list(m.areas)[0]]
    if mod:
        a["mod"] = list(mod)
    if ang:
        a["ang"] = ang
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    r = pj.rodar("DEAD", "1a", "interno")
    return pj, ids, r


def _area(of, ang):
    """σ e M do programa (eixos do elemento = X, Y no quadrado) nos eixos da área girados de ang; M com o sinal do
    SAP2000."""
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    def rot(a, b, t):
        return [a * c * c + b * s * s + 2 * t * c * s, a * s * s + b * c * c - 2 * t * c * s,
                (b - a) * c * s + t * (c * c - s * s)]
    return rot(*of[:3]), [-x for x in rot(*of[3:])]


def _sap(nome):
    F = SAP[nome]["forcas"]
    return ([np.mean([x[k] for x in F]) / 10.0 for k in ("F11", "F22", "F12")],
            [np.mean([x[k] for x in F]) for k in ("M11", "M22", "M12")])


@pytest.mark.parametrize("nome", ["tens_mod", "tens_mod_ang", "tens_flex", "tens_quad"])
def test_forcas_e_deslocamentos_iguais_aos_do_sap2000(nome, tmp_path):
    """tens_quad (sem modificador, quadrilátero torto): a membrana como o SAP2000 = média dos pontos de Gauss do campo
    com os giros (sem a bolha) — o centro do Q4 dava σ11 12 % acima; eixos do elemento (1º lado) girados para X."""
    from testes.bateria_sap_erros36 import TENS
    pj, ids, r = _rodar(nome, tmp_path)
    assert not any("modificadores" in str(a) for a in pj.sap.avisos)        # Thin: m11..m12 usados, v13/v23 sem efeito
    cs = pj.cascas("DEAD", r)
    ang = TENS[nome][1] - (math.degrees(math.atan2(500.0, 6000.0)) if nome == "tens_quad" else 0.0)
    sig, mom = _area([float(cs[k][0]) for k in CH], ang)
    ss, ms = _sap(nome)
    assert sig == pytest.approx(ss, abs=2e-3)               # F do SAP2000 com 2 casas (N/mm) ÷ t
    assert mom == pytest.approx(ms, abs=0.02)
    from testes.bateria_sap_util import resultados_of
    of = resultados_of(pj.sap, tmp_path / "x")["desloc"]
    for k, i in enumerate(ids):
        assert of[pj.sap.nome_junta(i)] == pytest.approx(SAP[nome]["desloc"][str(k)], abs=2e-6, rel=1e-5)


@pytest.mark.parametrize("nome", ["tens_mod_ang", "tens_quad"])
def test_lote_igual_ao_elemento(nome, tmp_path):
    """casca_tensoes (o lote do desenho) = Projeto.cascas (elemento a elemento) bit a bit: com modificador (um a um) e
    a média dos Gauss com o giro (no lote)."""
    from nucleo.casca_tensoes import cascas
    pj, _, r = _rodar(nome, tmp_path)
    a, b = pj.cascas("DEAD", r), cascas(pj, "DEAD", r)
    for k in CH + ("vm",):
        assert float(a[k][0]) == float(b[k][0])


def test_placa_dkq_com_modificadores_de_flexao():
    """K 12 × 12 da placa Shell-Thin com m11 .4, m22 .6, m12 .8 (e girada de 30°) = a do SAP2000; v13/v23 sem efeito."""
    from nucleo.casca_dkq import placa_dkq
    from nucleo.casca_formulacao import d_flexao
    for nome in ("placa_fina_mod", "placa_fina_mod_ang", "placa_fina_ang"):
        d = SAP[nome]
        xy = np.array(d["xy"]) - np.array(d["xy"]).mean(axis=0)
        xyz = np.c_[xy, np.zeros(4)]
        mod, ang = d["mod"] or [1.0] * 10, math.radians(d["ang"])
        c = {"E": 200000.0, "nu": 0.3, "t": 10.0, "modf": (*mod[3:6], math.cos(ang), math.sin(ang), 0.0)}
        K, Ks = placa_dkq(xy, 200000.0, 0.3, 10.0, d_flexao(xyz, c)), np.array(d["K"])
        assert np.abs(K - Ks).max() <= 1e-6 * np.abs(Ks).max()


def test_peso_proprio_com_weightmod(tmp_path):
    from testes.bateria_sap_util import resultados_of
    pj, ids, _ = _rodar("peso_mod", tmp_path)
    of = resultados_of(pj.sap, tmp_path / "x")["reacoes"]
    for k, i in enumerate(ids):
        assert of[pj.sap.nome_junta(i)][2] * 1e3 == pytest.approx(SAP["peso_mod"]["reacoes"][str(k)][2], abs=0.01)


def test_angulo_da_area_volta_do_s2k(tmp_path):
    """AREA LOCAL AXES gravada como o SAP2000 26 a grava (Area, Angle, AdvanceAxes) e lida de volta."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    pj, _, _ = _rodar("tens_mod_ang", tmp_path)
    assert pj.sap.areas[1]["ang"] == 30.0
    T = ler_tabelas(escrever_s2k(pj.sap, tmp_path / "de_novo.$2k"))
    (r,) = T["AREA LOCAL AXES ASSIGNMENTS 1 - TYPICAL"]
    assert float(r["Angle"]) == 30.0 and r["AdvanceAxes"] == SAP["tens_mod_ang"]["eixos"][0]["AdvanceAxes"]


def test_tabela_de_eixos_gravada_pelo_programa_no_sap2000():
    """bateria_sap_erros36 "ang_s2k": ângulo e modificadores só no .$2k gravado pelo programa (sem a OAPI) → o
    SAP2000 26 dá os mesmos deslocamentos do caso feito pela OAPI."""
    assert SAP["ang_s2k"]["desloc"] == SAP["tens_mod_ang"]["desloc"]


def test_gravidade_da_area_com_weightmod():
    """AREA LOADS - GRAVITY × WeightMod (bateria_sap_erros36 "grav_mod": Σ reações = ½ γ·t·A, como o peso próprio).
    Antes a gravidade ficava sem o modificador (o dobro)."""
    from nucleo.sap.cargas_extra_sap import ler
    from testes.bateria_sap_erros36 import modelo_tens
    m, _ = modelo_tens("grav_mod")
    T = {"AREA LOADS - GRAVITY": [{"Area": "1", "LoadPat": "DEAD", "CoordSys": "GLOBAL", "MultiplierX": 0.0,
                                   "MultiplierY": 0.0, "MultiplierZ": -1.0}],
         "AREA STIFFNESS MODIFIERS": [{"Area": "1", **{c: 1.0 for c in ("f11", "f22", "f12", "m11", "m22", "m12", "v13",
                                                                        "v23", "MassMod")}, "WeightMod": 0.5}]}
    ler(m, T, lambda x: int(float(x)), lambda t: None)
    (c,) = m.padroes["DEAD"].areas
    assert c.q * 1e6 == pytest.approx(sum(r[2] for r in SAP["grav_mod"]["reacoes"].values()), abs=0.05)


def test_temperatura_com_modificadores_de_membrana(tmp_path):
    """bateria_sap_erros36 "temp_mod": ΔT 10 °C no quadrilátero torto preso com f11 .5, f22 .7, f12 .3 — a força
    térmica do SAP2000 usa a D modificada, como a K·d_livre do programa (reações a 6 algarismos)."""
    from testes.bateria_sap_erros36 import MEMB, modelo_tens
    from testes.bateria_sap_util import resultados_of
    m, ids = modelo_tens("temp_mod")
    m.areas[list(m.areas)[0]]["mod"] = list(MEMB)
    of = resultados_of(m, tmp_path)["reacoes"]
    for k, i in enumerate(ids):
        sap = SAP["temp_mod"]["reacoes"][str(k)][:2]
        assert np.array(of[m.nome_junta(i)][:2]) * 1e3 == pytest.approx(sap, rel=1e-6)
