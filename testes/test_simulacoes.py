"""Simulações completas pelo programa, como o usuário faz (09/dez: "faça testes com o programa, simulando casos e
análises de estruturas, desde modelar no programa, aplicar carregamento e analisar os dados"):

esboço (linhas digitadas) → Membro estrutural (perfil) → Fixação e cargas pelo PropertyManager (cliques nos nós e
barras da vista 3D) → combinação no painel Modelo → análise (como o F5 termina) → resultados na aba 6 (deslocamento,
esforços, tensões) conferidos com as fórmulas clássicas da resistência dos materiais. O peso próprio do perfil entra
na conta à mão (q_pp = A·γ).
"""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402

SEC = "W310X38.7"
XZ, XY = "Plano XZ (Y = 0)", "Plano XY (Z = 0)"


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class _Clique:
    def __init__(self, x, y):
        self.xy = (int(round(x)), int(round(y)))

    def GetEventPosition(self):
        return self.xy

    def GetControlKey(self):
        return 0

    def GetCommand(self, _tag):
        class _C:
            def SetAbortFlag(self, _):
                pass
        return _C()


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)                 # sem tela a vista nasce com 0 × 0 px
    yield j
    j.modificado = False
    j.close()


# ---- o que o usuário faz na tela --------------------------------------------------------------------------------
def desenhar(j, plano, linhas, perfil=SEC):
    """Esboço no plano, cada linha digitada (início u0, v0; comprimento; ângulo), e Membro estrutural em todas."""
    e = j.esb
    e.entrar(plano=plano)
    e.usar("linha")
    for (u0, v0), comp, ang in linhas:
        e.pe.sp_u0.setValue(u0)
        e.pe.sp_v0.setValue(v0)
        e.pe.rb_polar.setChecked(True)
        e.pe.sp_comp.setValue(comp)
        e.pe.sp_ang.setValue(ang)
        e.inserir_digitado()
        e.fim_cadeia()
    e.sair(True)
    e.abrir_membro(perfil)
    e._membro_sel(list(range(len(j.proj.sap.esboco["linhas"]))))
    e.aplicar_membro()
    m = j.proj.sap
    assert len(m.barras) >= len(linhas)
    j.camera({XZ: "xz", XY: "xy"}[plano])
    j.vista.render()
    return m


def clicar(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    ev = _Clique(*ren.GetDisplayPoint()[:2])
    j._clique_tela(ev, None)                       # apertar e soltar, como o mouse (o painel de cargas usa o soltar)
    j._soltou(ev, None)


def fixar(j, pontos, apoio):
    """Botão Fixação (painel de cargas no tipo apoio, 18/dez): clica nos nós, escolhe o apoio e ✓."""
    j._acoes_cm["Fixação"].trigger()
    for p in pontos:
        clicar(j, p)
    j.pcc.definir("apoio", apoio)
    assert j.cc_aplicar(), "Fixação não aplicada"


def forca_nos(j, padrao, pontos, F):
    """F = (Fx, Fy, Fz) em kN em CADA nó clicado (Cargas ▾ › Força no nó, direção Componentes)."""
    j.ac_cargas_menu["no"].trigger()
    j.pcc.definir("padrao", padrao)
    for p in pontos:
        clicar(j, p)
    j.pcc.definir("direcao", "comp")
    for k, v in zip(("fx", "fy", "fz"), F):
        j.pcc.definir(k, v)
    assert j.cc_aplicar(), "Força não aplicada"


def distribuida(j, padrao, meios, q):
    """q em kN/m para baixo (gravidade) nas barras clicadas (clique no meio de cada uma)."""
    j.ac_cargas_menu["dist"].trigger()
    j.pcc.definir("padrao", padrao)
    for p in meios:
        clicar(j, p)
    j.pcc.definir("direcao", "Gravity")
    j.pcc.definir("valor", q)
    assert j.cc_aplicar(), "Distribuída não aplicada"


def combinacao(j, nome="C1"):
    j.editor.e_comb.setText(nome)
    [b for b in j.editor.forms["Combinações"].findChildren(QtWidgets.QPushButton)      # painel da esquerda (22/dez)
     if b.text() == "Todos os padrões × 1"][0].click()
    assert nome in j.proj.sap.combos


def analisar(j, combos=("C1",), analise="1a", motor="interno"):
    """O que acontece ao fim do F5 (Rodar): roda cada combinação e mostra a aba 7 Resultados."""
    i = j.cb_analise.findData(analise)
    j.cb_analise.setCurrentIndex(i)
    rods = j._rodar_varias(list(combos), analise, motor)
    erros = [r for r in rods if isinstance(r, tuple)]
    assert not erros, erros
    j._rodaram(rods)
    assert j.cm.atual() == "7 Resultados"
    return rods


def no_em(m, p):
    return next(k for k, q in m.juntas.items() if np.allclose(q, p, atol=1e-6))


def props(m, sec=SEC):
    s = m.secoes[sec]
    mat = m.materiais[s["Material"]]
    return s, mat["E"], mat.get("gama", 0.0)


def G_de(m, sec=SEC):
    mat = m.materiais[m.secoes[sec]["Material"]]
    return mat["E"] / (2 * (1 + mat.get("nu", 0.3)))


def rot_no(j, rod, k):
    d = {r["Joint"]: r for r in j.proj.deslocamentos_juntas(rod)}[k]
    return np.array([d["R1"], d["R2"], d["R3"]])


def desloc_no(j, rod, k):
    d = {r["Joint"]: r for r in j.proj.deslocamentos_juntas(rod)}[k]
    return np.array([d["U1"], d["U2"], d["U3"]])


def esf_max(j, rod, comp, frames=None):
    return max(abs(r[comp]) for r in j.proj.esforcos(rod) if frames is None or r["Frame"] in frames)


# ---- casos ------------------------------------------------------------------------------------------------------
def test_viga_biapoiada_carga_distribuida(j, tmp_path):
    """L = 6 m, q = 10 kN/m + peso próprio. M = qL²/8, R = qL/2, δ = 5qL⁴/384EI; tensão = M/S."""
    L, q = 6000.0, 10.0
    m = desenhar(j, XZ, [((0, 0), L, 0)])
    fixar(j, [(0, 0, 0), (L, 0, 0)], "Garfo (U1 U2 U3 R1)")
    distribuida(j, "Q", [(L / 2, 0, 0)], q)
    combinacao(j)
    rod, = analisar(j)
    s, E, gama = props(m)
    qt = q + s["Area"] * gama                                 # N/mm (= kN/m)
    R = sorted(r["F3"] for r in j.proj.reacoes(rod))
    assert R == pytest.approx([qt * L / 2e3] * 2, rel=1e-3)
    assert esf_max(j, rod, "M3") == pytest.approx(qt * L ** 2 / 8 / 1e6, rel=1e-3)
    assert esf_max(j, rod, "V2") == pytest.approx(qt * L / 2e3, rel=1e-3)
    meio = [k for k, p in m.juntas.items() if abs(p[0] - L / 2) < 1]
    dz = min(desloc_no(j, rod, k)[2] for k in meio) if meio else \
        -float(np.abs(j.proj.deslocamentos_sap(rod)[:, 2]).max())
    flex = 5 * qt * L ** 4 / (384 * E * s["I33"])           # flexão (Euler-Bernoulli)
    cort = qt * L ** 2 / (8 * G_de(m) * s["AS2"])            # deformação por cortante (Timoshenko, como o SAP2000)
    assert -dz == pytest.approx(flex + cort, rel=2e-3)
    sig = j.proj.tensao_elementos(rod, "normal").max()
    S = min(s["S33Top"], s["S33Bot"])
    assert sig == pytest.approx(qt * L ** 2 / 8 / S, rel=1e-3)
    # o usuário troca o resultado pela aba 6 e vê o número no cabeçalho
    j.ac_res["esforco"].trigger()
    assert j.cb_vista.currentText() == "Esforço M3"
    j.ac_res["tensao"].trigger()
    import pyvista as pv
    cab = j._desenhar(pv.Plotter(off_screen=True), j.cb_vista.currentText(), "C1", rod, -1)
    assert "von Mises" in cab


def test_balanco_carga_na_ponta(j):
    """L = 3 m, P = 20 kN na ponta. δ = PL³/3EI, M = PL no engaste (+ peso próprio: qL²/2 e qL⁴/8EI)."""
    L, P = 3000.0, 20.0
    m = desenhar(j, XZ, [((0, 0), L, 0)])
    fixar(j, [(0, 0, 0)], "Engaste")
    forca_nos(j, "P", [(L, 0, 0)], (0, 0, -P))
    combinacao(j)
    rod, = analisar(j)
    s, E, gama = props(m)
    qpp = s["Area"] * gama
    Pn = P * 1e3
    M = Pn * L + qpp * L ** 2 / 2
    assert esf_max(j, rod, "M3") == pytest.approx(M / 1e6, rel=1e-3)
    d = -desloc_no(j, rod, no_em(m, (L, 0, 0)))[2]
    GA = G_de(m) * s["AS2"]
    flex = Pn * L ** 3 / (3 * E * s["I33"]) + qpp * L ** 4 / (8 * E * s["I33"])
    cort = Pn * L / GA + qpp * L ** 2 / (2 * GA)             # o cortante soma 4 % aqui (perfil curto e alto)
    assert d == pytest.approx(flex + cort, rel=2e-3)
    eng = next(r for r in j.proj.reacoes(rod) if r["Joint"] == no_em(m, (0, 0, 0)))
    assert abs(eng["M2"]) == pytest.approx(M / 1e6, rel=1e-3)   # momento de engaste (eixo global Y)


def test_portico_engastado_forca_horizontal(j):
    """Pórtico 6 × 3 m simétrico, bases engastadas, H = 30 kN no topo: cada base leva H/2 (simetria) e o equilíbrio
    global fecha (ΣFx = H; ΣM na base esquerda = 0)."""
    B, H, F = 6000.0, 3000.0, 30.0
    m = desenhar(j, XZ, [((0, 0), H, 90), ((0, H), B, 0), ((B, H), H, -90)])
    fixar(j, [(0, 0, 0), (B, 0, 0)], "Engaste")
    forca_nos(j, "VENTO", [(0, 0, H)], (F, 0, 0))
    j.proj.sap.padroes["DEAD"].peso_proprio = 0.0            # só o vento (para a simetria das reações)
    combinacao(j)
    rod, = analisar(j)
    R = j.proj.reacoes(rod)
    assert sum(r["F1"] for r in R) == pytest.approx(-F, rel=1e-6)
    assert [r["F1"] for r in R] == pytest.approx([-F / 2] * 2, rel=0.02)
    # momento em torno de Y na base esquerda: M_y = z·Fx − x·Fz (reações em z = 0; força no topo, x = 0)
    mom = sum(r["M2"] - m.juntas[r["Joint"]][0] / 1e3 * r["F3"] for r in R) + H / 1e3 * F
    assert mom == pytest.approx(0.0, abs=1e-6 * F * H / 1e3)
    topo = desloc_no(j, rod, no_em(m, (0, 0, H)))
    assert topo[0] > 0                                        # deriva para o lado da força


def test_viga_continua_dois_vaos(j):
    """Dois vãos iguais de 5 m, q uniforme: apoio central = 5qL/4, extremos = 3qL/8, M no apoio = qL²/8."""
    L, q = 5000.0, 12.0
    m = desenhar(j, XZ, [((0, 0), L, 0), ((L, 0), L, 0)])
    fixar(j, [(0, 0, 0), (L, 0, 0), (2 * L, 0, 0)], "Garfo (U1 U2 U3 R1)")
    distribuida(j, "Q", [(L / 2, 0, 0), (1.5 * L, 0, 0)], q)
    combinacao(j)
    rod, = analisar(j)
    s, E, gama = props(m)
    qt = q + s["Area"] * gama
    R = {round(m.juntas[r["Joint"]][0]): r["F3"] for r in j.proj.reacoes(rod)}
    # hiperestática: apoio central pela compatibilidade da viga 2L (flexão + cortante)
    EI, GA, Lt = E * s["I33"], G_de(m) * s["AS2"], 2 * L
    d_q = 5 * qt * Lt ** 4 / (384 * EI) + qt * Lt ** 2 / (8 * GA)
    d_1 = Lt ** 3 / (48 * EI) + Lt / (4 * GA)
    Rc = d_q / d_1
    assert Rc == pytest.approx(5 * qt * L / 4, rel=0.01)       # ≈ 5qL/4 (sem cortante seria exato)
    assert R[round(L)] == pytest.approx(Rc / 1e3, rel=1e-3)
    assert R[0] == pytest.approx((qt * Lt - Rc) / 2e3, rel=1e-3) and R[round(2 * L)] == pytest.approx(R[0], rel=1e-6)
    assert esf_max(j, rod, "M3") == pytest.approx(abs(qt * Lt ** 2 / 8 - Rc * Lt / 4) / 1e6, rel=1e-3)   # ≈ qL²/8
