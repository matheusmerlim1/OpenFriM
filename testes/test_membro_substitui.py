"""Membro estrutural substitui o perfil anterior (pedido de 10/dez: "não pode existir uma linha que tenha dois tipos de
perfil ao mesmo tempo"): trocar o membro de uma linha ou arco troca as barras que já existem, sem barra duplicada."""
from nucleo import esboco as S
from nucleo import esboco_geo as G
from nucleo import modelador as M

PL = S.plano_base("XZ", 0)


def _perfis_no_trecho(m, a, b):
    return {m.barras[f]["secao"] for f in S.barras_no_trecho(m, a, b)}


def _sem_duplicadas(m):
    pares = [frozenset((b["i"], b["j"])) for b in m.barras.values()]
    return len(pares) == len(set(pares))


def test_trocar_perfil_da_linha_substitui_o_anterior():
    m = M.novo_modelo()
    S.adicionar_linha(m, [0, 0, 0], [6000, 0, 0], PL.nome)
    S.membro_estrutural(m, [0], "W250X32.7")
    r = S.membro_estrutural(m, [0], "W310X38.7")
    assert not r["novas"] and len(r["trocadas"]) == 1
    assert _perfis_no_trecho(m, [0, 0, 0], [6000, 0, 0]) == {"W310X38.7"} and len(m.barras) == 1


def test_linha_por_cima_de_barra_existente_nao_duplica():
    """Linha sem perfil (ex.: desenhada sobre parte de um membro) → as barras do trecho trocam; nada de 2 perfis."""
    m = M.novo_modelo()
    S.adicionar_linha(m, [0, 0, 0], [6000, 0, 0], PL.nome)
    S.membro_estrutural(m, [0], "W250X32.7")
    k = S.adicionar_linha(m, [0, 0, 0], [3000, 0, 0], PL.nome)          # metade da linha anterior
    S.membro_estrutural(m, [k], "C200X17.1")
    assert _sem_duplicadas(m)
    assert _perfis_no_trecho(m, [0, 0, 0], [3000, 0, 0]) == {"C200X17.1"}
    assert _perfis_no_trecho(m, [3000, 0, 0], [6000, 0, 0]) == {"W250X32.7"}
    assert len(m.barras) == 2


def test_linha_sem_marca_sobre_barra_importada_troca_a_barra():
    m = M.novo_modelo()
    M.importar_linhas(m, [([0, 0, 0], [0, 0, 3000])], M.secao_para(m, "W250X32.7"))
    S.adicionar_linha(m, [0, 0, 0], [0, 0, 3000], PL.nome)              # linha sem perfil sobre a barra
    r = S.membro_estrutural(m, [0], "W150X22.5")
    assert not r["novas"] and len(m.barras) == 1
    assert next(iter(m.barras.values()))["secao"] == "W150X22.5"


def test_trocar_perfil_do_arco_troca_as_barras():
    m = M.novo_modelo()
    G.arco_centro(m, PL, (0, 0), (3000, 0), (0, 3000))
    G.membro_arcos(m, [0], "W250X32.7")
    n = len(m.barras)
    novas = G.membro_arcos(m, [0], "C200X17.1")
    assert not novas and len(m.barras) == n and _sem_duplicadas(m)
    assert {b["secao"] for b in m.barras.values()} == {"C200X17.1"}
    assert m.esboco["arcos"][0]["perfil"] == "C200X17.1"
