"""Comprimento de flambagem pela análise de flambagem global (opção da verificação, 20/dez):
KL = π·√(E·I/(λ·N)) com λ do 1º modo positivo da mesma combinação. Desligada, nada muda (K = 1, L do objeto)."""
import math

import pytest

from nucleo import modelador as M
from nucleo.normas import kl_global as KG
from nucleo.projeto import Projeto

SEC, L, P = "W200X26.6", 3000.0, 100e3


def _pilar(tmp_path, kl=False, norma="NBR 8800:2008"):
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.secoes[SEC] = M.secao_catalogo(SEC, "A36")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, L)
    M.adicionar_barra(m, a, b, SEC)
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    m.padroes["P"] = M.Padrao("P")
    M.carga_nodal(m, "P", b, [0, 0, -P, 0, 0, 0])
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    m.verificacao = {"Norma": norma, **({"KLGlobal": "Sim"} if kl else {})}
    tmp_path.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "p.$2k"), tmp_path / "trab")
    return pj, pj.verificar_aisc("1a", motor="interno")


def test_balanco_da_kl_igual_a_2L_no_eixo_que_flamba(tmp_path):
    pj, res = _pilar(tmp_path, kl=True)
    r = next(iter(res.values()))
    k = r["detalhes"]["kl_global"]
    s = pj.sap.secoes[SEC]
    lam = pj.rodadas[("C1", "flamb")].modos[0][0]
    assert k["lambda"] == pytest.approx(lam) and k["N"] == pytest.approx(P, rel=1e-6)
    assert k["KL2"] == pytest.approx(2 * L, rel=0.02)                       # pilar em balanço: K = 2
    assert k["KL3"] == pytest.approx(2 * L * math.sqrt(s["I33"] / s["I22"]), rel=0.02)
    _, res1 = _pilar(tmp_path / "b", kl=False)
    r1 = next(iter(res1.values()))
    assert "kl_global" not in r1["detalhes"] and r["razao"] > r1["razao"]   # K = 2 > K = 1


def test_desligada_nao_muda_nada(tmp_path):
    for norma in ("NBR 8800:2008", "AISC 360-16"):
        pj, res = _pilar(tmp_path / norma[:3], kl=False, norma=norma)
        r = next(iter(res.values()))
        from nucleo.normas import NORMAS
        from nucleo.normas.aisc360_16 import Secao
        sec = Secao.do_sap(pj.sap.secoes[SEC])
        assert (sec.kx, sec.ky, sec.kz) == (1.0, 1.0, 1.0)
        assert ("C1", "flamb") not in pj.rodadas
        a36 = pj.sap.materiais["A36"]                                   # A36 do SAP2000 (E 199 948, Fy 248,2)
        ref = NORMAS[norma]["func"](sec, a36["E"], 0.3, a36["Fy"], L, {"C1": [{"x": 0.0, "P": -P, "M2": 0.0, "M3": 0.0,
                                                                          "V2": 0, "V3": 0, "T": 0}]},
                                    r["metodo"])
        assert r["razao"] == pytest.approx(ref.razao, rel=1e-6)


def test_fatores_e_sem_lambda():
    class S:
        Ix, Iy = 4e6, 1e6
    k = KG.fatores(S, 200000, 1000, 2.0, 1e5)
    assert k["KL2"] == pytest.approx(math.pi * math.sqrt(200000 * 1e6 / 2e5)) and k["ky"] == k["kz"]
    assert KG.fatores(S, 200000, 1000, None, 1e5) is None and KG.fatores(S, 200000, 1000, 2.0, -5) is None


def test_detalhe_e_memorial_mostram_lambda_e_kl(tmp_path):
    from nucleo.detalhes_verificacao import parcelas_norma
    pj, res = _pilar(tmp_path, kl=True)
    r = next(iter(res.values()))
    nomes = [e[0] for e in parcelas_norma(r)["entradas"]]
    assert any(n.startswith("λ") for n in nomes) and any("KL2" in n for n in nomes) and "L do objeto (K = 1)" in nomes

    class Doc:
        def __init__(self):
            self.txt = []

        def par(self, t, **_):
            self.txt.append(t)

        def eq(self, t, s=""):
            self.txt.append(t + s)
    from nucleo.memoria_calculo.detalhes import detalhe_barra
    d = Doc()
    detalhe_barra(d, pj, next(iter(res)), r)
    tudo = "\n".join(d.txt)
    assert "flambagem global" in tudo and "K.L2 = pi*sqrt" in tudo and "K = 1: L = 3000 mm" in tudo


def test_lz_fixo_nos_fatores():
    from types import SimpleNamespace
    from nucleo.normas.kl_global import fatores
    sec = SimpleNamespace(Ix=1e6, Iy=2e5)
    k = fatores(sec, 200000.0, 500.0, 3.86, 70.9e3, lz=500.0)
    assert k["kz"] == 1.0 and k["Lz"] == 500.0 and k["ky"] > 1
    assert fatores(sec, 200000.0, 500.0, 3.86, 70.9e3)["kz"] == k["ky"]


def test_lz_do_modelo():
    from types import SimpleNamespace
    from nucleo.normas import opcoes_do_modelo
    assert opcoes_do_modelo(SimpleNamespace(verificacao={"Lz": "500"}))["lz"] == 500.0
    assert "lz" not in opcoes_do_modelo(SimpleNamespace(verificacao={}))
