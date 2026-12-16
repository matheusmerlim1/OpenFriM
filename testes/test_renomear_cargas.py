"""Renomear padrão de carga, combinação e membro estrutural (perfil) pela árvore — núcleo (pedido de 16/dez): todas as
referências seguem o nome novo (combinações, casos, fonte de massa, fadiga, títulos da vista, barras, esboço,
treliças, cores), o arquivo para o SAP2000 sai com os nomes novos, os resultados passam para o nome novo; nome vazio,
repetido ou reservado é recusado sem mudar nada; DEAD, EN_… e ICAM_… têm nome fixo."""
import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import renomear as R
from nucleo.arvore_modelo import chave_membro
from nucleo.leitor_s2k import ler_tabelas
from nucleo.sap.leitura import ler_sap


def _modelo():
    """Pórtico W150X29.8 com DEAD, LIVE, VENTO; C1 = 1,2 DEAD + 1,6 LIVE; C2 = C1 + VENTO."""
    m = M.novo_modelo()
    n = [M.adicionar_no(m, *p) for p in ((0, 0, 0), (0, 0, 3000), (4000, 0, 3000), (4000, 0, 0))]
    sec = M.secao_para(m, "W150X29.8", "A36")
    fs = [M.adicionar_barra(m, a, b, sec) for a, b in ((n[0], n[1]), (n[1], n[2]), (n[3], n[2]))]
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    m.padroes["VENTO"] = M.Padrao("VENTO", 0.0)
    M.carga_distribuida(m, "LIVE", fs[1], "Gravity", 2.0)
    m.casos["LIVE"] = {"tipo": "LinStatic", "cargas": [("LIVE", 1.0)]}
    M.definir_combinacao(m, "C1", [("DEAD", 1.2), ("LIVE", 1.6)])
    M.definir_combinacao(m, "C2", [("C1", 1.0), ("VENTO", 1.0)])
    m.massa = {"elementos": True, "cargas": [("LIVE", 0.25)]}
    m.fadiga = {"blocos": [("C1", "LIVE", 1000)], "categoria": "E", "barras": {}}
    m.verificacao["Combos13"] = "C1; C2"
    m.titulos_vista = {("Cargas (todas)", "C1"): "Minha C1"}
    m.esboco["linhas"].append({"id": 1, "a": np.zeros(3), "b": np.array([0, 0, 3000.0]), "plano": "SOLIDWORKS",
                               "perfil": sec, "construcao": False, "centro": False})
    m.cores = {"modo": "perfil", "perfil": {sec: "#123456"}, "material": {}, "unica": "#455a64"}
    return m, sec, fs


def test_padrao_renomeado_atualiza_combinacoes_casos_massa_e_fadiga():
    m, _, fs = _modelo()
    ordem = list(m.padroes)
    msg = R.renomear(m, ("padrao", "LIVE"), "SOBRECARGA")
    assert "SOBRECARGA" in msg and list(m.padroes) == [p if p != "LIVE" else "SOBRECARGA" for p in ordem]  # cor = posição
    assert m.padroes["SOBRECARGA"].nome == "SOBRECARGA" and m.padroes["SOBRECARGA"].barras[0].barra == fs[1]
    assert m.combos["C1"]["casos"] == [("DEAD", 1.2), ("SOBRECARGA", 1.6)]
    assert "LIVE" not in m.casos and m.casos["SOBRECARGA"]["cargas"] == [("SOBRECARGA", 1.0)]
    assert m.massa["cargas"] == [("SOBRECARGA", 0.25)] and m.fadiga["blocos"] == [("C1", "SOBRECARGA", 1000)]
    assert R.nova_chave(("padrao", "LIVE"), "SOBRECARGA") == ("padrao", "SOBRECARGA")


def test_combinacao_renomeada_atualiza_quem_usa_fadiga_combos13_e_titulo():
    m, _, _ = _modelo()
    R.renomear(m, ("combo", "C1"), "ELU1")
    assert list(m.combos) == ["ELU1", "C2"] and m.combos["C2"]["casos"][0] == ("ELU1", 1.0)
    assert m.fadiga["blocos"] == [("ELU1", "LIVE", 1000)] and m.verificacao["Combos13"] == "ELU1; C2"
    assert m.titulos_vista == {("Cargas (todas)", "ELU1"): "Minha C1"}


def test_membro_renomeia_o_perfil_nas_barras_esboco_cores_e_guarda_o_perfil_de_catalogo():
    m, sec, fs = _modelo()
    ch = ("membro",) + chave_membro(m, fs[0])                        # a chave do item da árvore
    assert R.nome_de(m, ch) == sec
    R.renomear(m, ch, "Pilar principal")
    assert sec not in m.secoes and m.secoes["Pilar principal"]["SectionName"] == "Pilar principal"
    assert m.secoes["Pilar principal"]["Perfil"] == "W150X29.8"      # SAP2000 FromFile, vista 3D, trocar material
    assert all(m.barras[f]["secao"] == "Pilar principal" for f in fs)
    assert m.esboco["linhas"][-1]["perfil"] == "Pilar principal" and m.cores["perfil"] == {"Pilar principal": "#123456"}
    assert R.nova_chave(ch, "Pilar principal")[1] == "Pilar principal"


def test_arquivo_para_o_sap2000_e_projeto_reaberto_tem_os_nomes_novos(tmp_path):
    m, sec, fs = _modelo()
    R.renomear(m, ("padrao", "LIVE"), "SC")
    R.renomear(m, ("combo", "C1"), "ELU1")
    R.renomear(m, ("membro", sec, 10, 0.0), "PERFIL_A")
    arq = M.escrever_s2k(m, tmp_path / "p.$2k")
    T = ler_tabelas(arq)
    assert {r["LoadPat"] for r in T["LOAD PATTERN DEFINITIONS"]} >= {"DEAD", "SC", "VENTO"}
    assert {r["ComboName"] for r in T["COMBINATION DEFINITIONS"]} == {"ELU1", "C2"}
    assert {r["AnalSect"] for r in T["FRAME SECTION ASSIGNMENTS"]} == {"PERFIL_A"}
    m2 = ler_sap(arq)
    assert "SC" in m2.padroes and "ELU1" in m2.combos and set(b["secao"] for b in m2.barras.values()) == {"PERFIL_A"}
    assert m2.secoes["PERFIL_A"].get("Perfil") == "W150X29.8"
    assert [c for c, _ in m2.combos["C2"]["casos"]] == ["ELU1", "VENTO"]


@pytest.mark.parametrize("chave,novo,trecho", [
    (("padrao", "LIVE"), "", "vazio"),
    (("padrao", "LIVE"), "   ", "vazio"),
    (("padrao", "LIVE"), "VENTO", "Já existe"),
    (("padrao", "LIVE"), "C1", "Já existe"),                    # padrão e combinação dividem o nome (SAP2000)
    (("padrao", "LIVE"), "MINHA CARGA", "espaço"),
    (("padrao", "LIVE"), "12", "número"),
    (("padrao", "LIVE"), "EN_X", "reservado"),
    (("combo", "C1"), "C2", "Já existe"),
    (("combo", "C1"), "L3", "geradas"),
    (("combo", "C1"), "ICAM_GERAL", "reservado"),
    (("padrao", "DEAD"), "PP", "nome fixo"),
])
def test_nome_recusado_nao_muda_nada(chave, novo, trecho):
    m, _, _ = _modelo()
    antes = (list(m.padroes), list(m.combos), [c["casos"] for c in m.combos.values()])
    with pytest.raises(ValueError, match=trecho):
        R.renomear(m, chave, novo)
    assert (list(m.padroes), list(m.combos), [c["casos"] for c in m.combos.values()]) == antes


def test_nomes_fixos_e_perfil_repetido():
    m, sec, _ = _modelo()
    m.padroes["EN_ICAR"] = M.Padrao("EN_ICAR", 0.0)
    m.combos["ICAM_GERAL"] = {"tipo": "Linear Add", "aco": None, "casos": [("DEAD", 1.0)]}
    for ch in (("padrao", "DEAD"), ("padrao", "EN_ICAR"), ("combo", "ICAM_GERAL")):
        assert R.nome_fixo(m, ch) and R.motivo_bloqueio(m, ch)
    assert R.nome_fixo(m, ("padrao", "LIVE")) is None and R.motivo_bloqueio(m, ("combo", "C1")) is None
    M.secao_para(m, "W200X35.9", "A36")
    with pytest.raises(ValueError, match="Já existe um perfil"):
        R.renomear(m, ("membro", sec, 10, 0.0), "W200X35.9")
    assert R.nome_de(m, ("membro", "W200X35.9", 10, 0.0)) is None   # seção sem barra: não é membro da árvore


def test_resultados_passam_para_o_nome_novo():
    from nucleo import renomear_cargas as RC

    class _Rod:
        combo = "C1"

    class _Proj:
        rodadas = {("C1", "1a"): _Rod(), ("C2", "1a"): _Rod()}
    p = _Proj()
    aisc = {1: {"combo": "C1", "secao": "W"}, 2: {"combo": "C2", "secao": "W"}}
    RC.renomear_resultados(p, ("combo", "C1"), "C1", "ELU1", aisc)
    assert set(p.rodadas) == {("ELU1", "1a"), ("C2", "1a")} and p.rodadas[("ELU1", "1a")].combo == "ELU1"
    assert aisc[1]["combo"] == "ELU1" and aisc[2]["combo"] == "C2"
    RC.renomear_resultados(None, ("membro", "W", 10, 0.0), "W", "PERFIL", aisc)
    assert {r["secao"] for r in aisc.values()} == {"PERFIL"}
