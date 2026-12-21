"""Chumbador de catálogo (21/dez): Hilti HIT-HY 200 + HAS-D (ETA-18/0972) verificado pela EN 1992-4 — resistências
conferidas à mão (um chumbador e grupo de 4 com borda), interação, automático (menor tamanho do produto que passa),
avisos do ETA, texto/rótulo com o nome do produto, gravação no .$2k (coluna Produto; arquivo antigo = genérico) e a
verificação com as reações da análise."""
import math
from pathlib import Path

import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_en1992 as E
from nucleo import modelador as M
from nucleo.projeto import Projeto

HASD = "hilti-has-d"


def test_catalogo_hilti_has_d_dados_do_eta():
    assert K.tamanhos(HASD) == ("M12", "M16", "M20")
    it = K.item(HASD, "M16")
    assert (it["hef"], it["nrks"], it["nrkp_cr"], it["nrkp_ucr"]) == (125, 111, 48.1, 68.8)
    assert (it["vrks"], it["g_msv"], it["k8"], it["g_mc"], it["g_inst"]) == (63, 1.25, 2.0, 1.5, 1.0)
    assert K.classe(HASD, 25) == ("C20/25", "psi20") and K.psi_c(HASD, "M16", 35) == 1.22   # degrau: C30/37
    assert K.psi_c(HASD, "M16", 60) == 1.58
    with pytest.raises(ValueError):
        K.familia("bandeirante-cb")                 # só dimensões, sem resistência: fora do catálogo verificável


def test_um_m16_fissurado_c20_conferido_a_mao():
    """1 × HAS-D M16, C20/25 (fck 20) fissurado, longe de bordas, ha 300 mm; tração de cálculo 30 kN.
    Aço:        NRd,s = NRk,s/γMs,N = 111/1,5 = 74,0 kN
    Aderência:  NRd,p = NRk,p,cr·ψc/(γc·γinst) = 48,1·1,0/(1,5·1,0) = 32,07 kN (n = 1: ψg = Ap/A0 = ψs = ψec = 1;
                ψre = 0,5 + 125/200 > 1 → 1)
    Cone:       NRd,c = kcr·√fck·hef^1,5/γMc = 7,7·√20·125^1,5/1,5 = 32,08 kN
    → governa a aderência: 30/32,07 = 0,936. Corte 20 kN sozinho: VRd,s = k7·V0Rk,s/γMs,V = 63/1,25 = 50,4 kN;
    pry-out = k8·min(NRk,c; NRk,p)/γMc = 2·48,1/1,5 = 64,13 kN."""
    ch = CH.normalizar({"produto": HASD, "d": "M16", "linhas": 1, "colunas": 1, "fc": 20, "ha": 300})
    assert ch["hef"] == 125.0 and ch["tipo"] == "pos"
    assert CH.texto(ch) == "1 × Hilti HAS-D M16 (HIT-HY 200), hef 125 mm — químico"
    f = A.forcas(ch, [0, 0, -30e3, 0, 0, 0])
    rd = E.resistencias(ch, f)
    assert rd["aco_tracao"] == pytest.approx(74.0e3)
    assert rd["pullout"] == pytest.approx(32.067e3, rel=1e-4)
    assert rd["cone"] == pytest.approx(7.7 * math.sqrt(20) * 125 ** 1.5 / 1.5) and rd["cone"] == pytest.approx(32.08e3,
                                                                                                             rel=1e-3)
    assert rd["fendilhamento"] is None and rd["borda"] is None                 # fissurado e sem borda
    r = E.razoes(ch, f)
    assert r["pullout"] == pytest.approx(30 / 32.0667, rel=1e-4) and r["interacao"] is None
    res = CH.verificar(ch, [("C1", [0, 0, -30e3, 0, 0, 0], 1.0)])
    assert res["governa"] == "pullout" and res["razao"] == pytest.approx(0.9356, abs=1e-4)
    assert "aderência" in CH.rotulo_governa({**res, "ch": ch}) and "7.2.1.6" in CH.rotulo_governa({**res, "ch": ch})
    rd = E.resistencias(ch, A.forcas(ch, [20e3, 0, 0, 0, 0, 0]))
    assert rd["aco_corte"] == pytest.approx(50.4e3) and rd["pryout"] == pytest.approx(2 * 48.1e3 / 1.5)


def test_grupo_de_4_nao_fissurado_com_borda():
    """4 × HAS-D M16 200 × 200 mm, C30/37 (fck 30) não fissurado, borda a 150 mm (lado +X), ha 300 mm.
    Reação: corte 20 kN em X e arrancamento 40 kN → 10 kN em cada chumbador (todos tracionados), 5 kN de corte."""
    ch = CH.normalizar({"produto": HASD, "d": "M16", "fc": 30, "fissurado": False, "borda": 150, "ha": 300})
    f = A.forcas(ch, [20e3, 0, -40e3, 0, 0, 0])
    rd = E.resistencias(ch, f)
    hef, c, s = 125.0, 150.0, 200.0
    # cone: scr = 375, ccr = 187,5; Ac = (187,5 + 150 + 200)·(375 + 200); ψs = 0,7 + 0,3·150/187,5 = 0,94
    Ac = (187.5 + c + s) * (375 + s)
    assert rd["cone"] == pytest.approx(11.0 * math.sqrt(30) * hef ** 1.5 * Ac / 375 ** 2 * 0.94 / 1.5)
    # aderência: N0 = 68,8·1,22; scr,Np = min(7,3·16·√τucr; 3hef) com τucr = 68 800/(π·16·125) = 10,95 → 375
    n0 = 68.8e3 * 1.22
    tau, tau_c = n0 / (math.pi * 16 * hef), 11.0 / (math.pi * 16) * math.sqrt(hef * 30)
    psi0 = max(1.0, 2.0 - (tau / tau_c) ** 1.5)                               # √4 − (√4 − 1)·(τ/τc)^1,5
    psi_g = max(1.0, psi0 + math.sqrt(s / 375) * (1 - psi0))
    assert E.scr_np(ch) == pytest.approx(375.0)
    assert rd["pullout"] == pytest.approx(n0 * psi_g * Ac / 375 ** 2 * 0.94 / 1.5)
    # fendilhamento (não fissurado, c = 150 < 1,2·ccr,sp): ha ≥ h = 250 → casos 1 e 2 da espessura padrão
    caso1 = 50e3 * (187.5 + c + s) * (375 + s) / 375 ** 2 * 0.94
    caso2 = 68.8e3 * (250 + c + s) * (500 + s) / 500 ** 2 * (0.7 + 0.3 * c / 250)
    assert rd["fendilhamento"] == pytest.approx(max(caso1, caso2) / 1.5)
    # borda (7.2.2.5): fila perto (c1 = 150) e fila longe (c1 = 350), cada uma com todo o corte; k9 = 2,4
    def vrk(c1):
        a, b = 0.1 * (125 / c1) ** 0.5, 0.1 * (18 / c1) ** 0.2
        v0 = 2.4 * 18 ** a * 125 ** b * math.sqrt(30) * c1 ** 1.5
        return (min(s, 3 * c1) + 3 * c1) * min(1.5 * c1, 300) / (4.5 * c1 ** 2) * max(1, math.sqrt(1.5 * c1 / 300)) * v0
    assert rd["borda"] == pytest.approx(min(vrk(150), vrk(350)) / 1.5)
    r = E.razoes(ch, f)
    bn = max(r["cone"], r["pullout"], r["fendilhamento"])
    bv = max(r["borda"], r["pryout"])
    assert r["interacao"] == pytest.approx(max((10e3 / 74e3) ** 2 + (5e3 / 50.4e3) ** 2, bn ** 1.5 + bv ** 1.5))
    assert all(v is not None for k, v in r.items())


def test_automatico_menor_tamanho_do_produto_e_nada_passa():
    base = {"produto": HASD, "d": "M12", "linhas": 1, "colunas": 1, "fc": 25, "ha": 400, "auto": True}
    esc, res = CH.automatico(CH.normalizar(base), [("C1", [0, 0, -30e3, 0, 0, 0], 1.0)])
    assert esc["d"] == "M16" and esc["hef"] == 125.0 and res["razao"] <= 1.0       # M12: NRd,p = 22,9 kN < 30
    assert CH.verificar(CH.normalizar({**base, "auto": False}), [("C1", [0, 0, -30e3, 0, 0, 0], 1.0)])["razao"] > 1
    esc, res = CH.automatico(CH.normalizar(base), [("C1", [0, 0, -500e3, 0, 0, 0], 1.0)])
    assert esc["d"] == "M20" and res["razao"] > 1.0                                 # nada passa: o maior


def test_normalizar_avisos_do_eta_e_rotulo():
    with pytest.raises(ValueError):
        CH.normalizar({"produto": HASD, "d": "M24"})                            # tamanho que não existe
    with pytest.raises(ValueError):
        CH.normalizar({"produto": "nao-existe"})
    assert CH.normalizar({"produto": HASD, "d": "M24", "auto": True})["d"] == "M12"
    ch = CH.normalizar({"produto": HASD, "d": "M20", "sx": 50, "sy": 300, "borda": 60, "ha": 200, "fc": 15})
    av = CH.avisos_geometria(ch)
    assert any("smin = 80 mm" in a for a in av) and any("cmin = 80 mm" in a for a in av)
    assert any("hmin = 230 mm" in a for a in av) and any("fora do ETA" in a for a in av)
    assert any("não informada" in a for a in CH.avisos_geometria(CH.normalizar({"produto": HASD})))
    r = {"ch": CH.normalizar({"produto": HASD, "d": "M16"}), "razao": 0.5, "governa": "cone"}
    assert CH.rotulo_vista(r) == "4×HAS-D M16 hef 125 — 0,50"


def _coluna(tmp_path, ch):
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W")
    M.definir_apoio(m, a, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", b, (10e3, 0, 20e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    CH.definir(m, a, ch)
    m.arquivo = str(tmp_path / "pilar.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m), a


def test_gravado_no_2k_e_arquivo_antigo_e_generico(tmp_path):
    from nucleo.conversor_sap import ler_sap
    p, a = _coluna(tmp_path, {"produto": HASD, "d": "M20", "sx": 300, "sy": 300, "auto": True})
    M.escrever_s2k(p.sap, tmp_path / "v.$2k")
    assert ler_sap(tmp_path / "v.$2k").chumbadores == {a: CH.normalizar(p.sap.chumbadores[a])}
    linhas = CH.linhas_s2k(p.sap, str)
    assert linhas[0]["Produto"] == HASD
    del linhas[0]["Produto"]                                                     # arquivo de antes de 21/dez
    assert CH.ler_s2k(linhas, int)[a]["produto"] is None


def test_resultado_da_analise_com_produto_tabela_log_e_relatorio(tmp_path):
    p, a = _coluna(tmp_path, {"produto": HASD, "d": "M12", "sx": 300, "sy": 300, "fc": 30})
    rod = p.rodar("C1", "1a", "interno")
    (r,) = CH.resultados(p, [rod])
    assert r["fator"] == pytest.approx(1.6)
    assert r["texto"] == "4 × Hilti HAS-D M12 (HIT-HY 200), hef 100 mm — químico"
    f = A.forcas(r["ch"], [1.6 * x for x in [-10e3, 0, -20e3, 0, 0, 0]])
    assert r["Vua"] == pytest.approx(f["Vua"], rel=1e-6)
    nome, cols, lin = CH.tabela(p, [rod])
    assert len(cols) == len(lin[0]) and "Fendilhamento" in cols and "EN 1992-4" in lin[0][-2] + " ".join(
        CH.linhas_log(p, [rod]))
    assert any("ETA-18/0972" in t for t in CH.linhas_log(p, [rod]))
    assert "EN 1992-4" in CH.nota_relatorio([r]) and "ACI 318" not in CH.nota_relatorio([r])
