"""Esboço (planos, linha, retângulo, cotas digitadas, membro estrutural) e gravação no .$2k."""
import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import modelador as M
from nucleo.conversor_sap import ler_sap


def test_planos_base_deslocado_e_3_pontos():
    p = S.plano_base("XZ", 500)
    assert np.allclose(p.para_3d((100, 200)), [100, 500, 200]) and np.allclose(p.normal, [0, -1, 0])
    assert np.allclose(p.para_2d([100, 500, 200]), [100, 200])
    q = S.plano_deslocado(S.plano_base("XY"), 3000)
    assert np.allclose(q.para_3d((0, 0)), [0, 0, 3000])
    t = S.plano_3_pontos([0, 0, 0], [1000, 0, 0], [0, 1000, 1000])
    assert abs(t.distancia([500, 300, 300])) < 1e-9 and abs(t.distancia([0, 0, 1])) > 0.5
    with pytest.raises(ValueError):
        S.plano_3_pontos([0, 0, 0], [1, 0, 0], [2, 0, 0])
    assert np.allclose(S.plano_base("XY").raio([10, 20, 100], [10, 20, 50]), [10, 20, 0])


def test_retangulo_trava_hv_e_ponto_digitado():
    ls = S.retangulo(S.plano_base("XY", 3000), (0, 0), (6000, 4000))
    assert len(ls) == 4 and np.allclose(ls[1][1], [6000, 4000, 3000])
    uv, rel = S.travar_hv((0, 0), (1000, 40))
    assert rel == "H" and uv[1] == 0
    uv, rel = S.travar_hv((0, 0), (30, 1000))
    assert rel == "V" and uv[0] == 0
    assert np.allclose(S.ponto_digitado((100, 0), comprimento=2000, angulo=90), [100, 2000])
    assert np.allclose(S.ponto_digitado((100, 0), du=-50, dv=10), [50, 10])


def test_membro_estrutural_liga_troca_perfil_e_grava(tmp_path):
    m = M.novo_modelo()
    pl = S.plano_base("XZ", 0)
    for a, b in S.retangulo(pl, (0, 0), (6000, 3000)):          # pórtico: 2 pilares, viga e "linha de base"
        S.adicionar_linha(m, a, b, pl.nome)
    assert S.adicionar_linha(m, [0, 0, 0], [6000, 0, 0]) is None   # repetida
    S.adicionar_linha(m, [3000, 0, 3000], [3000, 0, 0], pl.nome)   # montante no meio da viga (T)
    ls = m.esboco["linhas"]
    pilares = [k for k, ln in enumerate(ls) if abs(ln["a"][0] - ln["b"][0]) < 1 and ln["a"][0] in (0, 6000)]
    viga = next(k for k, ln in enumerate(ls) if ln["a"][2] == 3000 and ln["b"][2] == 3000)
    r = S.membro_estrutural(m, pilares, "W250X32.7")
    assert len(r["novas"]) == 2
    r = S.membro_estrutural(m, [viga], "W310X38.7")
    assert len(m.barras) == 3
    meio = [k for k, ln in enumerate(ls) if ln["a"][0] == 3000 == ln["b"][0]]
    S.membro_estrutural(m, meio, "W150X22.5")                    # T no meio da viga: a viga é partida
    assert len(m.barras) == 5
    r = S.membro_estrutural(m, [viga], "W360X44")                # troca o perfil da viga (as duas metades)
    assert len(r["trocadas"]) == 2 and not r["novas"]
    assert sum(b["secao"] == "W360X44" for b in m.barras.values()) == 2
    sem = [ln for ln in ls if not ln["perfil"]]
    assert len(sem) == 1                                           # a linha de base continua só esboço
    m.esboco["planos"].append(S.plano_deslocado(S.plano_base("XY"), 3000, "Topo"))
    arq = M.escrever_s2k(m, tmp_path / "e.$2k")
    m2 = ler_sap(arq)
    assert len(m2.esboco["linhas"]) == 5 and m2.esboco["planos"][0].nome == "Topo"
    assert sorted(ln["perfil"] for ln in m2.esboco["linhas"]) == sorted(ln["perfil"] for ln in ls)
    assert np.allclose(m2.esboco["planos"][0].origem, [0, 0, 3000])


def test_plano_sugerido_e_o_que_tem_mais_linhas():
    """Regressão (08/dez, caso de validação no exe): o esboço abria em Z = 0 com o deck em Z = 36000."""
    m = M.novo_modelo()
    for a, b in S.retangulo(S.plano_base("XY", 36000), (0, 0), (8000, 5000)):
        S.adicionar_linha(m, a, b)
    S.adicionar_linha(m, [0, 0, 36000], [0, 0, 38000])
    p = S.plano_sugerido(m)
    assert p.nome == "Plano XY (Z = 36000)" and p in m.esboco["planos"]
    assert S.plano_sugerido(m) is p and len(m.esboco["planos"]) == 1        # não duplica


def test_cota_inteligente_comprimento_e_angulo():
    """Pedido (09/dez): desenhar a linha à mão e depois dar a dimensão e o ângulo, como no SOLIDWORKS."""
    from nucleo.conversor_sap import ModeloSAP
    m = ModeloSAP(*[{} for _ in range(9)])
    p = S.plano_base("XZ", 0.0)
    S.esboco_do_modelo(m)
    # viga em dois trechos e uma diagonal desenhada "à mão" saindo do meio; outra linha presa na ponta livre
    S.adicionar_linha(m, p.para_3d((0, 0)), p.para_3d((2000, 0)))
    viga2 = S.adicionar_linha(m, p.para_3d((2000, 0)), p.para_3d((4000, 0)))
    k = S.adicionar_linha(m, p.para_3d((2000, 0)), p.para_3d((2950, 1020)))
    j = S.adicionar_linha(m, p.para_3d((2950, 1020)), p.para_3d((2950, 3000)))
    ls = m.esboco["linhas"]
    assert S.ponta_fixa(m, k) == "a"                                  # presa à viga (2 linhas) × 1 linha
    S.cotar_linha(m, p, k, comprimento=1500, angulo=45)
    assert np.allclose(p.para_2d(ls[k]["b"]), (2000 + 1500 / 2 ** 0.5, 1500 / 2 ** 0.5))
    assert np.allclose(ls[j]["a"], ls[k]["b"])                       # a linha presa foi junto (coincidente)
    assert S.angulo_linha(p, ls[k]["a"], ls[k]["b"]) == pytest.approx(45)
    # ângulo em relação à viga: 30°, mesmo lado (para cima)
    S.cotar_linha(m, p, k, angulo=30, ref=viga2)
    assert S.angulo_entre(m, p, k, viga2) == pytest.approx(30)
    assert p.para_2d(ls[k]["b"])[1] > 0 and np.linalg.norm(ls[k]["b"] - ls[k]["a"]) == pytest.approx(1500)
    # só comprimento mantém a direção
    d0 = (ls[k]["b"] - ls[k]["a"]) / 1500
    S.cotar_linha(m, p, k, comprimento=1000)
    assert np.allclose((ls[k]["b"] - ls[k]["a"]) / 1000, d0) and np.allclose(ls[j]["a"], ls[k]["b"])
    # ponta que anda presa a um membro: não deixa
    ls[j]["perfil"] = "W250X32.7"
    with pytest.raises(ValueError):
        S.cotar_linha(m, p, k, comprimento=800)


def test_plano_criado_abre_reto_como_no_solidworks():
    """15/dez: plano por 3 pontos / por normal abria girado (u = 1º→2º ponto) ou de cabeça para baixo (normal +X/+Y,
    inverter normal). Agora v = Z projetado (para cima) e u deitado; plano horizontal: v = Y."""
    from nucleo.esboco_modelo.plano_ref import _inverter_normal, plano_normal
    t = S.plano_3_pontos([0, 0, 0], [700, 0, 700], [0, 1000, 0])            # 1º→2º ponto inclinado 45°
    assert np.allclose(t.v, [0, 0, 1]) and np.allclose(t.u, [0, 1, 0]) or np.allclose(t.u, [0, -1, 0])
    for n in ([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [1, 1, 0], [1, 0, 1]):
        p = plano_normal([0, 0, 0], n)
        nn = np.asarray(n, float) / np.linalg.norm(n)
        assert p.v[2] > 0 and abs(p.u[2]) < 1e-9 and np.allclose(p.normal, nn)      # em pé, u deitado
        q = _inverter_normal(p)
        assert np.allclose(q.normal, -nn) and q.v[2] > 0
    h = plano_normal([0, 0, 0], [0, 0, 1])
    assert np.allclose(h.u, [1, 0, 0]) and np.allclose(h.v, [0, 1, 0])
