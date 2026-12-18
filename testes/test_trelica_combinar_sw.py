"""Ida e volta SOLIDWORKS da Treliça (pedido de 18/dez), sem SOLIDWORKS (peça simulada — testes/sw_simulado.py): ao
gravar, cada função da treliça vira um membro estrutural com o nome da feature ("Treliça-1 · banzo · …") e a linha
do esboço fica no nó; ao ler, os membros com esse marcador voltam SOZINHOS a ser a feature Treliça (mesmos
parâmetros, mesmos sólidos), mesmo com as linhas partidas em vários pedaços; sem marcador (peça modelada à mão), as
barras ficam soltas e "Combinar em treliça" refaz a mesma feature."""
import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import leitor_sw as LS
from nucleo import sw_gravar as G
from nucleo import trelica3d as T3
from nucleo import trelica_combinar as C
from testes.sw_simulado import dados_sw
from testes.test_trelica_combinar import CASO_A, CASO_B, diferencas, solidos, trelica


def _caso(caso):
    return trelica(comp=1500.0, **(CASO_A if caso == "A" else CASO_B))


def test_gravar_membro_por_funcao_com_o_nome_da_feature():
    m, t = _caso("B")
    pl = G.planejar(m)
    assert sorted(pl["membros"]) == ["Treliça-1 · banzo · U 76.2x38.1x3.175",
                                     "Treliça-1 · diagonal · L 38.1x38.1x3.175",
                                     "Treliça-1 · montante · L 38.1x38.1x3.175"]
    assert sorted(f for v in pl["barras"].values() for f in v) == sorted(t["barras"])
    m, t = _caso("A")                                          # banzo com o vértice no nó: perfil deslocado
    pl = G.planejar(m)
    banzo = next(k for k in pl["membros"] if " · banzo · " in k)
    assert "@" in pl["perfil_de"][banzo] and LS.nome_secao("", "c:/x/" + pl["perfil_de"][banzo] + ".sldlfp") == \
        "L 38.1x38.1x3.175"
    for mb, L in pl["membros"].items():
        for f, (p1, p2, _) in zip(pl["barras"][mb], L):
            assert np.allclose(p1, m.juntas[m.barras[f]["i"]]) and np.allclose(p2, m.juntas[m.barras[f]["j"]])


@pytest.mark.parametrize("caso", ["A", "B"])
def test_com_marcador_volta_a_ser_a_trelica_sozinha(caso):
    m, t = _caso(caso)
    m2, r = LS.modelo_de_sw(dados_sw(m, marcador=True, partir=True))
    assert r["trelicas"] == ["Treliça-1"] and not [a for a in r["avisos"] if "Treliça" in a]
    t2 = T3.lista(S.esboco_do_modelo(m2))[0]
    assert diferencas(t2, t) == {}
    assert solidos(m2, t2["barras"]) == solidos(m, t["barras"]) and set(t2["barras"]) == set(m2.barras)
    assert not any(ln.get("perfil") for ln in S.esboco_do_modelo(m2)["linhas"])   # a feature é a dona das barras
    T3.editar(m2, "Treliça-1", padrao="x")                    # editável como a criada no programa
    assert len(t2["barras"]) > len(t["barras"])


@pytest.mark.parametrize("caso", ["A", "B"])
def test_sem_marcador_combinar_manual_da_a_mesma_trelica(caso):
    m, t = _caso(caso)
    m2, r = LS.modelo_de_sw(dados_sw(m, marcador=False, partir=True))
    assert r["trelicas"] == [] and not T3.lista(S.esboco_do_modelo(m2))
    assert len(m2.barras) > len(t["barras"])                   # linhas partidas: mais barras que a treliça
    rr = C.reconhecer(m2, list(m2.barras))
    assert rr["par"]["rotuladas"] is False                     # o SOLIDWORKS não leva as rótulas: ficam soldadas
    t2 = C.combinar(m2, list(m2.barras), rr["par"], rr["a"], rr["b"])
    assert diferencas(t2, t) == {"rotuladas": (False, True)}
    assert solidos(m2, t2["barras"]) == solidos(m, t["barras"])


def test_marcador_que_nao_forma_trelica_fica_solto_com_aviso():
    m, t = _caso("B")
    d = dados_sw(m)
    d["membros"] = [mb for mb in d["membros"] if " · diagonal · " not in mb["recurso"]]   # sem as diagonais
    m2, r = LS.modelo_de_sw(d)
    assert r["trelicas"] == [] and any("Combinar em treliça" in a for a in r["avisos"])
    assert len(m2.barras) == sum(1 for p in C.papeis_da_feature(m, t).values() if p != "diagonal")
