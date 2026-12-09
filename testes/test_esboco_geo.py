"""Ferramentas de esboço do SOLIDWORKS (nucleo/esboco_geo.py): retângulos, ponto médio, círculo/arcos, aparar,
estender, deslocar, espelhar, padrões, converter entidades, construção e arco virando membro."""
import math

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R
from nucleo import modelador as M

PL = S.plano_base("XZ")


def _uv(q):
    return PL.para_2d(q)


def test_retangulo_pelo_centro_tem_diagonais_de_construcao():
    m = M.novo_modelo()
    r = G.retangulo_centro(m, PL, (1000, 1000), (1600, 1400))
    lados, d1, d2, p = r[:4], r[4], r[5], r[6]
    assert np.allclose(_uv(lados[0]["a"]), (400, 600)) and np.allclose(_uv(lados[2]["a"]), (1600, 1400))
    assert d1["construcao"] and d2["construcao"] and np.allclose(_uv(p["p"]), (1000, 1000))
    R.adicionar_cota(m, "comprimento", [f"L{lados[0]['id']}"], 2000)                 # continua centrado
    assert np.allclose(_uv(p["p"]), (_uv(lados[0]["a"]) + _uv(lados[2]["a"])) / 2)


def test_retangulo_3_pontos_inclinado():
    m = M.novo_modelo()
    ls = G.retangulo_3pontos(m, PL, (0, 0), (1000, 1000), (0, 1000))
    d0, d1 = _uv(ls[0]["b"]) - _uv(ls[0]["a"]), _uv(ls[1]["b"]) - _uv(ls[1]["a"])
    assert abs(d0 @ d1) < 1e-6 and np.linalg.norm(d1) == pytest.approx(1000 / math.sqrt(2))
    assert {r["tipo"] for r in m.esboco["relacoes"]} == {"perpendicular", "paralela"}


def test_linha_pelo_ponto_medio():
    m = M.novo_modelo()
    ln, p = G.linha_ponto_medio(m, PL, (1000, 0), (1500, 200))
    assert np.allclose(_uv(ln["a"]), (500, -200)) and np.allclose(_uv(p["p"]), (1000, 0))
    assert m.esboco["relacoes"][-1]["tipo"] == "ponto_medio"


def test_circulo_e_arcos():
    m = M.novo_modelo()
    c = G.circulo(m, PL, (0, 0), (300, 400))
    assert R.raio(c) == pytest.approx(500) and G.varredura(c) == pytest.approx(2 * math.pi)
    a = G.arco_centro(m, PL, (0, 0), (1000, 0), (0, 2000))                         # fim dá só o ângulo
    assert np.allclose(_uv(a["b"]), (0, 1000)) and G.varredura(a) == pytest.approx(math.pi / 2)
    b = G.arco_3pontos(m, PL, (-1000, 0), (1000, 0), (0, -1000))                   # meio embaixo
    assert np.allclose(_uv(b["c"]), (0, 0), atol=1e-9) and G.varredura(b) == pytest.approx(math.pi)
    assert min(_uv(q)[1] for q in G.pontos_arco(b)) == pytest.approx(-1000, abs=1)
    t = G.arco_tangente(m, PL, (1000, 0), (1, 0), (1000, 2000))                    # meia volta para cima
    assert np.allclose(_uv(t["c"]), (1000, 1000)) and G.varredura(t) == pytest.approx(math.pi)


def test_aparar_trecho_entre_cruzamentos_e_ponta():
    m = M.novo_modelo()
    h = G.linha(m, PL, (0, 0), (3000, 0))
    G.linha(m, PL, (1000, -500), (1000, 500))
    G.linha(m, PL, (2000, -500), (2000, 500))
    assert G.aparar(m, PL, f"L{h['id']}", PL.para_3d((1500, 0))) == "trecho do meio retirado"
    hs = [ln for ln in m.esboco["linhas"] if abs(_uv(ln["a"])[1]) < 1e-9 and abs(_uv(ln["b"])[1]) < 1e-9]
    assert sorted((round(_uv(l["a"])[0]), round(_uv(l["b"])[0])) for l in hs) == [(0, 1000), (2000, 3000)]
    assert G.aparar(m, PL, f"L{hs[0]['id']}", PL.para_3d((200, 0))) == "apagada"     # só toca na ponta: sai inteira
    v = G.linha(m, PL, (0, 2000), (3000, 2000))
    G.linha(m, PL, (1000, 1500), (1000, 2500))
    assert G.aparar(m, PL, f"L{v['id']}", PL.para_3d((200, 2000))) == "ponta aparada"
    assert np.allclose(_uv(v["a"]), (1000, 2000)) and np.allclose(_uv(v["b"]), (3000, 2000))


def test_aparar_circulo_vira_arco():
    m = M.novo_modelo()
    c = G.circulo(m, PL, (0, 0), (1000, 0))
    G.linha(m, PL, (-2000, 0), (2000, 0))
    assert G.aparar(m, PL, f"A{c['id']}", PL.para_3d((0, -1000))) == "círculo virou arco"
    assert not c["circulo"] and G.varredura(c) == pytest.approx(math.pi)
    assert min(_uv(q)[1] for q in G.pontos_arco(c)) > -1e-6                         # sobrou a metade de cima


def test_estender_ate_a_proxima_linha():
    m = M.novo_modelo()
    h = G.linha(m, PL, (0, 0), (1000, 0))
    G.linha(m, PL, (2500, -500), (2500, 500))
    assert G.estender(m, PL, f"L{h['id']}", PL.para_3d((900, 0)))
    assert np.allclose(_uv(h["b"]), (2500, 0))
    assert not G.estender(m, PL, f"L{h['id']}", PL.para_3d((10, 0)))               # nada à esquerda


def test_deslocar_contorno_une_os_cantos():
    m = M.novo_modelo()
    ls = G.retangulo_canto(m, PL, (0, 0), (2000, 1000))
    novas = G.deslocar(m, PL, [f"L{o['id']}" for o in ls], 100, inverter=True)   # lado de fora (sentido anti-horário)
    P = {tuple(np.round(_uv(R.coord(m.esboco, r + ".a")))) for r in novas}
    assert P == {(-100, -100), (2100, -100), (2100, 1100), (-100, 1100)}
    G.deslocar(m, PL, [f"L{ls[0]['id']}"], 50, construcao_original=True)
    assert ls[0]["construcao"]


def test_espelhar_com_relacao_simetrica():
    m = M.novo_modelo()
    eixo = G.linha(m, PL, (0, -1000), (0, 1000), centro=True)
    a = G.linha(m, PL, (200, 0), (800, 500))
    novas = G.espelhar(m, PL, [f"L{a['id']}"], f"L{eixo['id']}")
    b = R.entidade(m.esboco, novas[0])
    assert np.allclose(_uv(b["a"]), (-200, 0)) and np.allclose(_uv(b["b"]), (-800, 500))
    assert sum(r["tipo"] == "simetrica" for r in m.esboco["relacoes"]) == 2
    R.arrastar(m, a["b"].copy(), PL.para_3d((900, 600)))                            # a cópia acompanha
    assert np.allclose(_uv(a["b"]), (900, 600), atol=1e-6)
    o = _uv(eixo["a"]); d = _uv(eixo["b"]) - o; d /= np.linalg.norm(d)             # espelho no eixo (que pode girar)
    w = _uv(a["b"]) - o
    assert np.allclose(_uv(b["b"]) - o, 2 * (w @ d) * d - w, atol=1e-6)


def test_padroes_linear_e_circular():
    m = M.novo_modelo()
    a = G.linha(m, PL, (0, 0), (0, 500))
    n = G.padrao_linear(m, PL, [f"L{a['id']}"], (1, 0), 1000, 4, direcao2=(0, 1), passo2=2000, n2=2)
    assert len(n) == 7
    xs = sorted({round(_uv(R.coord(m.esboco, r + ".a"))[0]) for r in n})
    assert xs == [0, 1000, 2000, 3000]
    m2 = M.novo_modelo()
    b = G.linha(m2, PL, (1000, 0), (1500, 0))
    c = G.padrao_circular(m2, PL, [f"L{b['id']}"], (0, 0), 4)
    assert sorted(tuple(np.round(_uv(R.coord(m2.esboco, r + ".a")))) for r in c) == [(-1000, 0), (0, -1000), (0, 1000)]


def test_converter_entidades_projeta_barras_no_plano():
    m = M.novo_modelo()
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    i, j = M.adicionar_no(m, 0, 500, 0), M.adicionar_no(m, 3000, 800, 2000)
    f = M.adicionar_barra(m, i, j, "W250X32.7")
    r = G.converter_entidades(m, PL, barras=[f])
    ln = R.entidade(m.esboco, r[0])
    assert np.allclose(ln["a"], (0, 0, 0)) and np.allclose(ln["b"], (3000, 0, 2000))


def test_construcao_nao_vira_membro_e_arco_vira_barras():
    m = M.novo_modelo()
    ln = G.linha(m, PL, (0, 0), (1000, 0), construcao=True)
    with pytest.raises(ValueError, match="construção"):
        S.membro_estrutural(m, [0], "W250X32.7")
    G.alternar_construcao(m, [f"L{ln['id']}"])
    assert not ln["construcao"]
    G.arco_centro(m, PL, (0, 0), (3000, 0), (0, 3000))
    novas = G.membro_arcos(m, [0], "W250X32.7")
    assert len(novas) == 9 and m.esboco["arcos"][0]["perfil"] == "W250X32.7"          # 90° em trechos de 10°
    raios = [np.linalg.norm(m.juntas[b["i"]]) for b in m.barras.values()]
    assert np.allclose(raios, 3000)
