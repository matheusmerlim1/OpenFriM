"""Erros-11 (25/dez; decisão do usuário): U enrijecido (Ue, "PERFIL UDC ENRIJECIDO" do catálogo do SOLIDWORKS) e os U
de contorno especial (canaleta 30×30, "square hss" do SOLIDWORKS marcado como U) calculados como U SIMPLES, sem as
dobras de enrijecimento, como o SAP2000 (que só conhece o U de t3, t2, tf, tw) — na análise, na verificação (todas as
normas: a NBR 14762 também lê só t3, t2, tf, tw), no .$2k e na leitura de arquivos (props_sap.u_pelas_dimensoes, desde
a erros-10). A memória diz que as dobras foram desprezadas (props_sap.nota_dobras, en/es).
Ue × contorno real: A 4–13 % e I22 24–50 % menores; canaleta A −3 %, I22 −7 %; square hss ≤ 4 %.
Barra grega (Fiber) NÃO: como U simples ficaria com mesa (18 mm) mais grossa que larga (13 mm), A +30 % e I33 +101 %
(contra a segurança) — fica com as propriedades do catálogo (NAO_U), como os perfis de mesa inclinada.

SAP2000 26 (instância própria oculta, malha 500 mm, AISC 360-16 ASD pref. 3 = 2,0) no pórtico da erros-10 com cada
perfil (erro_u_enrijecido_sap.json): reações, deslocamentos, esforços e λ ≤ 0,2 %; razões da canaleta e do square hss
≤ 0,05 %. Razões do Ue: eram 10–13 % ABAIXO do SAP2000 — o SAP2000 trata o U fora da biblioteca como SOLDADO na mesa
não compacta (λr = 0,95·√(kc·E/(0,7·Fy)), kc = 4/√(h/tw) — 23,1 × 28,4 no Ue 300); erros-12: igual ao SAP2000 nas
normas AISC/ASD 89/API (test_erro_u_soldado_sap; o galpão, pela NBR, não muda)."""
import json
from pathlib import Path

import pytest

from nucleo.sap import props_sap as P
from testes import bateria_sap_util as BU
from testes.bateria_sap_erros10_u import _portico_u

SAP = json.loads(Path(__file__).with_name("erro_u_enrijecido_sap.json").read_text(encoding="utf-8"))
CAT = SAP.pop("_catalogo")        # entradas da biblioteca do SOLIDWORKS (só dimensões e propriedades, sem contorno)
UE = "PERFIL_ENRIJECIDO_300_x_85_x_25_x_4,76"


@pytest.fixture(autouse=True)
def _perfis_sw(monkeypatch):
    """Os testes rodam sem a biblioteca do SOLIDWORKS desta máquina (conftest): põe as 5 entradas no catálogo."""
    from nucleo.edicao import secoes as S
    original, cat = S.catalogo, dict(S.catalogo(), **CAT)

    def catalogo():
        return cat
    catalogo.cache_info, catalogo.cache_clear = original.cache_info, original.cache_clear
    monkeypatch.setattr(S, "catalogo", catalogo)
    monkeypatch.setattr(S, "entrada", cat.get)


@pytest.mark.parametrize("nome", list(SAP))
def test_analise_igual_ao_sap2000(tmp_path, nome):
    s = SAP[nome]
    of = BU.resultados_of(_portico_u(s["perfil"], s["f"]), tmp_path, True)
    chave, dif, onde = BU.pior(of, s)
    assert dif < 0.002, f"{nome}: {chave} {dif:.3%} em {onde}"


@pytest.mark.parametrize("nome", ["canaleta", "square_hss_u"])
def test_razoes_iguais_ao_sap2000(tmp_path, nome):
    s = SAP[nome]
    of = {"razoes": BU.razoes_of(_portico_u(s["perfil"], s["f"]), tmp_path)}
    dif, onde = BU.diferencas(of, s)["razao"]
    assert dif < 0.0005, f"{nome}: razão {dif:.3%} na barra {onde}"


@pytest.mark.parametrize("nome", ["ue300", "ue150"])
def test_razoes_ue_iguais_ao_sap2000(tmp_path, nome):
    s = SAP[nome]
    of = {"razoes": BU.razoes_of(_portico_u(s["perfil"], s["f"]), tmp_path)}
    dif, onde = BU.diferencas(of, s)["razao"]
    assert dif < 0.0005, f"{nome}: razão {dif:.3%} na barra {onde}"


@pytest.mark.parametrize("nome", ["ue300", "ue150"])
def test_razoes_ue_asd89_api_iguais_ao_sap2000(tmp_path, nome):
    """ASD 89 e API RP 2A: Qs da mesa esbelta do U soldado (Apêndice B5), como o SAP2000 (erro_u_soldado_sap.json;
    antes 1,4–4,4 % abaixo)."""
    from testes import bateria_sap_erros11 as B
    s = SAP[nome]
    for cod, sap in json.loads(Path(__file__).with_name("erro_u_soldado_sap.json").read_text(
            encoding="utf-8"))[nome].items():
        of = B.razoes(_portico_u(s["perfil"], s["f"]), tmp_path / cod.replace(" ", "_"), cod)
        dif, onde = B.pior(of, {b: v["razao"] for b, v in sap.items()})
        assert dif < 0.0005, f"{nome} {cod}: {dif:.3%} na barra {onde}"


def test_ue_como_u_simples_sem_as_dobras():
    from nucleo.edicao.secoes import catalogo, secao_catalogo, secao_parametrica
    s, c = secao_catalogo(UE, "A36"), catalogo()[UE]
    d = secao_parametrica("x", "C", "A36", s["t3"], s["t2"], s["tf"], s["tw"])
    assert all(s[k] == pytest.approx(d[k], rel=1e-12) for k in P.CHAVES_U)
    assert s["Area"] < 0.95 * c["A"] and s["I22"] < 0.8 * c["Iy"]           # as dobras ficaram de fora
    from nucleo.edicao.exportar_sap import secao_para_sap
    x = secao_para_sap("U", dict(s, Perfil=UE))
    assert x["Shape"] == "Channel" and not any(k.endswith("Mod") for k in x)  # o mesmo U simples no SAP2000


def test_barra_grega_fica_com_o_catalogo():
    from nucleo.edicao.secoes import catalogo, secao_catalogo
    n = "Default_SOLIDWORKSDB_FIBER"
    s = secao_catalogo(n, "A36")
    assert not P.elegivel_u(s, n) and s["Area"] == pytest.approx(catalogo()[n]["A"])


def test_nbr14762_le_so_o_u_simples():
    """A NBR 14762 do programa monta as paredes pelas dimensões (t3, t2, tf, tw): o Ue também é o U simples nela."""
    from nucleo.edicao.secoes import secao_catalogo
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.normas.nbr14762 import secao_frio
    sf = secao_frio(Secao.do_sap(secao_catalogo(UE, "A36")))
    assert sorted(p["nome"] for p in sf.composto["paredes"]) == ["alma", "mesa"]   # sem os enrijecedores


def test_nota_da_memoria():
    from nucleo import idioma
    m = _portico_u(UE)
    nota = P.nota_dobras(m)
    assert "dobras de enrijecimento" in nota and "SAP2000" in nota and "(U)" in nota
    assert P.nota_dobras(_portico_u("UPN200")) == ""
    try:
        for cod, palavra in (("en", "lips"), ("es", "labios")):
            idioma.definir(cod)
            assert palavra in idioma.t(nota)
    finally:
        idioma.definir("pt")
