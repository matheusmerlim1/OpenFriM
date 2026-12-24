"""Treliça com perfis por função (17/dez): U/cantoneira/2L/caixão do catálogo ou paramétricos (mm ou polegadas),
orientação automática + giro, inserção no vértice, excentricidade, opções de geometria (Pratt/Howe/Warren com
montantes, faces com diagonal, planta a cada N, recuo) e os dois casos do pedido: (A) 4 cantoneiras nos cantos com
travamentos em cantoneira; (B) treliça plana de banzos em U 3" × 1/8" e montantes/diagonais em L 1 1/2" × 1/8"."""
import math
from pathlib import Path

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo import trelica_geo as TG
from nucleo import trelica_perfis as TP
from nucleo.perfil_3d import eixos_barra
from nucleo.projeto import Projeto

L1 = 'L 1.1/2"x1/8"'
U3 = 'U 3"x1.1/2"x1/8"'


def _conta(segs):
    out = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def test_medidas_em_polegadas_e_nome_canonico():
    assert TP.comprimento('1.1/2"') == pytest.approx(38.1)
    assert TP.comprimento('1-1/2"') == pytest.approx(38.1)
    assert TP.comprimento("1/8") == pytest.approx(3.175)
    assert TP.comprimento('3"') == pytest.approx(76.2) and TP.comprimento("76,2") == pytest.approx(76.2)
    with pytest.raises(ValueError):
        TP.comprimento("abc")
    assert TP.canonico(U3) == "U 76.2x38.1x3.175"
    assert TP.canonico('L 1 1/2" x 1/8"') == TP.canonico(L1) == "L 38.1x38.1x3.175"
    assert TP.canonico('2L 1.1/2"x1/8"+8') == "2L 38.1x38.1x3.175+8"
    assert TP.canonico("Pipe50STD") == "Pipe50STD" and TP.parametrico("W250X32.7") is None


def test_propriedades_dos_parametricos():
    """U dobrado: A = (d + 2(b − t))·t; cantoneira: I23 > 0 (talão em (−2, +3)) e rz pelo círculo de Mohr; 2L:
    simétrica (I23 = 0), o dobro da área e o contorno de 2 anéis para a vista 3D."""
    u = TP.secao_dict(None, TP.canonico(U3))
    assert u["Shape"] == "Channel" and u["Area"] == pytest.approx((76.2 + 2 * (38.1 - 3.175)) * 3.175, rel=1e-3)
    ln = TP.secao_dict(None, TP.canonico(L1))
    assert ln["Shape"] == "Angle" and ln["I23"] > 0 and ln["Area"] == pytest.approx((2 * 38.1 - 3.175) * 3.175)
    c, r = (ln["I33"] + ln["I22"]) / 2, math.hypot((ln["I33"] - ln["I22"]) / 2, ln["I23"])      # círculo de Mohr
    assert math.sqrt((c - r) / ln["Area"]) == pytest.approx(7.52, abs=0.05)   # rz de L1.5×1.5×1/8 (cantos vivos)
    d = TP.secao_dict(None, TP.canonico('2L 1.1/2"x1/8"+8'))
    assert d["Shape"] == "Double Angle" and d["I23"] == 0 and d["Area"] == pytest.approx(2 * ln["Area"])
    assert len(d["Contorno"]) == 2 and d["t2"] == pytest.approx(2 * 38.1 + 8)
    assert TP.forma(None, "SHS 50x3") == "Box/Tube" and TP.forma(None, "nada") == ""


def test_padroes_novos_faces_planta_e_recuo():
    a, b = (0, 0, 0), (6000, 0, 0)
    assert _conta(TG.trelica_linha(a, b, 2, 500, 500, padrao="warren_m")) == {"banzo": 12, "montante": 7,
                                                                              "diagonal": 6}
    pr = TG.trelica_linha(a, b, 2, 500, 500, padrao="pratt")
    ho = TG.trelica_linha(a, b, 2, 500, 500, padrao="howe")
    alto = [d for d in pr if d[2] == "diagonal" and d[0][0] == 0][0]       # 1º painel: Pratt sai de cima
    assert alto[0][2] > 0 and [d for d in ho if d[2] == "diagonal" and d[0][0] == 0][0][0][2] < 0
    meio = [d for d in pr if d[2] == "diagonal" and d[0][0] == 5000][0]    # simétrica: último painel sobe
    assert meio[0][2] < meio[1][2]
    lat = _conta(TG.trelica_linha(a, b, 4, 500, 500, faces="laterais"))
    assert lat["diagonal"] == 2 * 2 * 6 and lat["montante"] == 28
    assert _conta(TG.trelica_linha(a, b, 4, 500, 500, planta="passo", planta_n=2))["planta"] == 2 * 4
    rec = TG.trelica_linha(a, b, 2, 500, 500, recuo0=500, recuo1=-500, pontas="nenhuma")
    xs = [p[0] for s in rec for p in s[:2]]
    assert min(xs) == pytest.approx(500) and max(xs) == pytest.approx(6500)
    with pytest.raises(ValueError, match="recuos"):
        TG.trelica_linha(a, b, 2, 500, 500, recuo0=4000, recuo1=3000)


def _nova(**par):
    m = M.novo_modelo()
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (3000, 0, 0))
    return m, T3.nova(m, "linha", [ln["id"]], painel=500.0, padrao="warren_m", pontas="nenhuma", **par)


def _eixos(m, f):
    b = m.barras[f]
    xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
    return xi, xj, *eixos_barra(xi, xj, b["ang"])[1:]


def test_padrao_com_tubos_nao_muda_nada():
    m, t = _nova(tubos=3)
    assert all(m.barras[f].get("ang", 0) == 0 and m.barras[f].get("cardinal", 10) == 10 and
               not m.barras[f].get("jt_off") for f in t["barras"])


def test_caso_b_plana_banzo_U_abas_para_dentro_e_cantoneiras():
    m, t = _nova(tubos=2, h0=300.0, p_banzo=U3, p_montante=L1, p_diagonal=L1)
    assert t["p_banzo"] == "U 76.2x38.1x3.175"                            # guardado em mm
    secs = {m.barras[f]["secao"] for f in t["barras"]}
    assert secs == {"U 76.2x38.1x3.175", "L 38.1x38.1x3.175"}
    assert not any("ABRAC" in s for s in m.secoes)                        # perfil aberto: sem abraçadeira
    for f in t["barras"]:
        xi, xj, e2, e3 = _eixos(m, f)
        if m.barras[f]["secao"].startswith("U"):                          # abas (+3) para o outro banzo
            assert e3[2] * -np.sign(xi[2]) == pytest.approx(1.0)
            assert abs(e2[1]) == pytest.approx(1.0)                        # alma deitada, ⟂ ao plano
        else:                                                             # cantoneira: uma aba no plano e a
            assert max(abs(e3[1]), abs(e2[1])) == pytest.approx(1.0)       # outra ⟂ (2 ↔ 3 trocam com o sentido
            # da barra: a forma no espaço é a mesma — test_trelica_giro_trechos, 18/dez)
    T3.editar(m, t["nome"], g_banzo=180.0)                                # virada: abas para fora
    f = next(f for f in t["barras"] if m.barras[f]["secao"].startswith("U"))
    xi, _, _, e3 = _eixos(m, f)
    assert e3[2] * np.sign(xi[2]) == pytest.approx(1.0)


def test_caso_a_quatro_cantoneiras_vertice_no_canto():
    m, t = _nova(tubos=4, b0=300.0, h0=300.0, planta="passo", planta_n=2, p_banzo=L1, p_montante=L1,
                 p_diagonal=L1, p_planta=L1, i_banzo="vertice")
    banzos = [f for f in t["barras"] if abs(m.juntas[m.barras[f]["j"]][0] - m.juntas[m.barras[f]["i"]][0]) == 500
              and np.allclose(m.juntas[m.barras[f]["j"]][1:], m.juntas[m.barras[f]["i"]][1:])]
    assert len(banzos) == 4 * 6
    for f in banzos:
        xi, _, e2, e3 = _eixos(m, f)
        dentro = -np.sign(xi[1:])                                         # do canto para o centro (y, z)
        assert m.barras[f]["cardinal"] == 1                               # talão no nó
        for v in (e2, -e3):                                               # as duas abas ao longo das faces
            assert abs(v[0]) < 1e-9 and np.isclose(np.abs(v[1:]), [1, 0]).all() or \
                np.isclose(np.abs(v[1:]), [0, 1]).all()
            assert float(v[1:] @ dentro) == pytest.approx(1.0)
    faces = [f for f in t["barras"] if f not in banzos and m.barras[f]["secao"].startswith("L")]
    assert faces and all(m.barras[f]["cardinal"] == 10 for f in faces)


def test_excentricidade_e_gravar_reabrir(tmp_path):
    m, t = _nova(tubos=2, h0=300.0, p_banzo=U3, p_montante=L1, p_diagonal=L1, e_diagonal=12.0, faces_d="todas",
                 recuo0=0.0, planta_n=3.0)
    dg = [f for f in t["barras"] if m.barras[f].get("jt_off")]
    assert dg and all(np.linalg.norm(m.barras[f]["jt_off"]["i"]) == pytest.approx(12.0) for f in dg)
    arq = tmp_path / "trel.$2k"
    M.escrever_s2k(m, arq)
    t2 = S.esboco_do_modelo(Projeto.abrir(arq).sap)["trelicas"][0]
    for k in ("p_banzo", "p_diagonal", "g_banzo", "e_diagonal", "i_banzo", "faces_d", "planta_n", "recuo0"):
        assert t2[k] == t[k], k


def _rodar(tmp_path, **par):
    m, t = _nova(**par)
    zmin = min(c[2] for c in m.juntas.values())
    zmax = max(c[2] for c in m.juntas.values())
    for j, c in m.juntas.items():
        if abs(c[2] - zmin) < 1 and (abs(c[0]) < 1 or abs(c[0] - 3000) < 1):
            M.definir_apoio(m, j, (abs(c[0]) < 1, True, True, False, False, False))
    topo = [j for j, c in m.juntas.items() if abs(c[2] - zmax) < 1 and abs(c[0] - 1500) < 1]
    for j in topo:
        M.carga_nodal(m, "DEAD", j, (0, 0, -2000.0 / len(topo), 0, 0, 0))
    m.arquivo = str(tmp_path / "t.$2k")
    p = Projeto(Path(m.arquivo), tmp_path / "trab", m)
    r = p.rodar(p.combos[0], "1a", "interno")
    return m, t, p, float(np.abs(p.deslocamentos_sap(r)[:, 2]).max())


@pytest.mark.parametrize("caso", ["A", "B"])
def test_analise_e_aisc_dos_dois_casos(tmp_path, caso):
    """3 m, peso próprio + 2 kN no meio: flecha pequena e TODAS as barras verificadas pela AISC (U e cantoneira)."""
    par = dict(tubos=4, b0=300.0, h0=300.0, planta="passo", planta_n=2, p_banzo=L1, p_montante=L1, p_diagonal=L1,
               p_planta=L1, i_banzo="vertice") if caso == "A" else \
        dict(tubos=2, h0=300.0, p_banzo=U3, p_montante=L1, p_diagonal=L1)
    m, t, p, u = _rodar(tmp_path, **par)
    assert 0.05 < u < 3.0
    res = p.verificar_aisc("1a", motor="interno")
    assert set(res) == set(m.barras)
    assert all(0 <= r["razao"] < 1 for r in res.values()) and max(r["razao"] for r in res.values()) > 0.01
    eqs = {r["detalhes"].get("compressao", {}).get("modo", "") for f, r in res.items() if m.barras[f]["secao"].startswith("L")}
    assert any("E3" in e or "E4" in e for e in eqs)


def test_aisc_cantoneira_compressao_pura_a_mao():
    """L 1 1/2" × 1/8", L = 500 mm, Fy 250, ASD, como o SAP2000 (24/dez): sem a E5; Fe = o menor entre a E3 no eixo z
    (π²E/(L/rz)²) e a flexo-torção E4; Fcr = 0,658^(Fy/Fe)·Fy, Pc = Fcr·A/1,67; H2-1 (soma linear)."""
    from nucleo.normas.aisc360_16 import Secao, verificar_barra
    s = TP.secao_dict(None, TP.canonico(L1))
    sec = Secao.do_sap(s)
    est = {"C": [{"x": x, "P": -5000.0, "V2": 0, "V3": 0, "T": 0, "M2": 0.0, "M3": 0.0} for x in (0, 250, 500)]}
    r = verificar_barra(sec, 200000, 0.3, 250, 500, est, "ASD")
    dc = r.detalhes["compressao"]
    rz = r.detalhes["rz"]
    assert dc["Fe"] <= np.pi ** 2 * 200000 / (500 / rz) ** 2 * (1 + 1e-12) and "E5" not in dc["modo"]
    Pc = 250 * 0.658 ** (250 / dc["Fe"]) * dc["Ae"] / 1.67
    assert r.razao == pytest.approx(5000 / Pc, rel=1e-6) and r.tipo == "H2-1"
    est = {"C": [{"x": x, "P": 0.0, "V2": 0, "V3": 0, "T": 0, "M2": 0.0, "M3": 1e5} for x in (0, 250, 500)]}
    r = verificar_barra(sec, 200000, 0.3, 250, 500, est, "ASD")                  # M3 se divide em w e z (45°)
    assert r.detalhes["Mrx"] == pytest.approx(1e5 / 2 ** 0.5, rel=1e-6)
    assert r.detalhes["Mry"] == pytest.approx(1e5 / 2 ** 0.5, rel=1e-6)


def test_abracadeira_de_andaime_nao_prende_em_cantoneira():
    from nucleo import ligar_features as LF
    m, t = _nova(tubos=2, h0=300.0, p_banzo=L1, p_montante="Pipe50STD", p_diagonal=L1)
    fs = t["barras"]
    assert {LF._redonda(m, f) for f in fs} == {True, False}
    assert not any(LF._redonda(m, f) for f in fs if m.barras[f]["secao"].startswith("L"))
