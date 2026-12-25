"""Usuários simulados — medições (testes/usuarios/medidas.py) com passos sintéticos: salto contra a leitura, idas e
voltas, etapas fora da ordem do fluxo, Fitts, Doherty, digitado duas vezes; e a busca por aba de cada perfil."""
from types import SimpleNamespace

from testes.usuarios import medidas as M
from testes.usuarios.perfis import PERFIS, ordem_de_busca


def _p(n, acao, x, y, painel="painel: A", aba="1", t=10.0, w=100, h=24, fid=1.0, opcoes=5):
    return {"n": n, "etapa": "", "acao": acao, "alvo": f"c{n}", "classe": "", "painel": painel, "aba_faixa": aba,
            "x": x, "y": y, "w": w, "h": h, "dist_px": 10.0, "fitts_id": fid, "opcoes": opcoes, "t_ms": t,
            "cliques": 1, "teclas": 0}


def _u(passos, etapas=(), digitados=None, achados=()):
    return SimpleNamespace(passos=passos, etapas=list(etapas), achados=list(achados), _digitados=digitados or {})


def test_salto_para_cima_e_para_a_esquerda_no_mesmo_painel():
    ps = [_p(1, "campo", 10, 100), _p(2, "campo", 10, 140), _p(3, "campo", 10, 60), _p(4, "campo", 200, 60),
          _p(5, "campo", 50, 62), _p(6, "campo", 10, 10, painel="painel: B")]
    r = M.resumo(_u(ps))
    assert r["ordem"]["saltos_cima_esq"] == 2                  # 2→3 (sobe) e 4→5 (esquerda); 5→6 é outro painel
    assert r["notas"]["ordem_leitura"] < 4


def test_idas_e_voltas_entre_abas_e_paineis():
    ps = [_p(1, "aba_faixa", 0, 0, aba="1"), _p(2, "aba_faixa", 0, 0, aba="2"), _p(3, "aba_faixa", 0, 0, aba="1")]
    assert M.resumo(_u(ps))["ordem"]["idas_voltas_abas"] == 1


def test_etapas_fora_da_ordem_do_fluxo():
    assert M._fora_de_ordem(["geometria", "secoes", "apoios", "cargas"]) == []
    assert M._fora_de_ordem(["geometria", "combinacoes", "cargas"]) == [("combinacoes", "cargas")]


def test_doherty_fitts_miller_e_redigitado():
    ps = [_p(1, "campo", 0, 0, t=900, opcoes=20, fid=6.0), _p(2, "ok", 0, 30, w=14, h=14)]
    dig = {"12000": [(1, "Vão", "geometria"), (5, "Comprimento", "cargas")], "0": [(1, "a", ""), (2, "b", "")]}
    r = M.resumo(_u(ps, digitados=dig))
    assert r["doherty"]["acima_400ms"] == 1 and r["miller"]["acima_de_9"] == 1
    assert r["fitts"]["alvos_pequenos"][0]["passo"] == 2
    assert [d["valor"] for d in r["nielsen"]["digitado_duas_vezes"]] == ["12000"]   # "0" é trivial


def test_ordem_de_busca_por_palavra_da_aba_nao_pela_posicao():
    abas = ["1 Esboço", "2 Perfil", "3 Treliça e pau de carga", "5 Fixações e cargas", "6 Análise e ajustes"]
    assert ordem_de_busca(PERFIS["iniciante"], "Fixação", abas, "1 Esboço") == abas
    o = ordem_de_busca(PERFIS["sap2000"], "Norma e parâmetros", abas, "1 Esboço")
    assert o[:2] == ["1 Esboço", "6 Análise e ajustes"]
    o = ordem_de_busca(PERFIS["andaime"], "Andaime", list(reversed(abas)), "6 Análise e ajustes")
    assert o[1] == "3 Treliça e pau de carga"                 # mesma escolha com as abas em outra ordem
