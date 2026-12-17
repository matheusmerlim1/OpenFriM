"""Mão francesa de tubos (pedido de 17/dez): viga em feixe, inclinada (escora por baixo ou tirante por cima),
pendurais, transversais no ponto de carga, repetição ao longo da torre (quantidade e distância), uma ou duas faces,
reforço (mais tubos no feixe, pendurais, transversais), tubos afastados com abraçadeira, ligação na torre, edição e
.$2k — feature do pau de carga/andaime (nucleo.trelica3d, tipo "mao")."""
import math
from pathlib import Path

import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import esboco as S
from nucleo import feixe_conjunto as FC
from nucleo import ligar_tubos as LT
from nucleo import mao_francesa as MF
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.projeto import Projeto

BASE = dict(mf_comp=2000.0, mf_altura=1500.0, mf_qtd=3, mf_dist=1500.0, mf_pendurais=1, mf_transv=1)


def _abr(m, t):
    return [f for f in t["barras"] if LT.eh_ligacao(m, f)]


def test_geometria_no_eixo():
    """3 mãos francesas a 1,5 m: 3 vigas de 2 m, 3 inclinadas da torre (1,5 m abaixo) até a ponta, 1 pendural no
    meio de cada uma (de eixo a eixo) e a transversal a 100 mm da ponta partida em cada viga (300 mm de balanço)."""
    segs = MF.segmentos({**T3.PADRAO, **BASE})
    assert MF.resumo(segs) == {"viga": 3, "diagonal": 3, "pendural": 3, "transversal": 4}
    vigas = sorted(((a, b) for a, b, p in segs if p == "viga"), key=lambda v: float(v[0][1]))
    assert [a[1] for a, _ in vigas] == pytest.approx([0, 1500, 3000])
    a, b = next((a, b) for a, b, p in segs if p == "diagonal")
    assert a == pytest.approx([0, 0, -1500]) and b == pytest.approx([2000, 0, 0])
    a, b = next((a, b) for a, b, p in segs if p == "pendural")
    assert a == pytest.approx([1000, 0, -750]) and b == pytest.approx([1000, 0, 0])
    ys = sorted({round(float(q[1])) for a, b, p in segs if p == "transversal" for q in (a, b)})
    assert ys == [-300, 0, 1500, 3000, 3300]
    assert all(a[0] == pytest.approx(1900) for a, b, p in segs if p == "transversal")


def test_angulo_ponto_repeticao_e_tirante():
    """Ângulo de 30° com encontro a 1,5 m: H = 1500·tan 30°; tirante por cima; pendurais nas posições dadas;
    repetição centrada e para a direita; duas faces espelhadas do outro lado da torre (largura 1,2 m)."""
    t = {**T3.PADRAO, **BASE, "mf_modo": "angulo", "mf_angulo": 30.0, "mf_ponto": 1500.0, "mf_inclinada": "cima",
         "mf_pend_pos": "500; 1000", "mf_repetir": "centro", "mf_faces": "duas", "mf_transv": 2}
    g = MF.geometria(t)
    assert g["H"] == pytest.approx(1500 * math.tan(math.radians(30))) and g["offs"] == [-1500.0, 0.0, 1500.0]
    segs = MF.segmentos(t)
    assert MF.resumo(segs)["viga"] == 6 and MF.resumo(segs)["pendural"] == 12
    raizes = sorted(round(float(a[0])) for a, b, p in segs if p == "diagonal")
    assert set(raizes) == {-1200, 0} and all(a[2] > 0 for a, b, p in segs if p == "diagonal")
    pontas = sorted(round(float(b[0])) for a, b, p in segs if p == "viga")
    assert set(pontas) == {-3200, 2000}                       # face espelhada: braço para o outro lado
    assert MF.geometria({**t, "mf_repetir": "dir"})["offs"] == [0.0, -1500.0, -3000.0]


@pytest.mark.parametrize("par, msg", [({"mf_ponto": 2500.0}, "encontro"), ({"mf_pend_pos": "2500"}, "pendural"),
                                      ({"mf_passo": 30.0}, "passo"), ({"mf_transv": 6, "mf_transv_passo": 400.0},
                                                                       "transversais"),
                                      ({"mf_qtd": 0}, "repetição"), ({"mf_n_viga": 0}, "feixe")])
def test_valores_invalidos(par, msg):
    with pytest.raises(ValueError, match=msg):
        MF.geometria({**T3.PADRAO, **BASE, **par})


def test_feature_afastada_abracadeiras_e_feixes():
    """Tubos afastados: pendural de um lado da viga, inclinada do outro, transversal em cima do feixe de 3 tubos
    (50 mm de passo); abraçadeira em cada encontro (viga–pendural, pendural–inclinada e viga–transversal = ângulo
    reto ou giratória), nada solto, raízes apoiadas; viga e inclinada = feixe de 3 tubos em ação conjunta."""
    m = M.novo_modelo()
    t = T3.nova(m, MF.TIPO, [], afastados=True, **BASE)
    assert t["nome"] == "Mão francesa-1" and len(_abr(m, t)) == 3 * 3 + 3 and not LT.grupos_soltos(m)
    assert len(m.restricoes) == 6 and list(m.restricoes.values()).count((True,) * 6) >= 3
    lst = AB.abracadeiras(m, so_barras=True)
    assert len(lst) == 12 and {x["tipo"] for x in lst} == {"RA", "SW"}
    assert {x["papel2"] for x in lst if x["tipo"] == "SW"} == {"diagonal"}
    tub = {p: (a, b) for a, b, p, _ in reversed(T3.tubos(m, t))}         # o 1º de cada papel (y = 0)
    assert tub["pendural"][0][1] == pytest.approx(48.3) and tub["diagonal"][0][1] == pytest.approx(-48.3)
    assert tub["transversal"][0][2] == pytest.approx(50.0 + 48.3)
    secs = {m.barras[f]["secao"] for f in t["barras"] if not LT.eh_ligacao(m, f)}
    conj = [m.secoes[s] for s in secs if FC.eh_conjunto(m.secoes[s])]
    assert len(conj) == 1 and conj[0]["Tubos"] == 3          # viga e inclinada: o mesmo feixe de 3 tubos
    FC.definir(m, False)                                       # sem ação conjunta: área e inércias somadas
    T3.editar(m, t["nome"], mf_n_viga=5, mf_n_inc=2, mf_pendurais=2, mf_transv=2)
    tubos = sorted({int(m.secoes[m.barras[f]["secao"]].get("Tubos", 1)) for f in t["barras"]})
    assert tubos == [1, 2, 5] and len(_abr(m, t)) == 3 * 2 * 2 + 3 + 2 * 3
    assert T3.tubos(m, t)[-1][0][2] == pytest.approx(2 * 50.0 + 48.3)   # transversal em cima do feixe de 5


@pytest.mark.parametrize("par", [dict(afastados=False), dict(afastados=True), dict(afastados=True, rotuladas=False),
                                 dict(afastados=True, mf_inclinada="cima", mf_pendurais=2),
                                 dict(afastados=False, mf_ligacao="rotula", mf_faces="duas")])
def test_analise_estavel_e_equilibrio(tmp_path, par):
    """1 kN em cada nó da transversal: a análise roda (sem mecanismo) e as reações somam a carga."""
    m = M.novo_modelo()
    T3.nova(m, MF.TIPO, [], **{**BASE, **par})
    m.padroes["DEAD"].peso_proprio = 0.0
    zs = max(c[2] for c in m.juntas.values() if abs(c[0] - 1900) < 1)
    nos = [j for j, c in m.juntas.items() if abs(c[0] - 1900) < 1 and abs(c[2] - zs) < 1]
    for j in nos:
        M.carga_nodal(m, "DEAD", j, (0, 0, -1000, 0, 0, 0))
    m.arquivo = str(tmp_path / "mf.$2k")
    p = Projeto(Path(m.arquivo), tmp_path / "trab", m)
    r = p.rodar(p.combos[0], "1a", "interno")
    assert sum(d["F3"] for d in p.reacoes(r)) == pytest.approx(len(nos), abs=1e-6)


def test_ligar_na_torre_editar_e_gravar(tmp_path):
    """Braço pela linha do esboço; ligação "torre": abraçadeira até a coluna mais perto (partida ali); a 3ª mão
    francesa, sem coluna ao alcance, fica apoiada com aviso; trocar para sem apoio tira os apoios das raízes; .$2k."""
    m = M.novo_modelo()
    sec = M.secao_para(m, "Pipe100STD")
    for y in (0.0, 1500.0):
        c = M.importar_linhas(m, [(np.array([-60.0, y, -3000]), np.array([-60.0, y, 3000]))], sec)[0]
        M.definir_apoio(m, m.barras[c]["i"], (True,) * 6)
    e = S.esboco_do_modelo(m)
    ln = S.nova_linha(e, (0, 0, 0), (2000, 0, 0))
    t = T3.nova(m, MF.TIPO, [ln["id"]], afastados=True, **{**BASE, "mf_qtd": 2, "mf_ligacao": "torre"})
    assert len(_abr(m, t)) == 2 * 4 + 2 * 2 and not t["_aviso"] and len(m.restricoes) == 2
    assert not LT.grupos_soltos(m)
    T3.editar(m, t["nome"], mf_qtd=3)
    assert "1 raiz" not in t["_aviso"] and "2 raiz(es)" in t["_aviso"] and len(m.restricoes) == 4
    T3.editar(m, t["nome"], mf_ligacao="nenhum", mf_qtd=2)
    assert len(m.restricoes) == 2                              # só os pés das colunas
    T3.editar(m, t["nome"], mf_ligacao="engaste", mf_n_viga=4, mf_pend_pos="600;1200")
    arq = tmp_path / "mf.$2k"
    M.escrever_s2k(m, arq)
    t2 = S.esboco_do_modelo(Projeto.abrir(arq).sap)["trelicas"][0]
    for k in ("nome", "tipo", "linhas", "mf_ligacao", "mf_pend_pos", "mf_repetir", "afastados"):
        assert t2[k] == t[k], k
    for k in ("mf_n_viga", "mf_qtd", "mf_dist", "mf_altura", "mf_passo"):
        assert float(t2[k]) == pytest.approx(float(t[k])), k
    assert sorted(t2["barras"]) == sorted(t["barras"])


def test_ajustar_tubo_da_viga_vale_ao_refazer():
    """Reforço tubo a tubo (Ajustar tubo): a viga clicada vira 5 tubos e continua assim depois de editar."""
    m = M.novo_modelo()
    t = T3.nova(m, MF.TIPO, [], afastados=True, **BASE)
    f = next(f for f in t["barras"] if m.barras[f]["secao"].startswith("TUBO 48.3x3.2 x3")
             and abs(m.juntas[m.barras[f]["i"]][2]) < 1 and abs(m.juntas[m.barras[f]["j"]][2]) < 1)
    T3.ajustar_tubos(m, [f], 5, 48.3, 3.2)
    T3.editar(m, t["nome"], mf_transv=2)
    assert len(t["ajustes"]) == 1 and any(m.barras[g]["secao"] == "TUBO 48.3x3.2 x5" for g in t["barras"])
