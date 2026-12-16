"""Relações e cotas do esboço (como no SOLIDWORKS) e o resolvedor: subdefinido / totalmente definido / conflito,
arrasto respeitando relações, recusa de relação redundante ou conflitante, ida e volta no .$2k."""
import math

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R
from nucleo import modelador as M

PL = S.plano_base("XZ")


def _ret(m, c1=(500, 500), c2=(2500, 1500)):
    ls = G.retangulo_canto(m, PL, c1, c2)
    return [f"L{o['id']}" for o in ls], ls


def test_retangulo_tem_hv_e_fica_totalmente_definido_com_cotas():
    m = M.novo_modelo()
    ids, ls = _ret(m)
    assert [r["tipo"] for r in m.esboco["relacoes"]] == ["horizontal", "vertical", "horizontal", "vertical"]
    assert R.estado(m)["texto"] == "Subdefinido (4 grau(s) de liberdade)"           # posição + largura + altura
    R.adicionar_cota(m, "comprimento", [ids[0]], 3000)
    R.adicionar_cota(m, "comprimento", [ids[1]], 1500)
    R.adicionar_cota(m, "distancia_h", ["O", ids[0] + ".a"], 200)
    R.adicionar_cota(m, "distancia_v", ["O", ids[0] + ".a"], 300)
    st = R.estado(m)
    assert st["texto"] == "Totalmente definido" and set(st["linhas"].values()) == {"def"}
    assert np.allclose(PL.para_2d(ls[0]["a"]), (200, 300)) and np.allclose(PL.para_2d(ls[2]["a"]), (3200, 1800))


def test_relacao_redundante_ou_conflitante_e_recusada_sem_mudar_o_esboco():
    m = M.novo_modelo()
    ids, ls = _ret(m)
    R.adicionar_cota(m, "comprimento", [ids[0]], 3000)
    antes = [o["a"].copy() for o in ls]
    with pytest.raises(ValueError, match="já existe"):
        R.adicionar_relacao(m, "horizontal", [ids[2]])
    with pytest.raises(ValueError, match="redundante"):
        R.adicionar_relacao(m, "paralela", [ids[0], ids[2]])                        # já são as duas horizontais
    with pytest.raises(ValueError, match="conflita"):
        R.adicionar_cota(m, "comprimento", [ids[2]], 2500)                           # lado oposto = 3000
    assert all(np.allclose(a, o["a"]) for a, o in zip(antes, ls)) and len(m.esboco["cotas"]) == 1


def test_arrasto_respeita_as_relacoes():
    m = M.novo_modelo()
    ids, ls = _ret(m)
    R.arrastar(m, PL.para_3d((2500, 1500)), PL.para_3d((3000, 1800)))
    assert np.allclose(PL.para_2d(ls[1]["a"]), (3000, 500))                          # canto de baixo acompanhou
    assert np.allclose(PL.para_2d(ls[3]["a"]), (500, 1800))
    R.adicionar_relacao(m, "fixa", [ids[0] + ".a"])
    with pytest.raises(ValueError, match="fixo"):
        R.arrastar(m, PL.para_3d((500, 500)), PL.para_3d((0, 0)))


def test_relacoes_entre_linhas():
    m = M.novo_modelo()
    a = G.linha(m, PL, (0, 0), (1000, 100))
    b = G.linha(m, PL, (0, 500), (800, 900))
    ra, rb = f"L{a['id']}", f"L{b['id']}"
    assert set(R.relacoes_possiveis(m, [ra, rb])) >= {"paralela", "perpendicular", "colinear", "igual"}
    R.adicionar_relacao(m, "perpendicular", [ra, rb])
    da, db = a["b"] - a["a"], b["b"] - b["a"]
    assert abs(da @ db) / np.linalg.norm(da) / np.linalg.norm(db) < 1e-6
    R.adicionar_relacao(m, "igual", [ra, rb])
    assert np.linalg.norm(a["b"] - a["a"]) == pytest.approx(np.linalg.norm(b["b"] - b["a"]))
    c = G.linha(m, PL, (3000, 0), (4000, 300))
    R.adicionar_relacao(m, "ponto_medio", [f"L{c['id']}.a", ra])
    assert np.allclose(c["a"], (a["a"] + a["b"]) / 2)


def test_coincidente_ponto_sobre_linha_e_simetrica():
    m = M.novo_modelo()
    a = G.linha(m, PL, (0, 0), (2000, 0), centro=True)
    p, q = G.ponto(m, PL, (500, 700)), G.ponto(m, PL, (1400, -650))
    R.adicionar_relacao(m, "simetrica", [f"P{p['id']}", f"P{q['id']}", f"L{a['id']}"])
    o, d = PL.para_2d(a["a"]), _dir(a)                                               # o eixo também pode girar
    pp, qq = PL.para_2d(p["p"]) - o, PL.para_2d(q["p"]) - o
    assert (pp - qq) @ d == pytest.approx(0, abs=1e-6)                               # PQ perpendicular ao eixo
    assert _x(pp, d) == pytest.approx(-_x(qq, d), abs=1e-6)                          # lados opostos, mesma distância
    t = G.ponto(m, PL, (900, 300))
    R.adicionar_relacao(m, "coincidente", [f"P{t['id']}", f"L{a['id']}"])
    assert _x(PL.para_2d(t["p"]) - PL.para_2d(a["a"]), _dir(a)) == pytest.approx(0, abs=1e-6)


def _dir(ln):
    d = PL.para_2d(ln["b"]) - PL.para_2d(ln["a"])
    return d / np.linalg.norm(d)


def _x(w, d):
    return w[0] * d[1] - w[1] * d[0]


def test_arcos_tangente_concentrico_raio():
    m = M.novo_modelo()
    c = G.circulo(m, PL, (5000, 1000), (5400, 1000))
    ln = G.linha(m, PL, (4000, 0), (6000, 100))
    R.adicionar_relacao(m, "tangente", [f"L{ln['id']}", f"A{c['id']}"])
    a2, b2 = PL.para_2d(ln["a"]), PL.para_2d(ln["b"])
    d = (b2 - a2) / np.linalg.norm(b2 - a2)
    w = PL.para_2d(c["c"]) - a2
    assert abs(w[0] * d[1] - w[1] * d[0]) == pytest.approx(R.raio(c), rel=1e-6)
    c2 = G.circulo(m, PL, (5100, 1100), (5300, 1100))
    R.adicionar_relacao(m, "concentrica", [f"A{c['id']}", f"A{c2['id']}"])
    assert np.allclose(c["c"], c2["c"])
    R.adicionar_cota(m, "diametro", [f"A{c2['id']}"], 300)
    assert R.raio(c2) == pytest.approx(150)


def test_cota_de_angulo_e_valor_atual():
    m = M.novo_modelo()
    a = G.linha(m, PL, (0, 0), (1000, 0))
    b = G.linha(m, PL, (0, 0), (500, 800))
    ra, rb = f"L{a['id']}", f"L{b['id']}"
    assert R.cotas_possiveis(m, [ra, rb]) == ["angulo"]
    base = (PL.origem, PL.u, PL.v)
    alvo = R.alvo_angulo(m, [ra, rb], 45, base)
    R.adicionar_cota(m, "angulo", [ra, rb], 45, base=base, alvo=alvo)
    assert R.valor_atual(m, "angulo", [ra, rb], base) == pytest.approx(45, abs=1e-6)


def test_esboco_3d_ao_longo_de_z():
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    ln = S.nova_linha(e, (1000, 0, 0), (1100, 200, 2000), S.ESBOCO_3D)
    assert "horizontal" not in R.relacoes_possiveis(m, [f"L{ln['id']}"])           # sem plano: só X/Y/Z
    R.adicionar_relacao(m, "ao_longo_z", [f"L{ln['id']}"])
    d = ln["b"] - ln["a"]
    assert abs(d[0]) < 1e-6 and abs(d[1]) < 1e-6


def test_membro_fica_parado_e_divisao_e_remocao_atualizam_relacoes():
    m = M.novo_modelo()
    a = G.linha(m, PL, (0, 0), (4000, 0))
    R.adicionar_relacao(m, "horizontal", [f"L{a['id']}"])
    S.esboco_do_modelo(m)
    n = S.ligar_ponto(m, PL.para_3d((1500, 0)))
    assert n == 1 and sum(r["tipo"] == "horizontal" for r in m.esboco["relacoes"]) == 2   # vale para os dois trechos
    S.remover_linhas(m, [0])
    assert len(m.esboco["relacoes"]) == 1 and m.esboco["relacoes"][0]["refs"] != [f"L{a['id']}"]


def test_relacoes_e_cotas_vao_e_voltam_no_s2k(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m = M.novo_modelo()
    ids, ls = _ret(m)
    R.adicionar_cota(m, "comprimento", [ids[0]], 3000)
    c = G.circulo(m, PL, (5000, 1000), (5400, 1000), construcao=True)
    G.ponto(m, PL, (100, 100))
    ls[1]["construcao"] = True
    m2 = ler_sap(M.escrever_s2k(m, tmp_path / "e.$2k"))
    e2 = m2.esboco
    assert [r["tipo"] for r in e2["relacoes"]] == [r["tipo"] for r in m.esboco["relacoes"]]
    assert e2["cotas"][0]["valor"] == 3000 and e2["cotas"][0]["refs"] == [ids[0]]
    assert e2["arcos"][0]["circulo"] and e2["arcos"][0]["construcao"] and len(e2["pontos"]) == 1
    assert [ln["id"] for ln in e2["linhas"]] == [ln["id"] for ln in ls] and e2["linhas"][1]["construcao"]
    assert R.estado(m2)["texto"] == R.estado(m)["texto"]
    assert np.allclose(e2["relacoes"][0]["base"][2], PL.v)


def test_glifos_um_por_relacao():
    m = M.novo_modelo()
    _ret(m)
    gl = R.glifos(m)
    assert [t for _, t in gl] == ["—", "|", "—", "|"]
    assert np.allclose(gl[0][0], PL.para_3d((1500, 500)))


def test_cota_horizontal_partindo_de_distancia_zero():
    """Regressão: com |Δx| no resíduo, ponto alinhado (Δx = 0) travava o resolvedor e a cota era recusada."""
    m = M.novo_modelo()
    p = G.ponto(m, PL, (0, 800))
    R.adicionar_cota(m, "distancia_h", ["O", f"P{p['id']}"], 250)
    assert abs(PL.para_2d(p["p"])[0]) == pytest.approx(250)
    ln = G.linha(m, PL, (0, 0), (0, 3000))
    q = G.ponto(m, PL, (0, 1500))
    R.adicionar_cota(m, "distancia_ponto_linha", [f"P{q['id']}", f"L{ln['id']}"], 400)
    assert abs(_x(PL.para_2d(q["p"]) - PL.para_2d(ln["a"]), _dir(ln))) == pytest.approx(400)


def test_linha_fixa_so_deixa_a_ponta_deslizar_nela():
    """Relação Fixa numa linha (como no SOLIDWORKS): a linha não sai do lugar nem gira; as pontas só deslizam nela."""
    m = M.novo_modelo()
    a = G.linha(m, PL, (0, 0), (1000, 500))
    b = G.linha(m, PL, (1000, 500), (1500, 1500))                   # ligada na ponta b da linha fixa
    ra = f"L{a['id']}"
    assert "fixa" in R.relacoes_possiveis(m, [ra])
    R.adicionar_relacao(m, "fixa", [ra])
    res = R.arrastar(m, PL.para_3d((1000, 500)), PL.para_3d((1400, 1200)))   # mouse fora da linha
    ls = S.esboco_do_modelo(m)["linhas"]
    pa, pb = PL.para_2d(ls[0]["a"]), PL.para_2d(ls[0]["b"])
    assert np.allclose(pa, (0, 0), atol=1e-3)                       # a outra ponta não andou
    assert abs(pb[0] * 500 - pb[1] * 1000) < 1e-2                   # a ponta ficou na reta original
    assert pb[0] > 1000                                             # e deslizou (a linha cresceu)
    assert np.allclose(PL.para_2d(res["pos"]), pb, atol=1e-3)
    assert np.allclose(PL.para_2d(ls[1]["a"]), pb, atol=1e-3)       # a linha ligada acompanhou
    R.arrastar(m, PL.para_3d((1500, 1500)), PL.para_3d((2000, 2500)))      # a outra linha é livre
    assert abs(PL.para_2d(ls[0]["b"])[0] * 500 - PL.para_2d(ls[0]["b"])[1] * 1000) < 1e-2
    assert R.estado(m)["gl"] >= 2                                   # as pontas ainda deslizam (não é tudo fixo)


def test_ponto_fixo_nao_anda_e_ponta_de_duas_linhas_fixas_tambem_nao():
    m = M.novo_modelo()
    a = G.linha(m, PL, (0, 0), (1000, 0))
    b = G.linha(m, PL, (1000, 0), (1000, 800))
    R.adicionar_relacao(m, "fixa", [f"L{a['id']}"])
    R.adicionar_relacao(m, "fixa", [f"L{b['id']}"])
    with pytest.raises(ValueError, match="fixo"):
        R.arrastar(m, PL.para_3d((1000, 0)), PL.para_3d((1200, 300)))
    p = G.linha(m, PL, (3000, 0), (3500, 500))
    R.adicionar_relacao(m, "fixa", [f"L{p['id']}.a"])
    assert "fixa" in R.relacoes_possiveis(m, [f"L{p['id']}.b"])
    with pytest.raises(ValueError, match="fixo"):
        R.arrastar(m, PL.para_3d((3000, 0)), PL.para_3d((2800, 100)))
