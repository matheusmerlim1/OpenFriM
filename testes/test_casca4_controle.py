"""Casca-4 (13): controle de malha das cascas (nucleo/casca_controle, como o Controle de malha do SOLIDWORKS
Simulation) — em nós, barras ou furos das áreas: o elemento fica com o tamanho dado e volta ao geral pela razão de
transição; nas áreas (Delaunay com o campo, bordas pela integral de 1/h: malha conforme entre áreas vizinhas) e nas
paredes das barras convertidas (estações ao longo do eixo). Fica no .$2k; desfazer; Ver malha mostra as regiões."""
import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import casca_controle as CTL
from nucleo import modelador as MD


def _placa_dupla():
    """Duas áreas 400 × 200 lado a lado (aresta comum em x = 400), casca 10 mm, em CASCAS, malha 50."""
    m = MD.novo_modelo()
    MD.definir_secao_area(m, "CH", "casca", "A36", 10.0)
    n = {(x, y): MD.adicionar_no(m, x, y, 0.0) for x in (0, 400, 800) for y in (0, 200)}
    a1 = MD.adicionar_area(m, [n[0, 0], n[400, 0], n[400, 200], n[0, 200]], "CH")
    a2 = MD.adicionar_area(m, [n[400, 0], n[800, 0], n[800, 200], n[400, 200]], "CH")
    CC.definir_modelo(m, "cascas")
    CC.definir_geral(m, malha=50.0)
    return m, n, a1, a2


def test_adicionar_editar_remover_e_validar():
    m, n, a1, _ = _placa_dupla()
    k = CTL.adicionar(m, "nos", [n[400, 0]], 5.0, 1.3)
    assert CTL.listar(m) == [{"tipo": "nos", "ids": [n[400, 0]], "tam": 5.0, "razao": 1.3}]
    CTL.editar(m, k, tam=8.0)
    assert CTL.listar(m)[0]["tam"] == 8.0
    for args in (("cantos", [n[0, 0]], 5.0), ("nos", [999], 5.0), ("nos", [n[0, 0]], 0.0)):
        with pytest.raises(ValueError):
            CTL.adicionar(m, *args)
    with pytest.raises(ValueError):
        CTL.adicionar(m, "nos", [n[0, 0]], 5.0, 1.0)                 # razão < 1,05
    CTL.remover(m, k)
    assert CTL.listar(m) == [] and CTL.K_CTRL not in CC._v(m)


def test_campo_tamanho_e_alcance():
    m, n, a1, _ = _placa_dupla()
    CTL.adicionar(m, "nos", [n[400, 0]], 5.0, 1.5)
    c = CTL.Campo(m, 50.0)
    h = c(np.array([[400, 0, 0], [410, 0, 0], [500, 0, 0], [800, 200, 0]], float))
    assert h == pytest.approx([5.0, 10.0, 50.0, 50.0])              # 5 + 0,5·d, até o geral
    CC.definir_modelo(m, "barras")
    assert not CTL.Campo(m, 50.0)                                    # só em CASCAS


def test_posicoes_uniforme_e_simetrica():
    x = CTL.posicoes(400.0, lambda s: np.full(len(s), 50.0))
    assert x == pytest.approx(np.linspace(0, 400, 9))                # sem controle: a partição de sempre
    f = lambda s: 5.0 + 0.5 * s                                      # noqa: E731
    ida = CTL.posicoes(400.0, f)
    volta = 400.0 - CTL.posicoes(400.0, lambda s: f(400.0 - s))[::-1]
    assert ida == pytest.approx(volta, abs=1e-9)                     # a mesma partição dos dois lados
    assert np.diff(ida)[0] < 6.0 and np.diff(ida)[-1] > 40.0


def test_areas_vizinhas_refinadas_e_conformes():
    from nucleo.sap.chapas_sap import malhas_areas
    m, n, a1, a2 = _placa_dupla()
    sem = malhas_areas(m, 50.0, lambda a: "casca")[0]
    CTL.adicionar(m, "nos", [n[400, 0]], 5.0, 1.3)
    com = malhas_areas(m, 50.0, lambda a: "casca")[0]
    assert len(com[a1]["elem"]) > 2 * len(sem[a1]["elem"])
    for k in (a1, a2):                                               # a área inteira continua coberta
        P, el = com[k]["pts"], com[k]["elem"]
        A = sum(0.5 * np.linalg.norm(np.cross(P[e[1]] - P[e[0]], P[e[2]] - P[e[0]]))
                + (0.5 * np.linalg.norm(np.cross(P[e[2]] - P[e[0]], P[e[3]] - P[e[0]])) if e[3] != e[2] else 0)
                for e in el)
        assert A == pytest.approx(80000.0, rel=1e-6)
    borda = [np.unique(np.round(com[k]["pts"][np.abs(com[k]["pts"][:, 0] - 400) < 1e-6][:, 1], 6)) for k in (a1, a2)]
    assert len(borda[0]) > 8 and np.array_equal(borda[0], borda[1])  # mesmos nós na aresta comum (conforme)
    P = com[a1]["pts"]
    perto = np.linalg.norm(P - [400, 0, 0], axis=1)
    lados = [np.linalg.norm(P[e[0]] - P[e[1]]) for e in com[a1]["elem"] if perto[list(e)].min() < 1e-6]
    assert min(lados) < 10.0                                          # junto do nó: elementos pequenos


def test_barra_convertida_estacoes_graduadas():
    from nucleo import casca_conversao as CV
    m = MD.novo_modelo()
    from nucleo.edicao.secoes import secao_para
    s = secao_para(m, "W200X26.6", "A36")
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 3000, 0, 0)
    f = MD.adicionar_barra(m, a, b, s)
    CC.definir_modelo(m, "cascas")
    x0 = CV.converter(m).casca_mapa[f]["x"]
    CTL.adicionar(m, "nos", [a], 10.0, 1.3)
    x1 = CV.converter(m).casca_mapa[f]["x"]
    assert len(x1) > len(x0) and (len(x1) - 1) % 2 == 0
    assert np.diff(x1)[0] < 0.5 * np.diff(x0)[0] and np.diff(x1)[-1] >= 0.9 * np.diff(x0)[-1]


def test_fica_no_arquivo(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    m, n, *_ = _placa_dupla()
    CTL.adicionar(m, "nos", [n[400, 0]], 5.0, 1.3)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "c.$2k"), tmp_path / "t")
    assert CTL.listar(pj.sap) == CTL.listar(m)


def test_tamanho_minimo_pela_tolerancia():
    m, n, *_ = _placa_dupla()
    CTL.adicionar(m, "nos", [n[400, 0]], 0.1, 1.3)
    assert CTL.Campo(m, 50.0)(np.array([[400.0, 0, 0]]))[0] == pytest.approx(CTL.MIN_TOL * CC.tolerancia(m))


def _furo(ctrl: bool, forma: str = "quad"):
    """Chapa 1 500 × 500 × 10 com furo Ø 100 no centro (d/W = 0,2; 192 lados), tracionada: borda esquerda engastada
    numa viga rígida, 10 N/mm na viga da direita → σ nominal (bruta) = 1 MPa. Tolerância de união 0,05 mm."""
    from nucleo import casca_conversao as CV
    from nucleo import casca_forma as CF
    from nucleo.edicao.secoes import secao_para
    W, L, R = 500.0, 1500.0, 50.0
    m = MD.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    MD.definir_secao_area(m, "CH", "membrana", "A36", 10.0)
    c = [MD.adicionar_no(m, x, y, 0.0) for x, y in ((0, 0), (L, 0), (L, W), (0, W))]
    k = MD.adicionar_area(m, c, "CH")
    t = np.linspace(0, 2 * np.pi, 193)[:-1]
    m.areas[k]["furos"] = [[[L / 2 + R * np.cos(a), W / 2 + R * np.sin(a), 0.0] for a in t]]
    s = secao_para(m, "W200X26.6", "A36")
    fe, fd = MD.adicionar_barra(m, c[3], c[0], s), MD.adicionar_barra(m, c[1], c[2], s)
    for no in (c[0], c[3]):
        MD.definir_apoio(m, no, (True,) * 6)
    MD.carga_distribuida(m, "DEAD", fd, "X", 10.0)
    CC.definir_modelo(m, "cascas")
    CC.definir_geral(m, malha=50.0, tol=0.05)
    for f in (fe, fd):
        CV.definir(m, str(f), barra=True)
    CF.definir_geral(m, forma)
    if ctrl:
        CTL.adicionar(m, "furos", [k], 1.0, 1.3)
    return m


@pytest.mark.parametrize("forma", ["quad", "tri"])
def test_placa_com_furo_kt(tmp_path, forma):
    """Kt da chapa com furo à tração (Heywood: Kt líquido = 2 + (1 − d/W)³ = 2,512 → bruto 3,14). Sem controle
    (malha 50) o maior σ11 no furo fica em 1,79 (e o maior do modelo é o do canto engastado, uma singularidade);
    com o controle de 1 mm no furo, 3,11 — no centro do elemento, a 0,3 mm da borda (0,5 mm: 3,15; 0,25: 3,19)."""
    from nucleo.projeto import Projeto
    out = {}
    for ctrl in (False, True):
        m = _furo(ctrl, forma)
        pj = Projeto(str(tmp_path / f"{ctrl}.$2k"), str(tmp_path / f"t{ctrl}"), m)
        r = pj.rodar("DEAD", "1a", "interno")
        cs, P = pj.cascas("DEAD", r), pj.geometria("DEAD")["pontos"]
        cen = P[cs["quads"]].mean(axis=1)
        no_furo = np.hypot(cen[:, 0] - 750, cen[:, 1] - 250) < 60
        out[ctrl] = float(cs["s11"][no_furo].max())
    assert out[True] == pytest.approx(3.14, rel=0.03)
    assert out[False] < 0.9 * out[True]


def test_dialogo_adicionar_desfazer_e_ver_malha(j):  # noqa: F811
    from interface.janela import casca_vista as CVI
    from interface.janela.casca_ribbon import abrir_config
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = abrir_config(j)
    d.arvore.topLevelItem(0).setSelected(True)                       # a barra
    d.ctrl.sp_tam.setValue(20.0)
    d.ctrl.sp_razao.setValue(1.4)
    assert d.ctrl.adicionar("barras") == 0
    f = min(j.proj.sap.barras)
    assert CTL.listar(j.proj.sap) == [{"tipo": "barras", "ids": [f], "tam": 20.0, "razao": 1.4}]
    assert d.ctrl.lista.topLevelItemCount() == 1
    assert d.ctrl.adicionar("nos") == 1                               # as pontas da barra marcada
    assert CTL.listar(j.proj.sap)[1]["ids"] == sorted({j.proj.sap.barras[f]["i"], j.proj.sap.barras[f]["j"]})
    assert d.ctrl.adicionar("furos") is None and "furo" in d.lb_info.text()
    d.ctrl.lista.topLevelItem(1).setSelected(True)
    d.ctrl.sp_tam.setValue(15.0)
    assert d.ctrl.editar() and CTL.listar(j.proj.sap)[1]["tam"] == 15.0
    j.desfazer()
    assert CTL.listar(j.proj.sap)[1]["tam"] == 20.0
    j.ac_ver_malha.setChecked(True)
    txt = CVI.desenhar(j, j.vista)
    assert "Controles de malha: 2" in txt
    assert any(n.startswith("ver_malha_ctrl_") for n in j.vista.actors)
    j.ac_ver_malha.setChecked(False)
    d.ctrl.lista.clearSelection()
    d.ctrl.lista.topLevelItem(0).setSelected(True)
    assert d.ctrl.excluir() and len(CTL.listar(j.proj.sap)) == 1
    j.desfazer()
    j.desfazer()
    assert len(CTL.listar(j.proj.sap)) == 1


from testes.test_casca4_interface import app, j  # noqa: F401,E402
