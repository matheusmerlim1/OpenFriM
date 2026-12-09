"""Biblioteca de perfis do SOLIDWORKS: esboço → contorno → propriedades, forma e orientação; catálogo local."""
import json
import math

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import perfis_sw as P


def poligono(pts):
    return [["L", *pts[i], *pts[(i + 1) % len(pts)]] for i in range(len(pts))]


def perfil_i(d=200.0, bf=100.0, tf=10.0, tw=6.0, dx=0.0):
    h, w = d / 2, bf / 2
    pts = [(-w, -h), (w, -h), (w, -h + tf), (tw / 2, -h + tf), (tw / 2, h - tf), (w, h - tf), (w, h), (-w, h),
           (-w, h - tf), (-tw / 2, h - tf), (-tw / 2, -h + tf), (-w, -h + tf)]
    return poligono([(x + dx, y + 300) for x, y in pts])        # fora da origem, como nos esboços do SW


def test_i_sem_raios_bate_com_secao_parametrica():
    e = P.perfil(perfil_i(), "w (SOLIDWORKS teste)")
    ref = M.secao_parametrica("x", "I", "A36", 200, 100, 10, 6)
    assert e["forma"] == "I"
    assert (e["d"], e["bf"]) == pytest.approx((200, 100))
    assert (e["tf"], e["tw"]) == pytest.approx((10, 6))
    for k, kr in (("A", "Area"), ("Ix", "I33"), ("Iy", "I22"), ("Zx", "Z33"), ("Zy", "Z22"), ("Sx", "S33Top")):
        assert e[k] == pytest.approx(ref[kr], rel=1e-9), k


def test_i_desenhado_deitado_e_girado():
    pts = perfil_i()
    deitado = [[s[0], s[2], -s[1], s[4], -s[3]] for s in pts]     # (x, y) → (y, −x)
    e = P.perfil(deitado, "x")
    assert e["forma"] == "I" and e["d"] == pytest.approx(200) and e["bf"] == pytest.approx(100)


def test_raio_de_concordancia_soma_area():
    """Quadrado 100 com um canto arredondado (r = 10): área = 100² − (1 − π/4)·10²."""
    segs = [["L", 0, 0, 90, 0], ["A", 90, 0, 100, 10, 90, 10, 1], ["L", 100, 10, 100, 100], ["L", 100, 100, 0, 100],
            ["L", 0, 100, 0, 0]]
    an = P.aneis_de_segmentos(segs)
    assert P.propriedades(an)["A"] == pytest.approx(1e4 - (1 - math.pi / 4) * 100, rel=2e-4)


def test_arco_horario_e_anti_horario():
    ccw = P._arco(10, 0, 0, 10, 0, 0, 1)
    cw = P._arco(10, 0, 0, 10, 0, 0, -1)
    assert ccw[len(ccw) // 2][0] > 0 and ccw[len(ccw) // 2][1] > 0          # quarto de volta pelo 1º quadrante
    assert cw[len(cw) // 2][0] < 0 or cw[len(cw) // 2][1] < 0               # três quartos, pelo outro lado


def test_u_vira_com_dorso_em_menos_3():
    pts = [(0, 0), (80, 0), (80, 200), (0, 200), (0, 190), (72, 190), (72, 10), (0, 10)]   # dorso em +x
    e = P.perfil(poligono(pts), "c")
    assert e["forma"] == "C"
    ext = np.array(e["contorno"][0])
    assert e["tw"] == pytest.approx(8) and e["tf"] == pytest.approx(10)
    assert e["x"] < e["bf"] / 2                              # centroide perto do dorso
    dorso = {tuple(p) for p in ext[ext[:, 0] == -40]}         # o dorso (altura inteira) está em x = −b/2
    assert dorso == {(-40, -100), (-40, 100)}


def test_cantoneira_talao_em_menos2_mais3_e_offset():
    pts = [(0, 0), (100, 0), (100, 10), (10, 10), (10, 150), (0, 150)]      # talão em (0, 0): x−, y−
    e = P.perfil(poligono(pts), "l")
    s = e["secao"]
    assert e["forma"] == "L" and s["Shape"] == "Angle"
    assert s["CGOffset2"] < 0 and s["CGOffset3"] > 0          # centroide junto do talão (−2, +3)
    assert s["I23"] > 0
    assert (s["tf"], s["tw"]) == pytest.approx((10, 10))
    assert s["Area"] == pytest.approx(100 * 10 + 140 * 10)


def test_te_vira_com_mesa_em_cima():
    pts = [(-50, 0), (50, 0), (50, 12), (4, 12), (4, 120), (-4, 120), (-4, 12), (-50, 12)]   # mesa embaixo
    e = P.perfil(poligono(pts), "t")
    s = e["secao"]
    assert e["forma"] == "T" and s["Shape"] == "Tee" and s["CGOffset2"] > 0
    assert (s["tf"], s["tw"]) == pytest.approx((12, 8))


def test_tubo_redondo_e_caixao():
    e = P.perfil([["C", 5, 5, 50], ["C", 5, 5, 45]], "pipe")
    assert e["forma"] == "Pipe" and e["D"] == pytest.approx(100) and e["t"] == pytest.approx(5)
    assert e["A"] == pytest.approx(math.pi * (50 ** 2 - 45 ** 2), rel=5e-3)
    caixa = poligono([(0, 0), (100, 0), (100, 150), (0, 150)]) + poligono([(5, 8), (5, 142), (95, 142), (95, 8)])
    e = P.perfil(caixa, "hss")
    s = e["secao"]
    assert e["forma"] == "Box" and s["Shape"] == "Box/Tube"
    assert (s["tf"], s["tw"]) == pytest.approx((8, 5))
    assert s["Area"] == pytest.approx(100 * 150 - 90 * 134)


def test_barra_redonda_retangular_e_geral():
    assert P.perfil([["C", 0, 0, 10]], "r")["secao"]["Shape"] == "Circle"
    assert P.perfil(poligono([(0, 0), (40, 0), (40, 10), (0, 10)]), "r")["secao"]["Shape"] == "Rectangular"
    hexa = poligono([(10 * math.cos(k * math.pi / 3), 10 * math.sin(k * math.pi / 3)) for k in range(6)])
    assert P.perfil(hexa, "h")["secao"]["Shape"] == "General"
    z = poligono([(0, 0), (60, 0), (60, 8), (8, 8), (8, 200), (-52, 200), (-52, 192), (0, 192)])
    e = P.perfil(z, "z")
    assert e["secao"]["Shape"] == "General" and abs(e["secao"]["I23"]) > 0


def test_contorno_aberto_vira_aviso():
    segs = poligono([(0, 0), (10, 0), (10, 10), (0, 10)])[:-1]
    cat, avisos = P.catalogo_de_brutos({"ansi/x.sldlfp": {"A1": segs, "B 2": perfil_i()}})
    assert "B_2" in cat and "A1" not in cat and avisos and "contorno aberto" in avisos[0]
    assert cat["B_2"]["familia"] == "x (SOLIDWORKS ansi)"


def test_nome_repetido_ganha_sufixo_da_pasta():
    cat, _ = P.catalogo_de_brutos({"ansi/w.sldlfp": {"W8x10": perfil_i()}, "CISC/w.sldlfp": {"W8x10": perfil_i()}},
                                  existentes={"W150X29.8"})
    assert set(cat) == {"W8x10", "W8x10_ANSI"} or set(cat) == {"W8x10", "W8x10_CISC"}


@pytest.fixture
def catalogo_sw(tmp_path, monkeypatch):
    cat, _ = P.catalogo_de_brutos({
        "ansi/w section.sldlfp": {"W8x10": perfil_i()},
        "ansi/l angle.sldlfp": {"L4x4x1/2": poligono([(0, 0), (100, 0), (100, 10), (10, 10), (10, 100), (0, 100)])}})
    arq = tmp_path / "perfis_solidworks.json"
    arq.write_text(json.dumps(cat), encoding="utf-8")
    monkeypatch.setattr(P, "ARQ_CATALOGO", arq)
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    yield cat
    P.carregar.cache_clear()
    M.catalogo.cache_clear()


def test_sem_arquivo_catalogo_vazio(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "ARQ_CATALOGO", tmp_path / "nada.json")
    P.carregar.cache_clear()
    try:
        assert P.carregar() == {}
    finally:
        P.carregar.cache_clear()


def test_catalogo_do_modelador_junta_o_do_solidworks(catalogo_sw):
    cat = M.catalogo()
    assert "W8x10" in cat and "W150X29.8" in cat
    s = M.secao_catalogo("W8x10", "A36")
    assert s["Shape"] == "I/Wide Flange" and s["Area"] == pytest.approx(catalogo_sw["W8x10"]["A"])
    s = M.secao_catalogo("L4x4x1/2", "A572Gr50")
    assert s["Shape"] == "Angle" and s["Material"] == "A572Gr50" and s["SectionName"] == "L4x4x1/2"
    m = M.novo_modelo()
    nome = M.secao_para(m, "L4x4x1/2", "A36")
    assert m.secoes[nome]["Shape"] == "Angle" and "I23" in m.secoes[nome]


def test_secao_para_sap_nao_mexe_em_cantoneira(catalogo_sw):
    s = M.secao_catalogo("L4x4x1/2", "A36")
    assert M.secao_para_sap("L4x4x1/2", s)["Area"] == s["Area"]


def test_vista_3d_usa_o_contorno_real(catalogo_sw):
    from nucleo import perfil_3d
    s = M.secao_catalogo("L4x4x1/2", "A36")
    rs = perfil_3d.aneis(s)
    assert len(rs[0]) == 6                                    # o contorno do esboço, não a cantoneira genérica
    s_editada = dict(s, t3=s["t3"] * 2)                       # seção mudada à mão: volta à forma pelas dimensões
    assert perfil_3d.aneis(s_editada)[0].max() == pytest.approx(s["t3"])


def test_grupos_do_seletor_tem_a_norma_do_solidworks(catalogo_sw):
    from interface.esboco_ui import grupos_perfis
    g = grupos_perfis()
    assert g["SOLIDWORKS ansi"]["w section"] == ["W8x10"]
    assert list(g).index("AISC") < list(g).index("SOLIDWORKS ansi")


def test_fibras_pelo_contorno_tem_area_exata_e_centro_no_centroide(catalogo_sw):
    from nucleo.opensees import _fibras
    s = M.secao_catalogo("L4x4x1/2", "A36")
    linhas = _fibras(7, 3, s, 1.0)
    fib = [list(map(float, ln.split()[1:4])) for ln in linhas if ln.strip().startswith("fiber")]
    a = np.array(fib)
    assert a[:, 2].sum() == pytest.approx(s["Area"])
    assert abs((a[:, 0] * a[:, 2]).sum()) / s["Area"] < 0.5    # y centrado (mm)
    assert abs((a[:, 1] * a[:, 2]).sum()) / s["Area"] < 0.5    # z centrado
