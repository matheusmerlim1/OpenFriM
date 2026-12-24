"""Combinações geradas por norma (normas/combinacoes.py), presets da aba Norma e comparação entre normas
(nucleo/comparacao.py). Coeficientes conferidos com o texto das normas no acervo do Projeto Uva."""
import pytest

from nucleo import modelador as M
from nucleo.conversor_sap import Padrao, ler_sap
from nucleo.normas import NORMAS, combinacoes as C, gerar_combinacoes
from nucleo.normas import aisc360_16, dnv_c101


def _pads(**tipos):
    return {nm: Padrao(nm, 1.0 if t == "Dead" else 0.0, tipo=t) for nm, t in tipos.items()}


def _conjunto(ger):
    return [dict(c.casos) for c in ger.combos]


PADS = _pads(DEAD="Dead", LIVE="Live", WX="Wind", WY="Wind")


def test_categorias_dos_tipos_do_sap():
    assert [C.categoria(t) for t in ("Dead", "Super Dead", "Live", "Wind", "Wave", "Temperature", "Other")] == \
        ["G", "G", "Q", "E", "E", "T", "Q"]
    assert C.categoria("", 1.0) == "G" and C.categoria("", 0.0) == "Q"       # sem tipo: pelo peso próprio


def test_nbr8800_combinacoes_ultimas_normais():
    """4.7.7.2.1 + Tab. 1 (metálica 1,25; uso 1,50; vento 1,40; favorável 1,00) + Tab. 2 (ψ0 uso 0,7, vento 0,6)."""
    g = gerar_combinacoes("NBR 8800:2008", PADS)
    cs = _conjunto(g)
    assert {"DEAD": 1.25, "LIVE": 1.5} in cs
    assert {"DEAD": 1.25, "LIVE": 1.5, "WX": pytest.approx(0.84)} in cs                # uso principal, vento × ψ0
    assert {"DEAD": 1.25, "LIVE": pytest.approx(1.05), "WX": 1.4} in cs                # vento principal
    assert {"DEAD": 1.0, "LIVE": pytest.approx(1.05), "WX": 1.4} in cs                 # permanente favorável
    assert not any("WX" in c and "WY" in c for c in cs)                                # direções não se somam
    assert len(cs) == 9 and [c.nome for c in g.combos][:2] == ["NBR-01", "NBR-02"]
    assert not any(c.mais_um_terco for c in g.combos)


def test_nbr8800_psi0_escolhido():
    cs = _conjunto(gerar_combinacoes("NBR 8800:2008", PADS, psi0_uso=0.5))
    assert {"DEAD": 1.25, "LIVE": pytest.approx(0.75), "WX": 1.4} in cs


def test_dnv_c101_tabela_1():
    """a) 1,2G + 1,2Q + 0,7E; a) nota 2 com G, Q = 1,0; b) 1,0G + 1,0Q + 1,2E (1,15 desabitada, nota 3)."""
    cs = _conjunto(gerar_combinacoes("DNV-OS-C101 (LRFD)", PADS))
    assert {"DEAD": 1.2, "LIVE": 1.2} in cs
    assert {"DEAD": 1.2, "LIVE": 1.2, "WX": 0.7} in cs
    assert {"DEAD": 1.0, "LIVE": 1.0, "WX": 0.7} in cs
    assert {"DEAD": 1.0, "LIVE": 1.0, "WY": 1.2} in cs and {"DEAD": 1.0, "WY": 1.2} in cs
    cs = _conjunto(gerar_combinacoes("DNV-OS-C101 (LRFD)", PADS, gama_gq_a=1.3, gama_e_b=1.15))
    assert {"DEAD": 1.3, "LIVE": 1.3} in cs and {"DEAD": 1.0, "LIVE": 1.0, "WX": 1.15} in cs


@pytest.mark.parametrize("norma", ["API RP 2A-WSD", "AISC ASD 1989"])
def test_tensoes_admissiveis_sem_fator_e_um_terco_com_ambiental(norma):
    g = gerar_combinacoes(norma, PADS)
    cs = {tuple(sorted(c.casos)): c.mais_um_terco for c in g.combos}
    assert cs[(("DEAD", 1.0), ("LIVE", 1.0))] is False
    assert cs[(("DEAD", 1.0), ("LIVE", 1.0), ("WX", 1.0))] is True
    assert cs[(("DEAD", 1.0), ("WY", 1.0))] is True                                    # sobrecarga mínima
    assert len(cs) == 5 and any("OPERAÇÃO" in a for a in g.avisos)


def test_aisc360_sem_gerador_explica_por_que():
    g = gerar_combinacoes("AISC 360-16", PADS)
    assert not g.combos and "ASCE/SEI 7" in g.avisos[0]


def test_aviso_de_padrao_sem_tipo():
    g = gerar_combinacoes("NBR 8800:2008", {"PP": Padrao("PP", 1.0), "SC": Padrao("SC", 0.0)})
    assert "sem tipo" in g.avisos[0]
    assert {"PP": 1.25, "SC": 1.5} in _conjunto(g)                                     # PP → G (peso próprio)


def test_todas_as_normas_tem_preset():
    for n, e in NORMAS.items():
        assert {"gerar", "prefixo", "majoradas", "tensoes", "parametros"} <= set(e), n
        assert e["metodos"]


def test_dnv_resistencia_nominal_sobre_gama_m():
    """Tab. 2: γm = 1,15 (ULS) → razão = razão com φ = 1/1,15 em tudo."""
    sec = aisc360_16.Secao.do_sap(M.secao_catalogo("W250X32.7", "A36"))
    # M2 não desprezível: a AISC fica na H1.1 (sem a H1.3 que o SAP2000 aplica nos perfis I — nucleo.normas.aisc_h1)
    est = {"C": [{"x": x, "P": -2e5, "V2": 0, "V3": 0, "T": 0, "M2": 4e6, "M3": 3e7} for x in (0, 1500, 3000)]}
    r_uls = dnv_c101.verificar_barra(sec, 2e5, 0.3, 250, 3000, est, "ULS (γm = 1,15)")
    r_als = dnv_c101.verificar_barra(sec, 2e5, 0.3, 250, 3000, est, "ALS (γm = 1,00)")
    r_lrfd = aisc360_16.verificar_barra(sec, 2e5, 0.3, 250, 3000, est, "LRFD")
    assert r_uls.razao == pytest.approx(r_als.razao * 1.15)
    assert r_lrfd.razao == pytest.approx(r_als.razao / 0.9)


def test_tipo_do_padrao_vai_e_volta_no_s2k(tmp_path):
    m = M.novo_modelo()
    m.padroes["WX"] = Padrao("WX", tipo="Wind")
    m.padroes["SC"] = Padrao("SC")
    m2 = ler_sap(M.escrever_s2k(m, tmp_path / "t.$2k"))
    assert m2.padroes["WX"].tipo == "Wind" and m2.padroes["DEAD"].tipo == "Dead" and m2.padroes["SC"].tipo == "Other"


# ---------------------------------------------------------------- várias normas + parecer

@pytest.fixture
def projeto_viga(tmp_path):
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 6000, 0, 0)
    M.adicionar_barra(m, a, b, "W250X32.7")
    M.definir_apoio(m, a, M.APOIOS["Rótula (fixo)"])
    M.definir_apoio(m, b, M.APOIOS["Garfo (U1 U2 U3 R1)"])
    m.padroes["LIVE"] = Padrao("LIVE", tipo="Live")
    m.padroes["WX"] = Padrao("WX", tipo="Wind")
    M.carga_distribuida(m, "DEAD", 1, "Gravity", 4.0)
    M.carga_distribuida(m, "LIVE", 1, "Gravity", 6.0)
    M.carga_distribuida(m, "WX", 1, "Gravity", -2.0)                   # sucção
    m.combos["SERV"] = {"tipo": "Linear Add", "casos": [("DEAD", 1.0), ("LIVE", 1.0)], "aco": "Strength"}
    arq = M.escrever_s2k(m, tmp_path / "v.$2k")
    return Projeto.abrir(arq, tmp_path / "t")


def test_varias_normas_e_parecer(projeto_viga):
    from nucleo.comparacao import verificar_normas
    p = projeto_viga
    normas = ["NBR 8800:2008", "AISC ASD 1989", "DNV-OS-C101 (LRFD)", "AISC 360-16"]
    r = verificar_normas(p, normas, motor="interno")
    for n in normas:
        assert r["normas"][n]["barras"][1]["norma"] == n
    assert r["normas"]["NBR 8800:2008"]["fonte"] == "norma" and "NBR-01" in r["normas"]["NBR 8800:2008"]["combos"]
    assert r["normas"]["AISC 360-16"]["fonte"] == "modelo"                    # sem gerador: combos do modelo
    assert "NBR-01" in p.sap.combos and p.sap.combos["NBR-01"]["aco"] is None   # gravada, sem mudar a marcação
    # NBR: governa 1,25·4 + 1,5·6 = 14 N/mm (a sucção do vento só alivia)
    assert r["normas"]["NBR 8800:2008"]["barras"][1]["combo"] in {c for c in p.sap.combos
                                                                   if dict(p.sap.combos[c]["casos"]) == {"DEAD": 1.25, "LIVE": 1.5}}
    t = r["tabela"][0]
    assert t["barra"] == 1 and set(t["razoes"]) == set(normas) and t["governa"] == max(t["razoes"], key=t["razoes"].get)
    texto = "\n".join(r["parecer"])
    assert "PARECER" in texto and "Norma mais restritiva" in texto and "Bases:" in texto
    # AISC 360-16 ASD com combinação de serviço: coerente, sem aviso
    assert not any("ATENÇÃO" in a for a in r["normas"]["AISC 360-16"]["avisos"])


def test_aviso_quando_combinacao_do_modelo_nao_serve_para_a_norma(projeto_viga):
    from nucleo.comparacao import verificar_normas
    r = verificar_normas(projeto_viga, ["NBR 8800:2008"], motor="interno", fonte="modelo")
    assert any("ATENÇÃO" in a and "de serviço" in a for a in r["normas"]["NBR 8800:2008"]["avisos"])


def test_parecer_divergente():
    from nucleo.comparacao import parecer
    res = {"A": {"barras": {1: dict(razao=1.10, secao="W", combo="c", eq="H1-1a")}, "combos": ["c"], "fonte": "norma",
                 "avisos": [], "metodo": "x"},
           "NBR 8800:2008": {"barras": {1: dict(razao=0.90, secao="W", combo="c", eq="5.5.1.2")}, "combos": ["c"],
                             "fonte": "norma", "avisos": [], "metodo": "y"}}
    NORMAS.setdefault("A", {"nota": "teste"})
    try:
        txt = "\n".join(parecer(res))
    finally:
        NORMAS.pop("A")
    assert "depende da norma" in txt and "reprovada por A 1,100" in txt and "-18 %" in txt


def test_aplicar_combinacoes_marca_so_as_da_norma(projeto_viga):
    from nucleo.comparacao import aplicar_combinacoes
    m = projeto_viga.sap
    g = gerar_combinacoes("API RP 2A-WSD", m.padroes)
    nomes = aplicar_combinacoes(projeto_viga, g, marcar=True)
    assert m.combos["SERV"]["aco"] is None and all(m.combos[n]["aco"] == "Strength" for n in nomes)
    assert m.verificacao["Combos13"] == "; ".join(c.nome for c in g.combos if c.mais_um_terco)


def test_modelo_vazio_grava_e_abre(tmp_path):
    """Achado nos testes das normas (09/dez): projeto novo sem nós, gravado pelo programa, não reabria
    (KeyError 'JOINT COORDINATES')."""
    m = ler_sap(M.escrever_s2k(M.novo_modelo(), tmp_path / "vazio.$2k"))
    assert m.juntas == {} and m.barras == {} and "DEAD" in m.padroes
