"""Esboço 3D como no SOLIDWORKS (pedido 15/dez): a cota sai da própria linha (não da projeção dela no plano base,
lá embaixo) e, enquanto a linha é desenhada, aparecem o símbolo do plano seguido (setas vermelhas dos eixos que o Tab
escolhe), a projeção tracejada da linha nesse plano e a cota do comprimento saindo da linha."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import cota_geo as CG  # noqa: E402
from nucleo import esboco as S  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402
from interface.esboco import previa3d as P3  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


@pytest.fixture()
def janela(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def _linha_alta(j):
    """Esboço 3D: sobe 4 m em Z (plano XZ) e anda 1,8 m em Y lá em cima (plano YZ) — a linha do print do usuário."""
    e = j.esb
    e.entrar(plano=S.ESBOCO_3D)
    e.pe.sp_grade.setValue(100)
    e.usar("linha")
    e.clique(*_tela(j, (0, 0, 0)))
    e.tab_3d()                                            # XZ
    e.clique(*_tela(j, (0, 0, 4000)))
    e.tab_3d()                                            # YZ
    e.clique(*_tela(j, (0, 1800, 4000)))
    ls = j.proj.sap.esboco["linhas"]
    assert [tuple(np.round(ln["b"])) for ln in ls] == [(0, 0, 4000), (0, 1800, 4000)]
    return e, 1


def _dist_segmento(q, a, b):
    a, b, q = (np.asarray(x, float) for x in (a, b, q))
    t = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return float(np.linalg.norm(q - (a + t * (b - a))))


def test_plano_cota_passa_pela_linha_e_tab_nao_gira():
    """Núcleo: linha horizontal a 4 m com o plano base XY em Z = 0 → o plano da cota é o XY levado até a linha;
    com o lugar da cota gravado, trocar o plano base (Tab) não muda o plano da cota."""
    import types
    m = types.SimpleNamespace(esboco={"linhas": [{"id": 1, "a": np.array([0.0, 0, 4000]),
                                                   "b": np.array([0.0, 1800, 4000])}], "arcos": [], "pontos": []})
    xy = S.plano_3d("XY")
    p = CG.plano_cota(m, ["L1"], xy)
    assert p.distancia((0, 0, 4000)) == pytest.approx(0) and p.distancia((0, 1800, 4000)) == pytest.approx(0)
    pos = np.array([-500.0, 900, 4000])                       # cota posta ao lado, no plano horizontal da linha
    yz = S.plano_3d("YZ")
    p2 = CG.plano_cota(m, ["L1"], yz, pos)
    assert abs(float(p2.normal @ np.array([0, 0, 1.0]))) == pytest.approx(1)
    assert p2.distancia(pos) == pytest.approx(0) and p2.distancia((0, 0, 4000)) == pytest.approx(0)
    vertical = CG.plano_cota(m, ["L1"], xy, np.array([0.0, 900, 4600]))   # posta acima: plano vertical da linha
    assert abs(float(vertical.normal @ np.array([1.0, 0, 0]))) == pytest.approx(1)


def test_cota_do_esboco_3d_sai_da_linha(janela):
    """Bug (15/dez, print): a cota de 1800 da linha a 4 m de altura saía do plano XY em Z = 0."""
    j = janela
    e, k = _linha_alta(j)
    e.tab_3d()                                            # livre
    e.tab_3d()                                            # XY de novo, ancorado em Z = 0 (cadeia nova)
    e.usar("cota")
    ln = j.proj.sap.esboco["linhas"][k]
    e._clique_cota(*_tela(j, (ln["a"] + ln["b"]) / 2))
    e._pedir_valor = lambda *a, **kw: (1800.0, True)
    e._clique_cota(*_tela(j, (-400, 900, 4000)))
    c = j.proj.sap.esboco["cotas"][-1]
    assert c["tipo"] == "comprimento" and c["pos"][2] == pytest.approx(4000, abs=1)   # no plano da linha
    p = e.plano_da_cota(c["refs"], c["pos"])
    assert p.distancia(ln["a"]) == pytest.approx(0, abs=1e-6) and p.distancia(ln["b"]) == pytest.approx(0, abs=1e-6)
    px = e._px(j.vista)
    g = CG.geometria(j.proj.sap, c, p, px)
    chamadas = [(p.para_3d(a), p.para_3d(b)) for a, b in g["segs"]]
    for ponta in (ln["a"], ln["b"]):                      # cada linha de chamada começa junto da ponta da linha
        assert min(_dist_segmento(ponta, a, b) for a, b in chamadas) < 10 * px
    assert all(abs(q[2] - 4000) < 1 for s in chamadas for q in s)
    e.tab_3d()                                            # Tab não leva a cota para outro plano
    p2 = e.plano_da_cota(c["refs"], c["pos"])
    assert abs(float(p2.normal @ p.normal)) == pytest.approx(1) and p2.distancia(ln["a"]) == pytest.approx(0, abs=1e-6)
    e.desenhar(j.vista)                                   # desenha sem erro


def test_previa_3d_mostra_plano_projecao_e_cota(janela):
    """Desenhando a linha no esboço 3D: setas do plano seguido no último ponto, projeção tracejada e cota do
    comprimento; o Tab troca as setas para o novo plano."""
    j = janela
    e = j.esb
    e.entrar(plano=S.ESBOCO_3D)
    e.pe.sp_grade.setValue(100)
    e.usar("linha")
    e.clique(*_tela(j, (0, 0, 0)))
    e.clique(*_tela(j, (1000, 0, 0)))                     # cadeia continua de (1000, 0, 0), plano XY
    e.tab_3d()                                            # XZ pelo último ponto
    e.mover(*_tela(j, (1000, 0, 1500)))
    pl = j.vista
    for n in ("esb3_eixos", "esb3_setas", "esb3_cota", "esb3_txt"):
        assert n in pl.actors, n
    eixos = pl.actors["esb3_eixos"].GetMapper().GetInput().points
    assert np.allclose(eixos[:, 1], 0, atol=1e-6)        # setas no plano XZ (Y = 0)
    assert np.allclose(eixos[0], (1000, 0, 0))            # no último ponto
    e.tab_3d()                                            # YZ: as setas mudam de plano
    e.mover(*_tela(j, (1000, 800, 1500)))
    eixos = pl.actors["esb3_eixos"].GetMapper().GetInput().points
    assert np.allclose(eixos[:, 0], 1000, atol=1e-6)
    c3 = e._snap3d if e._snap3d is not None else e.plano.para_3d(e.cursor[0])
    if abs(e.plano.distancia(c3)) < 1e-6:                 # ponto no plano: sem projeção a mostrar
        assert "esb3_proj" not in pl.actors
    texto = pl.actors["esb3_txt"].GetInput()
    assert float(texto) == pytest.approx(np.linalg.norm(np.asarray(c3) - (1000, 0, 0)), abs=0.01)
    e.sair() if hasattr(e, "sair") else None


def test_projecao_tracejada_e_plano_da_linha():
    """Núcleo da prévia: projeção de uma linha inclinada no plano XY que passa pelo início, e o plano da cota
    contém a linha."""
    xy = S.plano_3d("XY")
    segs = P3.projecao(xy, (0, 0, 0), (1000, 500, 2000))
    assert np.allclose(segs[0][1], (1000, 500, 0)) and np.allclose(segs[1][1], (1000, 500, 2000))
    assert P3.projecao(xy, (0, 0, 0), (1000, 0, 0)) == []
    pc = P3.plano_da_linha(xy, (0, 0, 0), (0, 0, 2000))   # linha normal ao plano: cota no plano XZ
    assert pc.distancia((0, 0, 2000)) == pytest.approx(0) and abs(pc.normal @ np.array([0, 1.0, 0])) == pytest.approx(1)


def test_linha_tocada_mostra_pontas_e_meio(janela):
    """Pedido (15/dez): como no SOLIDWORKS, passar o mouse numa linha mostra as pontas e o ponto médio; a marca fica
    ao sair dela e clicar no meio começa a linha nova exatamente ali."""
    j = janela
    e = j.esb
    e.entrar(plano=S.ESBOCO_3D)
    e.pe.sp_grade.setValue(100)
    e.usar("linha")
    e.clique(*_tela(j, (0, 0, 0)))
    e.clique(*_tela(j, (2000, 0, 0)))
    e.usar("linha")                                       # termina a cadeia
    pl = j.vista
    pl.view_isometric()
    pl.reset_camera(bounds=(-500, 2500, -500, 2500, -500, 2000))   # a linha toda na tela
    pl.render()
    e.mover(*_tela(j, (1500, 0, 0)))                      # passa sobre a linha (longe do meio)
    assert e.dica_linha is not None and "esb_dica_meio" in pl.actors
    meio = pl.actors["esb_dica_meio"].GetMapper().GetInput().points[0]
    assert np.allclose(meio, (1000, 0, 0))
    e.mover(*_tela(j, (1000, 900, 0)))                    # sai da linha: a marca continua
    assert "esb_dica_meio" in pl.actors
    e.clique(*_tela(j, (1000, 0, 0)))                     # clica no meio: encaixa
    e.tab_3d()                                            # XZ
    e.clique(*_tela(j, (1000, 0, 1500)))
    pares = [(tuple(np.round(ln["a"])), tuple(np.round(ln["b"]))) for ln in j.proj.sap.esboco["linhas"]]
    assert ((1000, 0, 0), (1000, 0, 1500)) in pares        # a linha nova sai exatamente do meio
    e.usar("selecionar")
    assert "esb_dica_meio" not in pl.actors or e.dica_linha is None


def test_cota_entre_dois_pontos_no_esboco_3d(janela):
    """Pedido de 15/dez: pegar a cota clicando nos dois pontos da linha. No esboço 3D não há plano base e a cota
    horizontal/vertical que o cursor escolhia era recusada ('precisa de um plano'): agora é a distância real."""
    j = janela
    e, _ = _linha_alta(j)
    e.usar("cota")
    for p in ((0, 0, 4000), (0, 1800, 4000)):                # as duas pontas da 2ª linha
        e._clique_cota(*_tela(j, p))
    assert e._cota_pend == ["L1.b", "L2.b"]
    e._pedir_valor = lambda *a, **kw: (1500.0, True)
    assert e._clique_cota(*_tela(j, (-400, 900, 4300)))
    c = j.proj.sap.esboco["cotas"][-1]
    assert c["tipo"] == "distancia" and c["refs"] == ["L1.b", "L2.b"] and c["valor"] == pytest.approx(1500)
    ls = j.proj.sap.esboco["linhas"]
    assert np.linalg.norm(ls[1]["b"] - ls[1]["a"]) == pytest.approx(1500, abs=0.5)     # a linha seguiu a cota


def test_clicar_na_linha_mostra_o_comprimento_no_canto(janela):
    """Pedido de 15/dez (print do SOLIDWORKS: "Length: 11057.58mm"): clicar na linha com a seta mostra o tamanho no
    canto inferior direito; duas linhas: a soma; sair do esboço limpa."""
    j = janela
    e, _ = _linha_alta(j)
    e.usar("selecionar")
    e.clique(*_tela(j, (0, 900, 4000)))                     # meio da 2ª linha (1800 mm)
    assert e._lb_medida.text() == "Comprimento: 1800,00 mm"
    e.selecionar([0, 1])
    assert e._lb_medida.text() == "Comprimento total: 5800,00 mm (2 linhas)"
    e.selecionar([])
    assert e._lb_medida.text() == ""
    e.selecionar([0])
    e.sair()
    assert e._lb_medida.text() == ""
