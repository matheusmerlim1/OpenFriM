"""Ligação do chumbador (21/dez): placa de base × ressalto de concreto com a barra soldada nos chumbadores.
Grupo de 4 em circunferência num ressalto 300 × 300 conferido à mão (posições, ANc cortada pelas 4 faces, hef' da
peça estreita, ruptura lateral e da borda ao corte), raio automático pela seção do tubo, quantidade automática,
produtos (só pós-instalado no ressalto), textos e gravação no .$2k (arquivo antigo = placa de base)."""
import math
from pathlib import Path

import numpy as np
import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_auto as AU
from nucleo import chumbadores_geom as G
from nucleo import modelador as M
from nucleo.projeto import Projeto

# 4 × 5/8" F1554 Gr 36 pré-concretado, hef 200 mm, f'c 25 MPa fissurado; ressalto 300 × 300 × 300 sobre laje de 150;
# raio 100·√2 → chumbadores nas diagonais em (±100, ±100) (o 1º a π/4 do eixo +X)
RES = {"ligacao": "ressalto", "n": 4, "raio": 100 * math.sqrt(2), "tipo": "pre", "d": "5/8", "material": "F1554-36",
       "hef": 200, "fc": 25, "bx": 300, "by": 300, "hp": 300, "laje": 150}


def test_posicoes_bordas_e_espessura_do_ressalto():
    ch = CH.normalizar(RES)
    P = A.posicoes(ch)
    assert P == pytest.approx(np.array([[100, 100], [-100, 100], [-100, -100], [100, -100]]))
    assert ch["ha"] == 450.0 and ch["borda"] is None                  # ha = H + laje; borda pela geometria
    assert G.bordas(ch) == pytest.approx({"-x": 50, "+x": 50, "-y": 50, "+y": 50})    # 150 − 100 em cada face
    assert G.espacamentos(ch) == [("entre chumbadores", pytest.approx(200.0))]       # corda 2R·sen(π/4)
    f = A.forcas(ch, [0, 0, 0, -20e6, 0, 0])                          # Mx = +20 kN·m na barra soldada
    # Σy² = 4 × 100² = 40 000 mm² → T = 20e6 × 100 / 40 000 = 50 kN nos dois de y = +100
    assert sorted(f["T"]) == pytest.approx([0, 0, 50e3, 50e3])
    f = A.forcas(ch, [0, 0, 0, 0, 0, 10e6])                           # torção: Σr² = 4 × 20 000 = 80 000
    assert f["V"] == pytest.approx([10e6 * 100 * math.sqrt(2) / 8e4] * 4)
    for n in (2, 3, 6, 8):                                            # circunferência: centro no apoio
        P = A.posicoes(CH.normalizar({**RES, "n": n}))
        assert len(P) == n and P.mean(axis=0) == pytest.approx([0, 0], abs=1e-9)
        assert np.hypot(P[:, 0], P[:, 1]) == pytest.approx([100 * math.sqrt(2)] * n)


def test_cone_no_ressalto_conferido_a_mao():
    """Tração centrada de 40 kN, os 4 tracionados. As 4 faces a 50 mm < 1,5·hef = 300 → peça estreita (17.6.2.1.2):
    hef' = max(ca,max/1,5; s/3) = max(50/1,5; 200/3) = 66,67 mm; 1,5·hef' = 100 mm.
    ANc = (200 + 50 + 50) × (200 + 50 + 50) = 90 000 mm² (as 4 faces cortam o cone); ANco = 9·66,67² = 40 000 mm².
    ψed,N = 0,7 + 0,3·50/100 = 0,85; ψc,N = 1 (fissurado); ψec,N = 1 (centrada).
    Nb = 10·√25·66,67^1,5 = 27 217 N; Ncbg = 90 000/40 000 × 0,85 × 27 217 = 52 052 N; φ = 0,70 → 36 436 N.
    Razão do cone = 40 000 / 36 436 = 1,098."""
    ch = CH.normalizar(RES)
    f = A.forcas(ch, [0, 0, -40e3, 0, 0, 0])
    assert f["T"] == pytest.approx([10e3] * 4)
    hef = max(50 / 1.5, 200 / 3)
    assert A.hef_efetiva(ch, f["P"], G.bordas(ch)) == pytest.approx(hef)
    Nb = 10 * math.sqrt(25) * hef ** 1.5
    Ncbg = 90000 / (9 * hef ** 2) * 0.85 * Nb
    assert Ncbg == pytest.approx(52052, rel=1e-4)
    phi = A.resistencias(ch, f)
    assert phi["cone"] == pytest.approx(0.70 * Ncbg)
    assert A.razoes(ch, f)["cone"] == pytest.approx(40e3 / (0.70 * Ncbg)) == pytest.approx(1.098, abs=1e-3)
    # a mesma conta na placa de base 200 × 200 longe de bordas não tem peça estreita: ANc = (200 + 600)²
    placa = CH.normalizar({**RES, "ligacao": "placa", "linhas": 2, "colunas": 2, "sx": 200, "sy": 200})
    Nb200 = 10 * 5 * 200 ** 1.5
    assert A.resistencias(placa, f)["cone"] == pytest.approx(0.70 * min(800 ** 2, 4 * 9 * 200 ** 2) /
                                                             (9 * 200 ** 2) * Nb200)


def test_lateral_e_borda_ao_corte_no_ressalto_conferidos_a_mao():
    """Ruptura lateral (17.6.4.1), cada chumbador: hef = 200 > 2,5·ca1 = 125; ca1 = ca2 = 50 < 3·ca1 →
    × (1 + 50/50)/4 = 0,5; Abrg (porca pesada 5/8": s = 1,5·d + 1/8" = 26,99 mm) = 0,866·s² − π·d²/4 = 433,0 mm²;
    φNsb = 0,70 × 13 × 50 × √433,0 × √25 × 0,5 = 23 670 N.
    Borda ao corte (17.7.2), face +X, fila perto (ca1 = 50, 2 chumbadores em y = ±100, ca2 = 50 dos dois lados):
    AVc = (200 + 50 + 50) × min(75; 450) = 22 500; AVco = 4,5·50² = 11 250; ψed,V = 0,7 + 0,3·50/75 = 0,9;
    le = min(hef; 8·da) = 127 mm; Vb = 0,6·(127/15,875)^0,2·√15,875 × √25 × 50^1,5 = 6 405 N;
    φVcbg = 0,70 × 2 × 0,9 × 6 405 = 8 071 N (a fila longe, ca1 = 250, dá mais)."""
    ch = CH.normalizar(RES)
    f = A.forcas(ch, [10e3, 0, -40e3, 0, 0, 0])
    phi = A.resistencias(ch, f)
    da = 5 / 8 * 25.4
    s = (1.5 * 5 / 8 + 0.125) * 25.4
    abrg = 0.866 * s * s - math.pi * da * da / 4
    assert phi["lateral"] == pytest.approx(0.70 * 13 * 50 * math.sqrt(abrg) * 5 * 0.5, rel=1e-6)
    assert phi["lateral"] == pytest.approx(23670, rel=1e-3)
    Vb = 0.6 * (127 / da) ** 0.2 * math.sqrt(da) * 5 * 50 ** 1.5
    assert phi["borda"] == pytest.approx(0.70 * 22500 / 11250 * 0.9 * Vb) == pytest.approx(8071, rel=1e-3)
    r = A.razoes(ch, f)
    assert r["lateral"] == pytest.approx(10e3 / phi["lateral"]) and r["borda"] == pytest.approx(10e3 / phi["borda"])


def test_raio_pela_secao_do_tubo_e_resultado_da_analise(tmp_path):
    """Tubo Ø168 (catálogo HSS168.3X6.4: t3 = 168): raio = 84 + 15,875/2 = 91,9 mm; resultado com o ressalto."""
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", b, (2e3, 0, 5e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    CH.definir(m, a, {**RES, "raio": None, "hef": 250})
    assert G.meia_secao(m, a) == pytest.approx(84.0)
    m.arquivo = str(tmp_path / "tubo.$2k")
    p = Projeto(Path(m.arquivo), tmp_path / "trab", m)
    rod = p.rodar("C1", "1a", "interno")
    (r,) = CH.resultados(p, [rod])
    assert G.raio(r["ch"]) == pytest.approx(84.0 + 5 / 8 * 25.4 / 2)
    assert r["texto"] == ('4 × 5/8" ASTM F1554 Gr 36, hef 250 mm (pré-concretado) em ressalto 300 × 300 × 300 mm '
                          "(R 92 mm), soldados na barra")
    assert "ressalto" in CH.rotulo_vista(r) and G.NOTA in CH.nota_relatorio([r])
    # 21/dez: a solda barra–membro é verificada (razão "solda"), não vira aviso de "verificar à parte"
    assert not any("solda" in a for a in r["avisos"]) and r["razoes"]["solda"] > 0
    assert "não é verificada" not in CH.nota_relatorio([r]) and "Solda barra–membro" in CH.nota_relatorio([r])
    assert "ressalto 300 × 300 × 300 mm" in CH.resumo(r)
    nome, cols, lin = CH.tabela(p, [rod])
    assert "ressalto" in lin[0][1]


def test_quantidade_automatica_e_todos_so_generico_no_pre_concretado():
    cargas = [("C1", [0, 0, -60e3, 0, 0, 0], 1.0)]
    ch = CH.normalizar({**RES, "raio": 120, "bx": 500, "by": 500, "n_auto": True})
    esc, res = CH.automatico(ch, cargas)
    assert res["razao"] <= 1.0 and esc["n"] in G.QTDS and esc["n_auto"]
    i = G.QTDS.index(esc["n"])
    if i > 0:                                                         # a quantidade anterior não passa
        assert CH.verificar({**ch, "n": G.QTDS[i - 1]}, cargas)["razao"] > 1.0
    todos = CH.normalizar({**RES, "produto": "todos"})
    assert {c["produto"] for _, c, _ in AU.candidatos(todos)} == {None}     # produtos são pós-instalados
    pos = CH.normalizar({**RES, "produto": "todos", "tipo": "pos", "np": 20})
    assert any(c["produto"] for _, c, _ in AU.candidatos(pos))


def test_produto_de_catalogo_no_ressalto_usa_as_4_faces():
    hasd = "hilti-has-d"
    ch = CH.normalizar({**RES, "produto": hasd, "d": "M16", "bx": 400, "by": 400})
    f = A.forcas(ch, [2e3, 0, -10e3, 0, 0, 0])
    r = CH.verificar(ch, [("C1", [2e3, 0, -10e3, 0, 0, 0], 1.0)])
    assert r["razoes"]["cone"] > 0 and r["razoes"]["borda"] is not None
    longe = CH.normalizar({**ch, "bx": 5000, "by": 5000})
    from nucleo import chumbadores_en1992 as E
    assert E.n_cone(ch, f["P"]) < E.n_cone(longe, f["P"])            # as faces cortam Ac,N
    assert not any("solda" in a for a in CH.avisos_geometria(ch)) and r["razoes"]["solda"] > 0   # verificada


def test_gravado_no_2k_e_arquivo_antigo_e_placa():
    m = M.novo_modelo()
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    CH.definir(m, a, {**RES, "n": 6, "n_auto": True, "bx": 400, "by": 350, "laje": 200})
    linhas = CH.linhas_s2k(m, str)
    lido = CH.ler_s2k(linhas, int)[a]
    assert lido == m.chumbadores[a] and lido["ligacao"] == "ressalto" and lido["n"] == 6 and lido["ha"] == 500
    for k in ("Ligacao", "N", "NAuto", "Raio", "Bx", "By", "Hp", "Laje"):   # arquivo de antes: placa de base
        del linhas[0][k]
    assert CH.ler_s2k(linhas, int)[a]["ligacao"] == "placa"


def test_arquivo_salvo_e_lido(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m = M.novo_modelo()
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    CH.definir(m, a, {**RES, "raio": 141.0})
    M.escrever_s2k(m, tmp_path / "r.$2k")
    assert ler_sap(tmp_path / "r.$2k").chumbadores[a] == CH.normalizar({**RES, "raio": 141.0})
