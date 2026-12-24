"""Figuras dos chumbadores na memória (24/dez, pedido "ajuste o OpenFriM para gerar essas imagens certas"): planta das
bases com UM rótulo curto por grupo/apoio e sem sobreposição (caixas calculadas e as do PNG desenhado), croqui de cada
configuração com as barras na posição real (ex, ey), o grupo com as barras de todos os apoios e o contorno dos
montantes, cotas de borda iguais às da verificação, uma figura por configuração (não por apoio nem por combinação).
Modelo genérico: 4 pilares tubulares (4 chumbadores, ressalto 300 × 300), 2 pilares treliçados (4 montantes, ressalto
comum 400 × 400, 1 chumbador por montante na quina), 1 pilar direto na laje e 1 com placa de base."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_croqui as CQ
from nucleo import chumbadores_geom as G
from nucleo import chumbadores_planta as PL
from nucleo import modelador as M
from nucleo.projeto import Projeto

E = 102.3
TUB = dict(ligacao="ressalto", n=4, tipo="pre", d="3/4", material="F1554-36", hef=350, fc=25, bx=300, by=300, hp=300,
           laje=150, fator=1.0)
CT = dict(ligacao="ressalto", n=1, tipo="pre", d="5/8", material="F1554-36", hef=400, fc=25, bx=400, by=400, hp=300,
          laje=150, fator=1.0)


def _pilar(m, x, y, sec):
    a, b = M.adicionar_no(m, x, y, 0), M.adicionar_no(m, x, y, 6000)
    M.adicionar_barra(m, a, b, sec)
    M.definir_apoio(m, a, (True,) * 6)
    return a, b


def projeto(tmp_path, combos=("C1", "C2", "C3", "C4")):
    """Galpão genérico com as 4 configurações (A ressalto, B grupo, C laje, D placa)."""
    from nucleo.sap.modelo_sap import Padrao
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    m.secoes["M"] = dict(M.secao_catalogo("HSS73X5.2", "A36"), SectionName="M")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["WIND"] = Padrao("WIND", tipo="Wind")
    topos = []
    for x in (0, 8000, 16000, 24000):
        a, b = _pilar(m, x, 0, "T")
        CH.definir(m, a, TUB)
        topos.append(b)
    for k, xc in enumerate((4000, 20000)):
        bs = []
        for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            a, b = _pilar(m, xc + E * sx, 9000 + E * sy, "M")
            CH.definir(m, a, {**CT, "ex": sx * E, "ey": sy * E, "grupo": f"CT{k + 1}"})
            bs.append(b)
        for i in range(4):
            M.adicionar_barra(m, bs[i], bs[(i + 1) % 4], "M")
        topos.append(bs[0])
    a, b = _pilar(m, 12000, 9000, "T")
    CH.definir(m, a, dict(ligacao="laje", n=4, tipo="pre", d="3/4", material="F1554-36", hef=200, fc=25, laje=300,
                          fator=1.0))
    topos.append(b)
    a, b = _pilar(m, 12000, 4500, "T")
    CH.definir(m, a, dict(ligacao="placa", linhas=2, colunas=2, sx=200, sy=200, tipo="pre", d="3/4",
                          material="F1554-36", hef=300, fc=25, ha=600, fator=1.0))
    topos.append(b)
    for i, j in ((0, 1), (1, 2), (2, 3), (4, 6), (6, 5), (7, 1), (7, 2), (3, 5), (0, 4)):
        M.adicionar_barra(m, topos[i], topos[j], "T")
    for t in topos:
        M.carga_nodal(m, "DEAD", t, (0, 0, -20e3, 0, 0, 0))
        M.carga_nodal(m, "WIND", t, (1.5e3, 0, 21e3, 0, 0, 0))
    fat = {"C1": [("DEAD", 1.0)], "C2": [("DEAD", 1.4)], "C3": [("DEAD", 0.9), ("WIND", 1.0)],
           "C4": [("DEAD", 1.0), ("WIND", 0.6)]}
    for c in combos:
        M.definir_combinacao(m, c, fat[c])
    m.arquivo = str(tmp_path / "galpao.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m)


@pytest.fixture(scope="module")
def caso(tmp_path_factory):
    from nucleo import chumbadores_combos as CC
    p = projeto(tmp_path_factory.mktemp("galpao"))
    res = CH.resultados(p, CC.rodadas(p, [p.rodar("C1", "1a", "interno")]))
    return p, res, CQ.configuracoes(res)


def _sobrepoe(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def test_configuracoes_uma_por_tipo_e_grupo_como_uma(caso):
    _, res, cfgs = caso
    assert [c["letra"] for c in cfgs] == ["A", "B", "C", "D"]
    a, b, c, d = cfgs
    assert len(a["apoios"]) == 4 and a["grupo"] is None
    assert [u["grupo"] for u in b["unidades"]] == ["CT1", "CT2"] and len(b["P"]) == 4
    assert "ressalto comum 400 × 400 × 300" in b["texto"] and "laje" in c["texto"] and len(d["apoios"]) == 1


def test_um_rotulo_por_grupo_curto_e_sem_sobreposicao(caso):
    from nucleo.memoria_calculo.secao_chumbador_fig import medir
    p, res, cfgs = caso
    L = PL.layout(p.sap, res, cfgs, medir)
    txt = [r["texto"] for r in L["rotulos"]]
    assert len(txt) == 4 + 2 + 1 + 1                              # 4 tubulares + 2 grupos + laje + placa
    assert sum(t.startswith("CT1 (B) — ") for t in txt) == 1 and not any(t.startswith("9 ") for t in txt)
    assert max(len(t) for t in txt) <= 16
    cx = [r["caixa"] for r in L["rotulos"]]
    for i in range(len(cx)):
        assert 0 <= cx[i][0] and cx[i][2] <= L["W"] and 0 <= cx[i][1] and cx[i][3] <= L["H"]
        for j in range(i):
            assert not _sobrepoe(cx[i], cx[j]), (txt[i], txt[j])
        for a in L["apoios"]:
            assert not (cx[i][0] < a["p"][0] < cx[i][2] and cx[i][1] < a["p"][1] < cx[i][3])


def test_rotulos_juntos_numa_fila_densa_sem_sobreposicao():
    anc = [(100 + 12 * k, 150) for k in range(14)]                # 14 apoios a 12 pt: rótulos se afastam
    tam = [(70, 12)] * len(anc)
    cx = PL.posicionar(anc, tam, 440, 300)
    for i in range(len(cx)):
        for j in range(i):
            assert not _sobrepoe(cx[i], cx[j])


def test_png_da_planta_sem_textos_sobrepostos(caso, tmp_path):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from nucleo.memoria_calculo import secao_chumbador_fig as F
    p, res, cfgs = caso
    capturadas = []
    salvar = plt.Figure.savefig

    def espiar(fig, *a, **k):
        r = fig.canvas.get_renderer()
        capturadas.extend(t.get_window_extent(r).extents for t in fig.axes[0].texts if "—" in t.get_text()
                          and "Planta" not in t.get_text())
        return salvar(fig, *a, **k)
    plt.Figure.savefig = espiar
    try:
        arq, L = F.planta(p.sap, res, cfgs, tmp_path / "planta.png")
    finally:
        plt.Figure.savefig = salvar
    assert arq.exists() and len(capturadas) == len(L["rotulos"])
    for i in range(len(capturadas)):
        for j in range(i):
            assert not _sobrepoe(capturadas[i], capturadas[j])


def test_croqui_barra_na_posicao_ex_ey_e_cotas_da_verificacao():
    ch = CH.normalizar({**CT, "ex": 80.0, "ey": -60.0})
    res = [{"junta": 1, "nome": "P1", "ch": ch, "razao": 0.4, "texto": CH.texto(ch)}]
    cfg = CQ.configuracoes(res)[0]
    d = CQ.desenho(cfg)
    barras = [x["c"] for x in d["planta"] if x["t"] == "circ" and x["e"] == "barra"]
    assert barras == [pytest.approx((80.0, -60.0))]
    membro = [x for x in d["planta"] if x["t"] == "circ" and x["e"] == "membro"][0]
    assert membro["c"] == pytest.approx((80.0, -60.0))
    cotas = {x["nome"]: x["texto"] for x in d["planta"] if x["t"] == "cota"}
    b = G.bordas(ch)
    assert [cotas[f"c{f}"] for f in G.FACES] == [f"{b[f]:.0f}" for f in G.FACES] == ["280", "120", "140", "260"]
    assert cotas["ex"] == "ex = 80" and cotas["ey"] == "ey = -60" and cotas["B"] == "B = 400"
    corte = {x["nome"]: x["texto"] for x in d["corte"] if x["t"] == "cota"}
    assert corte == {"hef": "hef = 400", "H": "H = 300", "laje": "laje = 150"}


def test_croqui_do_grupo_com_as_barras_de_todos_e_os_montantes(caso):
    _, res, cfgs = caso
    d = CQ.desenho(cfgs[1])
    barras = sorted(tuple(np.round(x["c"], 1)) for x in d["planta"] if x["t"] == "circ" and x["e"] == "barra")
    assert barras == sorted((sx * E, sy * E) for sx in (1, -1) for sy in (1, -1))
    mont = [x for x in d["planta"] if x["t"] == "circ" and x["e"] == "membro"]
    assert len(mont) == 4 and all(x["r"] == pytest.approx(73.0 / 2) for x in mont)
    cotas = {x["nome"]: x["texto"] for x in d["planta"] if x["t"] == "cota"}
    assert {cotas[f"c{f}"] for f in G.FACES} == {"98"} and cotas["sx"] == "s = 205"
    laje = CQ.desenho(cfgs[2])
    assert not any(x["t"] == "ret" and x["e"] == "ressalto" for x in laje["planta"] + laje["corte"])
    placa = CQ.desenho(cfgs[3])
    assert any(x["t"] == "ret" and x["e"] == "placa" for x in placa["planta"])
    assert {x["nome"] for x in placa["planta"] if x["t"] == "cota"} == {"sx", "sy"}


class Doc:
    def __init__(self):
        self.pars, self.tabelas, self.figuras = [], [], []

    def par(self, t="", negrito=False, italico=False):
        self.pars.append(t)

    def tabela(self, titulo, cab, lin, **k):
        self.tabelas.append((titulo, cab, lin))

    def figura(self, arq, texto, largura_cm=None):
        self.figuras.append((Path(arq).exists() if arq else False, texto))

    def eq(self, t):
        self.pars.append(t)


def test_memoria_uma_figura_por_configuracao_e_nao_por_combinacao(tmp_path):
    from nucleo import chumbadores_combos as CC
    from nucleo.memoria_calculo import secao_chumbador as SC
    n = []
    for combos in (("C1",), ("C1", "C2", "C3", "C4")):
        p = projeto(tmp_path / str(len(combos)), combos)
        res = CH.resultados(p, CC.rodadas(p, [p.rodar("C1", "1a", "interno")]))
        doc = Doc()
        SC.escrever(doc, p, res, {})
        assert all(ok for ok, _ in doc.figuras)
        n.append(len(doc.figuras))
        tab = [t for t in doc.tabelas if t[0].startswith("Configurações de chumbador")][0]
        assert [li[0] for li in tab[2]] == ["A", "B", "C", "D"] and tab[2][1][2].startswith("CT1: ")
    assert n == [5, 5]                                            # planta + 4 croquis, com 1 ou 4 combinações


def test_idioma_dos_textos_novos(monkeypatch):
    from nucleo import idioma as I
    textos = ("Planta das bases — chumbadores: grupo ou apoio (configuração) — razão adotada",
              "Configurações de chumbador (letra do rótulo na planta e do croqui)", "Chumbador especificado",
              "Razão máxima", "Planta", "Corte", "Configuração B — cotas em mm",
              "Configuração B — planta e corte da base (desenho próprio, cotas em mm)",
              "Planta (X–Y) — rótulo: grupo ou apoio (configuração) — razão adotada",
              "Governa o grupo CT1 (apoios 1, 2 no mesmo ressalto): razão 0,190 — x; combinação C2.",
              "Verificação de cada apoio sozinho — apoio 1: y; razão 0,150 (x); combinação C1.",
              "A razão do grupo CT1 (0,190, combinação C2) é maior e é a adotada para os apoios do grupo.",
              "Apoio que governa: 1 — y; razão 0,150 (x); combinação C1.",
              "apoio sozinho: razão 0,150 (C1)")
    try:
        for cod in ("en", "es"):
            monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
            I.carregar()
            for s in textos:
                if cod == "es" and s in ("Planta", "Corte"):
                    continue                                      # iguais em espanhol
                assert I.t(s) != s, (cod, s)
    finally:
        monkeypatch.delenv("OPENFRIM_IDIOMA", raising=False)
        I.definir("pt")
