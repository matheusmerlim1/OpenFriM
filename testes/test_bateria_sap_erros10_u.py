"""U (Channel) de catálogo fora da biblioteca do SAP2000 com as propriedades das DIMENSÕES, como o SAP2000 (erros-10,
25/dez; decisão do usuário). Antes o programa ficava com as do catálogo (com raios; SOLIDWORKS pelo contorno) e
gravava modificadores no .$2k (JMod 1,1–1,26): a análise batia, mas o SAP2000 dimensiona pelas dimensões — razão do
pórtico de UPE200 1,7 % e do C150 com outro nome 10 % fora (xfail das baterias erros-7/8). Agora
props_sap.u_pelas_dimensoes ao criar do catálogo, ao ler o arquivo (o de antes também), no leitor do SOLIDWORKS, no
.$2k e no dimensionamento: sem modificador, acop = 1.

Bateria (bateria_sap_erros10_u.json, SAP2000 26, instância própria oculta, malha 500 mm, AISC 360-16 ASD com
preferência 3 = 2,0): UPN200, PFC200X90X30 e U152.4X12.2-GERDAU — reações, deslocamentos, esforços, λ e razões.
Não mudam: perfil da biblioteca (FromFile), U de seção própria (paramétrico — o do galpão —, Meus perfis, editado,
composto) e cartola/telha."""
import json
from pathlib import Path

import pytest

from nucleo.sap import props_sap as P
from testes import bateria_sap_erros10_u as B
from testes import bateria_sap_util as BU

SAP = json.loads((Path(__file__).with_name("bateria_sap_erros10_u.json")).read_text(encoding="utf-8"))


@pytest.mark.parametrize("nome", list(B.CASOS))
def test_igual_ao_sap2000(tmp_path, nome):
    of = BU.resultados_of(B.CASOS[nome](), tmp_path, nome in B.FLAMB)
    chave, dif, onde = BU.pior(of, SAP[nome])
    assert dif < 0.005, f"{nome}: {chave} {dif:.3%} em {onde}"


@pytest.mark.parametrize("nome", list(B.RAZOES))
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    of = {"razoes": BU.razoes_of(B.CASOS[nome](), tmp_path)}
    dif, onde = BU.diferencas(of, SAP[nome])["razao"]
    assert dif < 0.005, f"{nome}: razão {dif:.3%} na barra {onde}"


@pytest.mark.parametrize("perfil", ["UPE200", "UPN200", "PFC200X90X30", "U152.4X12.2-GERDAU"])
def test_catalogo_fora_da_biblioteca_pelas_dimensoes(perfil):
    from nucleo.edicao.exportar_sap import secao_para_sap
    from nucleo.edicao.secoes import catalogo, secao_catalogo, secao_parametrica
    s = secao_catalogo(perfil, "A36")
    d = secao_parametrica("x", "C", "A36", s["t3"], s["t2"], s["tf"], s["tw"])
    for k in P.CHAVES_U:
        assert s[k] == pytest.approx(d[k], rel=1e-12), k
    assert s["TorsConst"] != pytest.approx(catalogo()[perfil]["J"], rel=0.05)       # o catálogo era outro
    x = secao_para_sap("U", dict(s, Perfil=perfil))
    assert not any(k in x for k in ("AMod", "A2Mod", "JMod", "I2Mod", "I3Mod"))     # sem modificador no .$2k


def test_biblioteca_e_secao_propria_nao_mudam():
    from nucleo.edicao.secoes import catalogo, secao_catalogo, secao_parametrica
    from nucleo.perfil_editavel import secao as secao_editada
    s = secao_catalogo("C150X12.2", "A36")                         # biblioteca do SAP2000: as tabeladas
    assert s["TorsConst"] == catalogo()["C150X12.2"]["J"] and not P.elegivel_u(s, "C150X12.2")
    for d, b, t in ((101.6, 38.1, 3.175), (76.2, 38.1, 3.175)):    # paramétrico (galpão): já é o das dimensões
        p = secao_parametrica("U 4 x 1/8", "C", "A36", d, b, t, t)
        assert all(P.u_pelas_dimensoes(p, "U 4 x 1/8")[k] == p[k] for k in P.CHAVES_U)
    e = secao_editada("MEU U", "A36", "C", {"d": 150.0, "bf": 60.0, "tf": 8.0, "tw": 5.0})
    assert not P.elegivel_u(e, "MEU U") and P.u_pelas_dimensoes(e, "MEU U") is e
    c = dict(s, Composto=[{}], SectionName="X")
    assert P.u_pelas_dimensoes(c, "X") is c


def test_galpao_de_u_proprio_igual_ao_de_antes(tmp_path):
    """Não regressão: treliça de U paramétrico (como as do galpão) — mesmos resultados com e sem a mudança."""
    from testes.bateria_sap_modelos import trelica_u_param
    depois = BU.resultados_of(trelica_u_param(), tmp_path / "d")
    orig = P.elegivel_u
    try:
        P.elegivel_u = lambda s, nome=None: False
        antes = BU.resultados_of(trelica_u_param(), tmp_path / "a")
    finally:
        P.elegivel_u = orig
    chave, dif, onde = BU.pior(depois, antes)
    assert dif < 1e-9, f"{chave} {dif} em {onde}"


def test_arquivo_de_antes_lido_pelas_dimensoes(tmp_path):
    """Arquivo gravado antes da erros-10 (U de catálogo com as propriedades do catálogo na tabela própria): lido com as
    das dimensões; o C150 com outro nome (sem a biblioteca) também."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.edicao.secoes import catalogo, secao_de_entrada
    from nucleo.projeto import Projeto
    m = B.portico_upn()
    m.secoes["U"] = dict(secao_de_entrada(catalogo()["UPN200"], "U", "A36"), Perfil="UPN200")
    m.secoes["C"] = dict(secao_de_entrada(catalogo()["C150X12.2"], "C150X12.2", "A36"), SectionName="C")
    orig = P.elegivel_u
    try:
        P.elegivel_u = lambda s, nome=None: False                # gravado como antes
        escrever_s2k(m, tmp_path / "antes.$2k")
    finally:
        P.elegivel_u = orig
    lido = Projeto.abrir(str(tmp_path / "antes.$2k"), tmp_path / "t").sap
    for k in ("U", "C"):
        s = lido.secoes[k]
        assert s["TorsConst"] == pytest.approx(P.props_sap(s)["TorsConst"], rel=1e-9) and "JMod" not in s


def test_dimensionamento_pelas_dimensoes():
    from nucleo.edicao.secoes import catalogo, secao_de_entrada
    s = dict(secao_de_entrada(catalogo()["UPE200"], "UPE200", "A36"))
    d = P.de_projeto(s, "UPE200")
    assert d["Z33"] != s["Z33"] and d["TorsConst"] == pytest.approx(P.props_sap(s)["TorsConst"])


def test_nota_da_memoria():
    from nucleo import idioma
    from testes.bateria_sap_modelos import trelica_u_param
    assert P.nota_u(trelica_u_param()) == ""
    nota = P.nota_u(B.portico_upn())
    assert "U" in nota and "dimensões" in nota and "SAP2000" in nota
    try:
        for cod, palavra in (("en", "dimensions"), ("es", "dimensiones")):
            idioma.definir(cod)
            assert palavra in idioma.t(nota)
    finally:
        idioma.definir("pt")


def _marinheiro(perfil):
    """Escada marinheiro pronta com os montantes de U de catálogo fora da biblioteca (degraus RD22 maciços, suportes
    C100X6.7 da biblioteca)."""
    from nucleo import modelos_prontos as MP
    from nucleo.edicao.secoes import secao_catalogo
    m = MP.gerar("marinheiro", {"altura": 6.0, "passo": 0.3, "largura": 0.45, "suportes": 2.0})
    m.secoes[perfil] = dict(secao_catalogo(perfil, "A36"), SectionName=perfil)
    for b in m.barras.values():
        if b["secao"].startswith("BC"):
            b["secao"] = perfil
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [(p, 1.0) for p in m.padroes]}
    return m


@pytest.mark.parametrize("nome, perfil", [("marinheiro_gerdau", "U101.6X8.04-GERDAU"), ("marinheiro_upn", "UPN100")])
def test_escada_marinheiro_de_u_igual_ao_sap2000(tmp_path, nome, perfil):
    """Alvo da erros-10 (λ 108 × 65 com JMod no U do catálogo): agora sem modificador, λ e razões = SAP2000 (≤ 0,5 %;
    o degrau maciço só entra no SAP2000 desde test_erro_barra_macica_sap). Reações/deslocamentos: antes ≤ 2 % (os
    suportes são U da BIBLIOTECA, C100X6.7, com o centro de cisalhamento do SAP2000 2 % mais perto do centroide);
    com o e medido da biblioteca (erros-18, test_erro_centro_cisalhamento_biblioteca) ≤ 0,1 %."""
    sap = SAP[nome]
    of = BU.resultados_of(_marinheiro(perfil), tmp_path / "a", True)
    of["razoes"] = BU.razoes_of(_marinheiro(perfil), tmp_path / "b")
    d = BU.diferencas(of, sap)
    assert max(d[k][0] for k in ("lambda1", "lambda2", "lambda3", "razao")) < 0.005, d
    assert max(v[0] for v in d.values()) < 0.001, d


def test_todos_os_casos_tem_valores_do_sap2000():
    assert set(B.CASOS) <= set(SAP)
    assert all(SAP[c]["lambda"] for c in B.FLAMB) and all(SAP[c]["razoes"] for c in B.RAZOES)
