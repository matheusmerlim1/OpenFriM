"""Leitura de peça soldada do SOLIDWORKS (parte pura): perfil pelo esboço, material, ângulo, ponto de inserção e
espelho de cada barra pelo corte do sólido (pedido de 09/dez: "ler um arquivo solidworks e sap, identificar as linhas,
o perfil escolhido e o material")."""
import math

import numpy as np
import pytest

from nucleo import leitor_sw as L
from nucleo import perfis_sw as P
from nucleo.perfil_3d import eixos_barra


def _ret(x0, y0, x1, y1):
    return [["L", x0, y0, x1, y0], ["L", x1, y0, x1, y1], ["L", x1, y1, x0, y1], ["L", x0, y1, x0, y0]]


def _poli(pts):
    return [["L", *pts[k], *pts[(k + 1) % len(pts)]] for k in range(len(pts))]


U = _poli([(0, 0), (75, 0), (75, 10), (8, 10), (8, 190), (75, 190), (75, 200), (0, 200)])     # U 200×75
I = _poli([(-50, -100), (50, -100), (50, -90), (4, -90), (4, 90), (50, 90), (50, 100), (-50, 100), (-50, 90),
           (-4, 90), (-4, -90), (-50, -90)])                                                     # I 200×100
LD = _poli([(0, 0), (100, 0), (100, 8), (8, 8), (8, 60), (0, 60)])                               # L 100×60×8


def _corte(segs, a, b, ang, cardinal=10, resto=(0.0, 0.0), espelho=False):
    """Contorno do sólido no meio da barra: o perfil (no sistema do programa) girado de ang, com a linha passando no
    ponto cardinal (+ resto, no sistema do perfil)."""
    ent = P.perfil(segs, "t")
    aneis = [np.asarray(r, float) for r in ent["contorno"]]
    if espelho:
        aneis = [np.c_[-r[:, 0], r[:, 1]] for r in aneis]
    # posição do ponto cardinal pedido no sistema do perfil
    from nucleo.perfil_3d import CAIXA, centroide_secao
    allp = np.vstack(aneis)
    lo, hi = allp.min(axis=0), allp.max(axis=0)
    centro, meia = (lo + hi) / 2, (hi - lo) / 2
    if cardinal == 10:
        pk = centroide_secao(aneis)
    else:
        f3, f2 = CAIXA[cardinal]
        pk = centro - np.array([f3 * meia[0], -f2 * meia[1]])
    linha = pk + np.asarray(resto)
    a, b = np.asarray(a, float), np.asarray(b, float)
    _, e2, e3 = eixos_barra(a, b, ang)
    pts = L._reamostrar(aneis, 2.0) - linha
    mid = (a + b) / 2
    return (mid + pts[:, :1] * e3 + pts[:, 1:] * e2).tolist()


def _dados(segs, barras, material="ASTM A36 Steel", perfil="U200X75"):
    return {"arquivo": "x.SLDPRT", "material": material,
            "membros": [{"recurso": "Membro estrutural1", "perfil": perfil, "biblioteca": "c:/lib/u.sldlfp",
                         "material": "", "segs": segs, "barras": barras}]}


@pytest.mark.parametrize("ang", [0.0, 90.0, 180.0, 270.0, 30.0])
@pytest.mark.parametrize("card", [10, 8, 1, 6])
def test_angulo_e_ponto_de_insercao_do_canal(ang, card):
    a, b = [0, 0, 0], [3000, 0, 0]
    m, r = L.modelo_de_sw(_dados(U, [{"a": a, "b": b, "corte": _corte(U, a, b, ang, card)}]))
    (f,) = r["barras"]
    bb = m.barras[f]
    assert bb["ang"] % 360 == pytest.approx(ang % 360, abs=0.2)          # U sem simetria de 180°: ângulo único
    assert bb["cardinal"] == card and "jt_off" not in bb
    assert bb["secao"] == "U200X75" and m.secoes["U200X75"]["Shape"] == "Channel"


@pytest.mark.parametrize("ang", [0.0, 45.0, 90.0, 200.0])
def test_viga_i_em_coluna_e_inclinada(ang):
    for a, b in (([0, 0, 0], [0, 0, 4000]), ([0, 0, 0], [2000, 1000, 1500])):
        m, r = L.modelo_de_sw(_dados(I, [{"a": a, "b": b, "corte": _corte(I, a, b, ang, 10)}], perfil="I200"))
        bb = m.barras[r["barras"][0]]
        assert (bb["ang"] - ang) % 180 == pytest.approx(0, abs=0.3) or (bb["ang"] - ang) % 180 == pytest.approx(180, abs=0.3)
        assert bb["cardinal"] == 10


def test_linha_fora_dos_pontos_cardinais_vira_deslocamento_do_no():
    a, b = [0, 0, 0], [3000, 0, 0]
    m, r = L.modelo_de_sw(_dados(I, [{"a": a, "b": b, "corte": _corte(I, a, b, 0.0, 10, resto=(0.0, 30.0))}],
                                 perfil="I200"))
    bb = m.barras[r["barras"][0]]
    assert bb["cardinal"] == 10
    off = bb["jt_off"]
    assert off["sis"] == "Local"
    # linha 30 mm acima do centroide (eixo 2) → o eixo da barra fica 30 mm abaixo da linha (−30 em 2), ou o simétrico
    assert abs(off["i"][1]) == pytest.approx(30, abs=1.0) and abs(off["i"][2]) < 1.0


def test_cantoneira_espelhada_vira_secao_espelhada():
    a, b = [0, 0, 0], [0, 2500, 0]
    m, r = L.modelo_de_sw(_dados(LD, [{"a": a, "b": b, "corte": _corte(LD, a, b, 0.0, 10)},
                                      {"a": [500, 0, 0], "b": [500, 2500, 0],
                                       "corte": _corte(LD, [500, 0, 0], [500, 2500, 0], 0.0, 10, espelho=True)}],
                                 perfil="L100X60X8"))
    f1, f2 = r["barras"]
    assert m.barras[f1]["secao"] == "L100X60X8"
    assert m.barras[f2]["secao"] == "L100X60X8-ESP"
    s1, s2 = m.secoes["L100X60X8"], m.secoes["L100X60X8-ESP"]
    assert s1["Area"] == pytest.approx(s2["Area"])
    assert np.sign(s1.get("I23", 0)) == -np.sign(s2.get("I23", 0))


def test_propriedades_pelo_esboco_e_material_da_biblioteca(monkeypatch):
    from nucleo import materiais
    mt = materiais.Material("ASTM A36 Steel", "Aço carbono", "SOLIDWORKS Materials", 200000.0, 0.26, 7.7e-5, 250.0,
                            400.0)
    monkeypatch.setattr(materiais, "bibliotecas", lambda: {"sw": [mt]})
    a, b = [0, 0, 0], [3000, 0, 0]
    m, r = L.modelo_de_sw(_dados(U, [{"a": a, "b": b, "corte": _corte(U, a, b, 0.0)}]))
    s = m.secoes["U200X75"]
    area = 75 * 10 * 2 + 8 * 180
    assert s["Area"] == pytest.approx(area)
    assert s["Material"] == "A36Steel" and m.materiais["A36Steel"]["nu"] == 0.26
    assert r["materiais"] == ["A36Steel"] and not r["avisos"]


def test_material_desconhecido_ou_vazio_vira_a36_com_aviso():
    a, b = [0, 0, 0], [3000, 0, 0]
    for mat in ("", "Liga inventada XYZ"):
        m, r = L.modelo_de_sw(_dados(U, [{"a": a, "b": b, "corte": _corte(U, a, b, 0.0)}], material=mat))
        assert m.secoes["U200X75"]["Material"] == "A36"
        assert any("A36" in t for t in r["avisos"])


def test_porticos_ligados_e_linhas_do_esboco():
    """Linhas que se encontram viram o mesmo nó; cada membro vira linha de esboço com o perfil."""
    from nucleo.esboco import esboco_do_modelo
    pts = [([0, 0, 0], [0, 0, 3000]), ([0, 0, 3000], [4000, 0, 3000]), ([4000, 0, 3000], [4000, 0, 0])]
    barras = [{"a": a, "b": b, "corte": _corte(I, a, b, 0.0)} for a, b in pts]
    m, r = L.modelo_de_sw(_dados(I, barras, perfil="I200"))
    assert len(m.barras) == 3 and len(m.juntas) == 4
    ls = esboco_do_modelo(m)["linhas"]
    assert len(ls) == 3 and all(ln["perfil"] == "I200" for ln in ls)


def test_sem_corte_usa_padrao_e_mesmo_perfil_reaproveita_secao():
    m, r = L.modelo_de_sw({"membros": [
        {"recurso": "M1", "perfil": "I200", "segs": I, "barras": [{"a": [0, 0, 0], "b": [1000, 0, 0]}]},
        {"recurso": "M2", "perfil": "I200", "segs": I, "barras": [{"a": [0, 1000, 0], "b": [1000, 1000, 0]}]},
        {"recurso": "M3", "perfil": "", "segs": [], "barras": [{"a": [0, 0, 0], "b": [0, 0, 1]}]}]})
    assert len(r["barras"]) == 2 and list(m.secoes) == ["I200"]
    assert all(m.barras[f]["ang"] == 0.0 and m.barras[f]["cardinal"] == 10 for f in r["barras"])
    assert any("M3" in t for t in r["avisos"])


def test_secao_lida_volta_igual_do_s2k(tmp_path):
    """A geometria do perfil (para a vista 3D) e o deslocamento do nó sobrevivem a salvar e reabrir."""
    from nucleo.conversor_sap import ler_sap
    from nucleo.modelador import escrever_s2k
    from nucleo.perfil_3d import aneis
    a, b = [0, 0, 0], [3000, 0, 0]
    m, r = L.modelo_de_sw(_dados(LD, [{"a": a, "b": b, "corte": _corte(LD, a, b, 90.0, 10, resto=(0, 20))}],
                                 perfil="L100X60X8"))
    escrever_s2k(m, tmp_path / "x.$2k")
    m2 = ler_sap(tmp_path / "x.$2k")
    s = next(iter(m2.secoes.values()))
    assert len(aneis(s)[0]) == len(m.secoes[s["SectionName"]]["Contorno"][0])
    f = next(iter(m2.barras))
    assert m2.barras[f]["ang"] == pytest.approx(m.barras[r["barras"][0]]["ang"])
    assert m2.barras[f].get("jt_off")


def test_perfil_editado_volta_do_s2k_com_a_geometria(tmp_path):
    """Bug achado em 09/dez: o "Editado" voltava do .$2k como texto e a vista 3D quebrava."""
    from nucleo import modelador as M
    from nucleo import perfil_editavel as E
    from nucleo.conversor_sap import ler_sap
    from nucleo.perfil_3d import aneis
    m = M.novo_modelo()
    M.garantir_material(m, "A36")
    m.secoes["X1"] = E.secao("X1", "A36", "I", dict(d=300, bf=150, tf=10, tw=6, r=8))
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1000, 0, 0), "X1")
    M.escrever_s2k(m, tmp_path / "t.$2k")
    s = ler_sap(tmp_path / "t.$2k").secoes["X1"]
    assert s["Editado"]["forma"] == "I" and len(aneis(s)[0]) > 20


def test_geometria_antiga_em_repr_do_python_ainda_le():
    from nucleo.conversor_sap import _geometria
    assert _geometria("{'forma': 'I', 'd': 300.0}") == {"forma": "I", "d": 300.0}
    assert _geometria("lixo{") is None


def test_encaixe_angulo_arbitrario_e_erro_pequeno():
    ent = P.perfil(U, "t")
    a, b = [0, 0, 0], [0, 3000, 1000]
    for ang in (12.5, 137.0, 301.0):
        S = L.corte_2d({"a": a, "b": b, "corte": _corte(U, a, b, ang, 10)})
        r = L.encaixar(ent["contorno"], S)
        assert r["erro"] < 1.0
        assert min(abs(r["ang"] - ang), 360 - abs(r["ang"] - ang)) < 0.3 or \
            abs(((r["ang"] - ang) % 360) - 180) < 0.3
        assert math.hypot(*r["linha"]) >= 0


def test_u_e_te_deitados_no_esboco_sao_reconhecidos():
    """Biblioteca da empresa (09/dez): o U vem com a alma na horizontal e era lido como tê."""
    deitado = [[s[0], s[2], -s[1], s[4], -s[3]] for s in U]                # U girado 90°
    assert P.perfil(deitado, "t")["forma"] == "C"
    assert P.perfil(deitado, "t")["A"] == pytest.approx(P.perfil(U, "t")["A"])
    T = _poli([(-60, 0), (60, 0), (60, 10), (5, 10), (5, 120), (-5, 120), (-5, 10), (-60, 10)])   # tê de cabeça p/ baixo
    assert P.perfil(T, "t")["forma"] == "T"
    T_deitado = [[s[0], s[2], -s[1], s[4], -s[3]] for s in T]
    assert P.perfil(T_deitado, "t")["forma"] == "T"


TE = _poli([(-70, 0), (70, 0), (70, 8.9), (3.2, 8.9), (3.2, 199.6), (-3.2, 199.6), (-3.2, 8.9), (-70, 8.9)])


def test_linha_num_vertice_do_perfil_vira_cardinal_mais_deslocamento():
    """p67W (09/dez): a linha passava na quina da alma do tê (vértice do esboço, "Localizar perfil" do SOLIDWORKS);
    o encaixe aceitava o perfil torto 1,25°. Agora: 180° exatos + deslocamento do nó."""
    a, b = [0, 0, 0], [0, 2800, 0]
    ent = P.perfil(TE, "t")
    aneis = [np.asarray(r, float) for r in ent["contorno"]]
    quina = min(L._vertices(aneis), key=lambda v: (v[1], abs(v[0] - 3.2)) if v[1] < -50 else (1e9, 0))
    allp = np.vstack(aneis)
    resto = quina - np.array([0.0, allp[:, 1].min()])                # em relação ao ponto 2 (base, meio)
    m, r = L.modelo_de_sw(_dados(TE, [{"a": a, "b": b, "corte": _corte(TE, a, b, 180.0, 2, resto=tuple(resto))}],
                                 perfil="WT205X19.4"))
    bb = m.barras[r["barras"][0]]
    assert bb["ang"] == pytest.approx(180.0, abs=0.05)
    assert bb.get("jt_off") and not r["avisos"][1:]
    br = {"a": a, "b": b, "corte": _corte(TE, a, b, 180.0, 2, resto=tuple(resto))}
    assert L.erro_barra(m, r["barras"][0], br["corte"]) < 0.5


def test_corte_do_meio_contaminado_usa_outro_corte():
    """heli (09/dez): o plano no meio da viga caía na face da mesa de outra viga do mesmo membro."""
    a, b = [0, 0, 0], [0, 800, 0]
    bom = _corte(I, a, b, 0.0, 7)
    sujo = bom + [[x, 400.0, z] for x in np.linspace(0, 380, 80) for z in (0.0,)]   # mesa vizinha no plano
    m, r = L.modelo_de_sw(_dados(I, [{"a": a, "b": b, "corte": sujo, "cortes": [bom, bom]}], perfil="I200"))
    bb = m.barras[r["barras"][0]]
    assert L.erro_barra(m, r["barras"][0], bom) < 0.5 and not [t for t in r["avisos"] if "encaixou" in t]


def test_dois_membros_na_mesma_linha_avisa():
    """peça grande (15/dez): W200 x 22,5 e W250 x 38,5 na MESMA linha do esboço — a 2ª barra sumia sem aviso."""
    a, b = [0, 0, 0], [3000, 0, 0]
    dados = {"arquivo": "x.sldprt", "material": "", "membros": [
        {"recurso": "W250", "perfil": "W250", "segs": I, "barras": [{"a": a, "b": b, "corte": _corte(I, a, b, 0.0)}]},
        {"recurso": "W200", "perfil": "W200", "segs": LD, "barras": [{"a": a, "b": b, "corte": _corte(LD, a, b, 0.0)}]}]}
    m, r = L.modelo_de_sw(dados, tol=1.0)
    assert len(m.barras) == 1 and m.barras[next(iter(m.barras))]["secao"] == "W250"
    assert any("W200" in t and "sobrepostos" in t for t in r["avisos"])


def test_tubo_sem_esboco_usa_o_nome_e_o_resto_fica_no_esboco():
    """Pino.SLDPRT (15/dez): tubo 'sem esboço do perfil — ignorado'. O tubo sai do nome (Ø × parede); membro sem
    perfil nenhum deixa as linhas no esboço (sem perfil) para o usuário modelar depois."""
    from nucleo.esboco import esboco_do_modelo
    from nucleo.sw_sem_perfil import tubo_pelo_nome
    assert tubo_pelo_nome("TUBO SCH. 80 Ø168,30 x 10,97 ESP. mm") == [["C", 0, 0, 84.15], ["C", 0, 0, 84.15 - 10.97]]
    assert tubo_pelo_nome("W 250 x 38,5") == []
    dados = {"arquivo": "Pino.sldprt", "material": "", "membros": [
        {"recurso": "Tubo(1)", "perfil": "TUBO SCH. 80 Ø168,30 x 10,97 ESP. mm", "segs": [],
         "barras": [{"a": [0, 0, 0], "b": [0, 0, 2000]}]},
        {"recurso": "Especial(1)", "perfil": "PERFIL DA EMPRESA", "segs": [],
         "barras": [{"a": [1000, 0, 0], "b": [1000, 0, 2000]}, {"a": [1000, 0, 2000], "b": [3000, 0, 2000]}]}]}
    m, r = L.modelo_de_sw(dados, tol=1.0)
    assert len(m.barras) == 1
    sec = m.secoes[m.barras[next(iter(m.barras))]["secao"]]
    assert sec["Shape"] == "Pipe" and sec["t3"] == pytest.approx(168.3, abs=0.5)
    sem = [ln for ln in esboco_do_modelo(m)["linhas"] if not ln["perfil"]]
    assert len(sem) == 2 and any("só no esboço" in a for a in r["avisos"])
