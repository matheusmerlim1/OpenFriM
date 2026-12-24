"""Apoios no mesmo ressalto verificados também juntos (24/dez, nucleo/chumbadores_grupo): pilar treliçado com 4
montantes a (±125; ±125) num ressalto único 400 × 400 × 300 sobre laje de 150, 1 × 5/8" F1554 Gr 36 pré-concretado
por montante, hef 400, com o eixo de cada chumbador a 97,7 mm das duas bordas (ex, ey = ±102,3); 8 kN de tração em
cada montante. Contas à mão (ACI 318-19 17.6.2): o cone de cada chumbador sozinho pega o ressalto inteiro; o do
grupo, também — dividido pelos 4. Razão adotada = a maior; memória com as duas; .$2k ida e volta."""
import math
from pathlib import Path

import numpy as np
import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_grupo as GR
from nucleo import modelador as M
from nucleo.projeto import Projeto

BASE = {"ligacao": "ressalto", "n": 1, "tipo": "pre", "d": "5/8", "material": "F1554-36", "hef": 400, "fc": 25,
        "bx": 400, "by": 400, "hp": 300, "laje": 150, "fator": 1.0, "grupo": "CT1"}
SINAIS = ((1, 1), (-1, 1), (-1, -1), (1, -1))
E = 102.3


def _chs():
    return [CH.normalizar({**BASE, "ex": sx * E, "ey": sy * E}) for sx, sy in SINAIS]


def _cone_mao(hef, ANc, ca_min):
    """φ·Ncb(g) = 0,70·ANc/(9·hef²)·ψed·10·√25·hef^1,5 (pré-concretado, hef < 280: kc = 10)."""
    psi_ed = 0.7 + 0.3 * ca_min / (1.5 * hef) if ca_min < 1.5 * hef else 1.0
    return 0.70 * ANc / (9 * hef ** 2) * psi_ed * 10 * math.sqrt(25) * hef ** 1.5


def test_posicoes_do_grupo_no_ressalto_comum():
    P = GR.posicoes_grupo(_chs())
    assert P == pytest.approx(np.array([[E, E], [-E, E], [-E, -E], [E, -E]]))
    g = GR.ch_grupo(_chs())
    assert A.posicoes(g) == pytest.approx(P) and g["n"] == 4
    assert CH.G.bordas(g) == pytest.approx(dict.fromkeys(CH.G.FACES, 97.7))
    assert CH.G.espacamentos(g) == [("entre chumbadores", pytest.approx(2 * E))]


def test_cone_do_grupo_e_de_cada_apoio_conferidos_a_mao():
    """Sozinho: bordas 97,7 e 302,3 → hef' = 302,3/1,5 = 201,5; ANc = 400² (o ressalto todo).
    Grupo: s = 204,6 → hef' = max(97,7/1,5; 204,6/3) = 68,2; 1,5·hef' = 102,3 > 97,7 → ANc = (204,6 + 2·97,7)² = 400²;
    4 trações iguais (ψec = 1): Nua = 32 kN."""
    chs = _chs()
    cargas = [[("C1", [0, 0, -8e3, 0, 0, 0], 1.0)] for _ in chs]
    so = _cone_mao(302.3 / 1.5, 400 * 400, 97.7)
    assert A.resistencias(chs[0], A.forcas(chs[0], cargas[0][0][1]))["cone"] == pytest.approx(so, rel=1e-6)
    g = GR.verificar(chs, cargas)
    grupo = _cone_mao(2 * E / 3, 400 * 400, 97.7)
    assert g["combo"] == "C1" and g["Nua"] == pytest.approx(32e3)
    assert g["razoes"]["cone"] == pytest.approx(32e3 / grupo, rel=1e-6)
    assert g["razoes"]["cone"] > 8e3 / so                           # cones sobrepostos: o grupo governa
    assert grupo == pytest.approx(74.3e3, rel=2e-3)


def test_excentricidade_das_tracoes_reduz_o_cone_do_grupo():
    chs = _chs()
    iguais = GR.verificar(chs, [[("C1", [0, 0, -8e3, 0, 0, 0], 1.0)] for _ in chs])
    tr = (-16e3, -16e3, 0.0, 0.0)                                   # só os dois de y = +102,3 tracionados
    exc = GR.verificar(chs, [[("C1", [0, 0, t, 0, 0, 0], 1.0)] for t in tr])
    assert exc["Nua"] == pytest.approx(32e3) and exc["razoes"]["cone"] > iguais["razoes"]["cone"]


def _modelo(tmp_path, grupo="CT1"):
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    pes = []
    for sx, sy in SINAIS:
        a, b = M.adicionar_no(m, 125 * sx, 125 * sy, 0), M.adicionar_no(m, 125 * sx, 125 * sy, 3000)
        M.adicionar_barra(m, a, b, "T")
        M.definir_apoio(m, a, (True,) * 6)
        M.carga_nodal(m, "DEAD", b, (0, 0, 8e3, 0, 0, 0))            # arrancamento de 8 kN em cada montante
        CH.definir(m, a, {**BASE, "ex": sx * E, "ey": sy * E, "grupo": grupo})
        pes.append(a)
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    m.arquivo = str(tmp_path / "ct.$2k")
    return m, pes


def test_resultados_adotam_a_maior_razao_e_memoria_mostra_as_duas(tmp_path):
    from nucleo.memoria_calculo import secao_chumbador as SC
    m, pes = _modelo(tmp_path)
    p = Projeto(Path(m.arquivo), tmp_path / "trab", m)
    res = CH.resultados(p, [p.rodar("C1", "1a", "interno")])
    assert len(res) == 4 and all(r["grupo"]["nome"] == "CT1" for r in res)
    g = res[0]["grupo"]
    assert g["razao"] == pytest.approx(32e3 / _cone_mao(2 * E / 3, 400 * 400, 97.7), rel=1e-3)
    for r in res:
        assert r["razao"] == pytest.approx(max(r["razao_apoio"], g["razao"])) and r["por_grupo"]
        assert CH.rotulo_governa(r).startswith("grupo CT1: ruptura do cone")
    sem = _modelo(tmp_path / "s", grupo="")[0]
    ps = Projeto(Path(sem.arquivo), tmp_path / "trab2", sem)
    rs = CH.resultados(ps, [ps.rodar("C1", "1a", "interno")])
    assert all("grupo" not in r for r in rs)                          # sem grupo: como antes
    assert rs[0]["razao"] == pytest.approx(res[0]["razao_apoio"])

    class Doc:
        def __init__(self):
            self.tabelas, self.pars = [], []

        def tabela(self, titulo, cols, lin, **k):
            self.tabelas.append((titulo, lin))

        def par(self, t):
            self.pars.append(t)

    doc = Doc()
    SC._grupos(doc, res, CH.rotulos(res[0]["ch"]))
    tit = [t for t, _ in doc.tabelas]
    assert tit == ["Razão de cada apoio e do grupo CT1", "Verificações do grupo CT1"]
    assert all(lin[1] != lin[2] and lin[3] == lin[2] for lin in doc.tabelas[0][1])   # apoio × grupo; adotada
    cone = [lin for lin in doc.tabelas[1][1] if lin[0].startswith("ruptura do cone")][0]
    assert cone[1] == "32,00" and cone[4] == "ATENDE"


def test_2k_ida_e_volta_e_arquivo_antigo(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m, pes = _modelo(tmp_path)
    linhas = CH.linhas_s2k(m, str)
    assert {li["Grupo"] for li in linhas} == {"CT1"}
    assert CH.ler_s2k(linhas, int) == m.chumbadores
    for li in linhas:
        del li["Grupo"]
    assert {c["grupo"] for c in CH.ler_s2k(linhas, int).values()} == {""}
    M.escrever_s2k(m, tmp_path / "g.$2k")
    assert {c["grupo"] for c in ler_sap(tmp_path / "g.$2k").chumbadores.values()} == {"CT1"}
    sem = _modelo(tmp_path / "s", grupo="")[0]
    assert {li["Grupo"] for li in CH.linhas_s2k(sem, str)} == {"-"}


def test_idioma_dos_textos_do_grupo(monkeypatch):
    from nucleo import idioma as I
    for cod in ("en", "es"):
        monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
        I.carregar()
        for s in ("Ressalto comum (grupo):", "Razão de cada apoio e do grupo CT1", "Verificações do grupo CT1",
                  "grupo CT1: ruptura do cone de concreto (17.6.2)"):
            assert I.t(s) != s, (cod, s)
    monkeypatch.delenv("OPENFRIM_IDIOMA", raising=False)
    I.definir("pt")
