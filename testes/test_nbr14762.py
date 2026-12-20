"""NBR 14762:2010 como norma selecionável e "NBR 8800 + NBR 14762" (a mais desfavorável) — 20/dez."""
import pytest

from nucleo import modelador as M
from nucleo.normas import NORMAS
from nucleo.normas import nbr8800, nbr14762
from nucleo.normas.aisc360_16 import Secao
from nucleo.projeto import Projeto
from nucleo.trelica_perfis import secao_parametrica

EST = {"C": [{"x": x, "P": -20e3, "M2": 0.0, "M3": 0.3e6} for x in (0.0, 750.0, 1500.0)]}


def _sec(nome):
    return Secao.do_sap(secao_parametrica(nome, "A36"))


def test_u_formado_a_frio_gamas_e_interacao_linear():
    sec = _sec('U 3"x1.1/2"x1/8"')
    r = nbr14762.verificar_barra(sec, 200000, 0.3, 250, 1500, EST)
    d = r.detalhes
    assert r.tipo == "NBR 14762 9.9" and d["compressao"]["gama"] == 1.20 and d["flexao_x"]["gama"] == 1.10
    assert r.razao == pytest.approx(20e3 / -d["Pc"] + 0.3e6 / d["Mcx"], rel=1e-9)
    r88 = nbr8800.verificar_barra(sec, 200000, 0.3, 250, 1500, EST)
    assert -d["Pc"] < -r88.detalhes["Pc"]                       # γ 1,20 e sem Q > 1


def test_cantoneira_e_tubo():
    rl = nbr14762.verificar_barra(_sec('L 2"x3/16"'), 200000, 0.3, 250, 1500, EST)
    assert rl.razao > 0 and rl.detalhes["norma_composto"] == "NBR 14762:2010"
    tubo = Secao.do_sap(secao_parametrica("TUBO 60.3x3.91", "A36"))
    rt = nbr14762.verificar_barra(tubo, 200000, 0.3, 250, 1500, EST)
    assert any("NBR 8800" in a for a in rt.detalhes["avisos"])
    assert rt.razao == pytest.approx(nbr8800.verificar_barra(tubo, 200000, 0.3, 250, 1500, EST).razao)


def test_parede_esbelta_largura_efetiva():
    s = secao_parametrica('U 6"x3"x1/16"', "A36")
    r = nbr14762.verificar_barra(Secao.do_sap(s), 200000, 0.3, 250, 1500, EST)
    assert r.detalhes["compressao"]["Aef"] < s["Area"] and r.detalhes["avisos"]


def test_ambas_reporta_a_mais_desfavoravel_com_as_duas():
    sec = _sec('U 3"x1.1/2"x1/8"')
    r = nbr14762.verificar_ambas(sec, 200000, 0.3, 250, 1500, EST)
    rz = r.detalhes["razoes_normas"]
    assert set(rz) == {"NBR 8800:2008", "NBR 14762:2010"} and r.razao == pytest.approx(max(rz.values()))
    assert r.detalhes["norma_governante"] == max(rz, key=rz.get)


def test_projeto_com_a_norma_nova(tmp_path):
    for norma in ("NBR 14762:2010", "NBR 8800 + NBR 14762"):
        assert norma in NORMAS and NORMAS[norma]["gerar"]
        m = M.novo_modelo()
        m.padroes["DEAD"].peso_proprio = 0.0
        m.secoes["U3"] = secao_parametrica('U 3"x1.1/2"x1/8"', "A36")
        m.secoes["U3"]["SectionName"] = "U3"
        a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1500, 0, 0)
        M.adicionar_barra(m, a, b, "U3")
        M.definir_apoio(m, a, M.APOIOS["Engaste"])
        m.padroes["P"] = M.Padrao("P")
        M.carga_nodal(m, "P", b, [-20e3, 0, -100.0, 0, 0, 0])
        m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
        m.verificacao = {"Norma": norma}
        d = tmp_path / norma[:3] / str(len(norma))
        d.mkdir(parents=True)
        pj = Projeto.abrir(M.escrever_s2k(m, d / "u.$2k"), d / "trab")
        res = pj.verificar_aisc("1a", motor="interno")
        r = next(iter(res.values()))
        assert r["razao"] > 0 and r["norma"] == norma
        from nucleo.detalhes_verificacao import parcelas_norma
        p = parcelas_norma(r)
        assert sum(t["valor"] for t in p["termos"]) == pytest.approx(r["razao"], rel=1e-6)
        if "+" in norma:
            assert sum(e[0].startswith("Razão pela") for e in p["entradas"]) == 2


def _u_comprimido(tmp_path, ver):
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.secoes["U3"] = secao_parametrica('U 3"x1.1/2"x1/8"', "A36")
    m.secoes["U3"]["SectionName"] = "U3"
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1500, 0, 0)
    M.adicionar_barra(m, a, b, "U3")
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    m.padroes["P"] = M.Padrao("P")
    M.carga_nodal(m, "P", b, [-10e3, 0, 0, 0, 0, 0])
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    m.verificacao = {"Norma": "NBR 14762:2010", **ver}
    tmp_path.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "u.$2k"), tmp_path / "trab")
    return next(iter(pj.verificar_aisc("1a", motor="interno").values()))


def test_lz_configuravel_flexo_torcao(tmp_path):
    """Lz = 500 mm (torção travada nos nós soldados): a flexo-torção usa 500 mm, o resto continua com o L da barra;
    com a KL global, Lz fixo também vale (no lugar de Lz = KL2)."""
    r0 = _u_comprimido(tmp_path / "a", {})
    r1 = _u_comprimido(tmp_path / "b", {"Lz": "500"})
    assert r1["detalhes"]["compressao"]["Lz"] == pytest.approx(500.0)
    assert r0["detalhes"]["compressao"]["Lz"] == pytest.approx(1500.0)
    assert r1["razao"] <= r0["razao"] * (1 + 1e-9)
    r2 = _u_comprimido(tmp_path / "c", {"Lz": "500", "KLGlobal": "Sim"})
    assert r2["detalhes"]["kl_global"]["Lz"] == pytest.approx(500.0)
    assert r2["detalhes"]["compressao"]["Lz"] == pytest.approx(500.0)
