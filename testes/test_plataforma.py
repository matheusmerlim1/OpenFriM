"""Plataforma sobre esboço (pedido de 17/dez: "um botão chamado plataforma... cria o esboço e ele gera uma plataforma,
ajusta tubos, distância, altura"): contorno fechado (retângulo, L côncavo, pentágono, triângulo) → montantes nos cantos,
nos lados e na grade, longarinas, travessas no espaçamento ou na quantidade pedida, guarda-corpo e diagonais; a
feature (tipo "plataforma" do trelica3d) com tubos afastados, abraçadeiras, apoios, .$2k e análise sem matriz
singular; nenhum tubo sem abraçadeira."""
import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import andaime_plataforma as AP
from nucleo import en12811_geo as G
from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.andaime_exc import barras_por_tubo

RET = [(0, 0, 0), (5000, 0, 0), (5000, 2400, 0), (0, 2400, 0)]
L_ = [(0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (2000, 2000, 0), (2000, 4000, 0), (0, 4000, 0)]
PENT = [(0, 0, 0), (4000, 0, 0), (5000, 2500, 0), (2000, 4500, 0), (-1000, 2500, 0)]
TRI = [(0, 0, 0), (4000, 0, 0), (1000, 3000, 0)]


def _feature(P, **par):
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    ids = [S.nova_linha(e, P[k], P[(k + 1) % len(P)])["id"] for k in range(len(P))]
    par = {"altura": 3000.0, "nivel": 2000.0, "vao_c": 2000.0, "vao_l": 1500.0, **par}
    return m, T3.nova(m, "plataforma", ids[:1], **par)


def test_retangulo_igual_a_grade_do_andaime():
    """5 × 2,4 m, vãos 2,5 × 1,2 m, piso a 2 m (um nível): 9 montantes + 8 postes do guarda-corpo, longarinas nos
    lados compridos e na linha do meio, travessas de ponta nos lados curtos e 5 linhas de travessa (espaçamento 1 m →
    833 mm) com 100 mm sobrando de cada lado; guarda-corpo em 3 alturas nos 8 vãos do contorno."""
    segs = AP.plataforma(RET, 2000.0, 2000.0, 2500.0, 1200.0, base=False)
    assert AP.resumo(segs) == {"montante": 17, "longarina": 6 + 3 * 8, "travessa": 4 + 5 * 2, "diagonal": 8}
    g = AP.planta(AP.quadro(RET)[4], 2500.0, 1200.0)
    assert sorted(g["mont"]) == [(s, t) for s in (0.0, 2500.0, 5000.0) for t in (0.0, 1200.0, 2400.0)]
    assert [round(x) for x, _ in g["trav"]] == [833, 1667, 2500, 3333, 4167]
    assert g["trav"][0][1] == [(-100.0, 1200.0), (1200.0, 2500.0)]
    topo = max(max(a[2], b[2]) for a, b, _ in segs)
    assert topo == pytest.approx(3000.0)                       # corrimão 1 m acima do piso


def test_travessas_por_quantidade_e_sem_guarda_corpo():
    q = AP.plataforma(RET, 2000.0, 2000.0, 2500.0, 1200.0, base=False, modo_t="quantidade", n_t=3, guarda=False,
                      diagonais="nenhum")
    assert AP.resumo(q) == {"montante": 9, "longarina": 6, "travessa": 4 + (2 * 3 + 1) * 2}
    assert max(max(a[2], b[2]) for a, b, _ in q) == pytest.approx(2000.0)


def test_niveis_intermediarios_e_pe():
    """Piso a 5 m em níveis de até 2 m: 3 trechos por montante; longarinas e travessas principais em cada nível (e no
    pé), as intermediárias só no piso."""
    segs = AP.plataforma(RET, 5000.0, 2000.0, 2500.0, 1200.0, guarda=False, diagonais="nenhum")
    zs = sorted({round(float(a[2])) for a, b, p in segs if p == "longarina"})
    assert zs == [0, 1667, 3333, 5000]
    piso = [a for a, b, p in segs if p == "travessa" and round(float(a[2])) == 5000]
    meio = [a for a, b, p in segs if p == "travessa" and round(float(a[2])) == 1667]
    assert len(piso) == 14 and len(meio) == 4 + 2               # travessas de ponta + a da linha do meio


def test_contorno_concavo_sem_tubo_fora_da_planta():
    """L côncavo: nenhum tubo de piso passa pelo recorte (s > 2000 e t > 2000), além das pontas de 100 mm."""
    segs = AP.plataforma(L_, 3000.0, 2000.0, 1500.0, 1500.0, guarda=False)
    for a, b, p in segs:
        if p in ("longarina", "travessa"):
            for q in (a, (a + b) / 2, b):
                assert not (q[0] > 2000.0 + 101 and q[1] > 2000.0 + 101), (p, a, b)
    g = AP.planta(AP.quadro(L_)[4], 1500.0, 1500.0)                # lado maior = eixo X: (s, t) = (x, y)
    assert {(0, 0), (2000, 2000), (4000, 2000), (0, 4000)} <= {(round(s), round(t)) for s, t in g["mont"]}


def test_lado_inclinado_dividido_e_giro():
    P2 = AP.quadro(PENT)[4]
    g = AP.planta(P2, 2000.0, 1500.0)
    for p, q, papel in g["lados"]:
        assert np.hypot(q[0] - p[0], q[1] - p[1]) <= 2000.0 + 1.0
    assert all(AP.no_contorno(P2, p) for p in g["borda"]) and len(g["borda"]) >= 5
    O, u, v, n, _ = AP.quadro(RET, 90.0)
    assert abs(u @ np.array([0, 1.0, 0])) == pytest.approx(1.0) and n[2] == pytest.approx(1.0)


def test_erros():
    with pytest.raises(ValueError, match="não é plano"):
        AP.quadro([(0, 0, 0), (1000, 0, 0), (1000, 1000, 500), (0, 1000, 0)])
    with pytest.raises(ValueError, match="maiores que zero"):
        AP.plataforma(RET, 0.0)
    with pytest.raises(ValueError, match="espaçamento"):
        AP.plataforma(RET, 2000.0, esp_t=0.0)
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (3000, 0, 0))
    S.nova_linha(e, (3000, 0, 0), (3000, 2000, 0))
    with pytest.raises(ValueError, match="FECHADO"):
        T3.nova(m, "plataforma", [e["linhas"][0]["id"]])


@pytest.mark.parametrize("P", [RET, L_, PENT, TRI], ids=["retangulo", "L", "pentagono", "triangulo"])
def test_feature_afastada_com_abracadeiras_e_apoios(P):
    """Feature com tubos afastados: todo tubo que não é montante tem ao menos uma abraçadeira; pés apoiados."""
    m, t = _feature(P)
    assert t["nome"] == "Plataforma-1" and t["afastados"] and t["apoio"] == "rotula"
    reais = [(a, b, p) for a, b, p, _ in T3.tubos(m, t)]
    abr = [f for f in t["barras"] if LT.eh_ligacao(m, f)]
    nos_abr = {m.barras[f][q] for f in abr for q in ("i", "j")}
    tubos_b = [f for f in t["barras"] if not LT.eh_ligacao(m, f)]
    for (a, b, p), fs in zip(reais, barras_por_tubo(m, reais, tubos_b)):
        assert fs and ({m.barras[f][q] for f in fs for q in ("i", "j")} & nos_abr), (p, a, b)
    assert len(m.restricoes) == len(AP.planta(AP.quadro(P)[4], 2000.0, 1500.0)["mont"])
    assert {x["feature"] for x in AB.abracadeiras(m)} == {t["nome"]}


def test_editar_remover_e_salvar(tmp_path):
    from nucleo.projeto import Projeto
    m, t = _feature(RET, altura=2000.0, plat_gc="sem")
    n0 = len(t["barras"])
    T3.editar(m, t["nome"], plat_modo_t="quantidade", plat_n_t=0)
    assert len(t["barras"]) < n0
    a, b, p, _ = next(x for x in T3.tubos(m, t) if x[2] == "travessa")
    trav = next(f for f in barras_por_tubo(m, [(a, b, p)], t["barras"])[0] if not LT.eh_ligacao(m, f))
    T3.remover_tubos(m, [trav])
    assert len(t["removidos"]) == 1
    M.escrever_s2k(m, tmp_path / "p.$2k")
    m2 = Projeto.abrir(tmp_path / "p.$2k").sap
    t2 = S.esboco_do_modelo(m2)["trelicas"][0]
    assert t2["tipo"] == "plataforma" and t2["plat_gc"] == "sem" and t2["plat_modo_t"] == "quantidade"
    assert t2["removidos"] == t["removidos"] and len(T3.segmentos(m2, t2)) == len(T3.segmentos(m, t))


def test_en12811_ve_a_plataforma_e_analise_roda(tmp_path):
    from nucleo.projeto import Projeto
    m, t = _feature(PENT)
    assert [x["nome"] for x in G.andaimes(m)] == [t["nome"]]
    geo = G.geometria(m, t)
    assert abs(geo["U"] @ AP.quadro(PENT)[1]) == pytest.approx(1.0) and 3000.0 in [round(z) for z in geo["z"]]
    assert G.travessas(geo, 3000.0)
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    r = Projeto(tmp_path / "a.$2k", tmp_path / "t", m).rodar("D", "1a", "interno")
    assert np.isfinite(r.final.desloc).all() and np.abs(r.final.desloc[:, :3]).max() < 10.0
