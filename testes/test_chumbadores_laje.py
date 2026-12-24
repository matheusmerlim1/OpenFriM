"""Ligação "laje" do chumbador (24/dez): barras pré-concretadas direto na laje, sem chapa nem ressalto, soldadas na
barra do apoio. Núcleo (posições, ha = laje, bordas longe ou só a +X informada, cone conferido à mão, solda, avisos
de cobrimento), mesmos resultados da placa equivalente nas verificações que não dependem da ligação, ressalto e
placa sem mudança, .$2k ida e volta, texto/nota/quadro da memória (pt/en/es), esquema e janela."""
import math
from pathlib import Path

import numpy as np
import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_geom as G
from nucleo import modelador as M
from nucleo.projeto import Projeto

# 4 × 5/8" F1554 Gr 36 pré-concretado, hef 100 mm, f'c 25 MPa fissurado, direto na laje de 150 mm; R 59 mm
LAJE = {"ligacao": "laje", "n": 4, "raio": 59.0, "tipo": "pre", "d": "5/8", "material": "F1554-36", "hef": 100,
        "fc": 25, "laje": 150}
S = 2 * 59.0 * math.sin(math.pi / 4)                                 # corda: 83,44 mm (placa equivalente 2 × 2)


def test_posicoes_espessura_e_bordas_da_laje():
    ch = CH.normalizar(LAJE)
    P = A.posicoes(ch)
    assert P == pytest.approx(np.array([[1, 1], [-1, 1], [-1, -1], [1, -1]]) * S / 2)
    assert ch["ha"] == 150.0 and ch["borda"] is None and not ch["graute"]
    assert G.soldado(ch) and G.laje(ch) and not G.ressalto(ch)
    assert G.bordas(ch) == dict.fromkeys(G.FACES) and G.c_min(ch) is None and G.linhas_corte(ch, P) == []
    b = CH.normalizar({**LAJE, "borda": 200})                         # borda livre +X a 200 do chumbador mais perto
    assert G.bordas(b) == {"-x": None, "+x": 200.0, "-y": None, "+y": None}
    filas = G.linhas_corte(b, A.posicoes(b))
    assert [x["ca1"] for x in filas] == pytest.approx([200.0, 200.0 + S]) and all(x["n"] == 2 for x in filas)
    with pytest.raises(ValueError):
        CH.normalizar({**LAJE, "laje": 0})


def test_cone_na_laje_longe_de_bordas_conferido_a_mao():
    """Tração centrada de 20 kN: ANc = (83,44 + 2 × 150)² = 147 026 mm²; ANco = 9·100² = 90 000 mm²;
    Nb = 10·√25·100^1,5 = 50 000 N; Ncbg = 147 026/90 000 × 50 000 = 81 681 N; φ = 0,70 → 57 177 N."""
    ch = CH.normalizar(LAJE)
    f = A.forcas(ch, [0, 0, -20e3, 0, 0, 0])
    anc = (S + 300.0) ** 2
    assert A.resistencias(ch, f)["cone"] == pytest.approx(0.70 * anc / 90000.0 * 50000.0)
    assert A.resistencias(ch, f)["cone"] == pytest.approx(57177, rel=1e-4)
    r = CH.verificar(ch, [("C1", [500.0, 0, -20e3, 0, 0, 0], 1.0)])
    assert r["razoes"]["solda"] > 0 and r["razoes"]["borda"] is None and r["razoes"]["lateral"] is None


def test_mesmos_resultados_da_placa_equivalente_e_solda_so_na_laje():
    laje = CH.normalizar(LAJE)
    placa = CH.normalizar({**LAJE, "ligacao": "placa", "linhas": 2, "colunas": 2, "sx": S, "sy": S, "ha": 150})
    for R in ([0, 0, -30e3, 2e6, 0, 0], [1e3, -2e3, 10e3, 0, 0, 0.5e6]):
        rl, rp = CH.verificar(laje, [("C", R, 1.0)])["razoes"], CH.verificar(placa, [("C", R, 1.0)])["razoes"]
        for k in ("aco_tracao", "cone", "pullout", "aco_corte", "pryout"):
            assert rl[k] == pytest.approx(rp[k]), k
        assert rp["solda"] is None and rl["solda"] is not None


def test_borda_informada_lateral_e_borda_ao_corte():
    ch = CH.normalizar({**LAJE, "borda": 60, "hef": 100})
    r = CH.verificar(ch, [("C1", [3e3, 0, -10e3, 0, 0, 0], 1.0)])
    assert r["razoes"]["borda"] > 0
    longe = CH.verificar(CH.normalizar({**ch, "borda": 2000}), [("C1", [3e3, 0, -10e3, 0, 0, 0], 1.0)])
    assert longe["razoes"]["borda"] < r["razoes"]["borda"]
    assert CH.verificar(ch, [("C1", [0, 0, -10e3, 0, 0, 0], 1.0)])["razoes"]["lateral"] is None   # hef ≤ 2,5·ca1
    perto = CH.normalizar({**LAJE, "borda": 30, "hef": 100})
    assert CH.verificar(perto, [("C1", [0, 0, -10e3, 0, 0, 0], 1.0)])["razoes"]["lateral"] > 0


def test_avisos_de_cobrimento_e_hef_do_automatico():
    assert CH.avisos_geometria(CH.normalizar(LAJE)) == []
    av = CH.avisos_geometria(CH.normalizar({**LAJE, "hef": 110}))
    assert av == ["hef = 110 mm sem cobrimento de 50 mm na laje de 150 mm"]
    assert CH.hefs_genericos(CH.normalizar(LAJE), "5/8") == [100.0]   # 150 − 50


def test_ressalto_e_placa_continuam_iguais():
    res = CH.normalizar({**LAJE, "ligacao": "ressalto", "bx": 300, "by": 300, "hp": 300, "laje": 150})
    assert res["ha"] == 450 and res["borda"] is None and "em ressalto 300 × 300 × 300 mm" in CH.texto(res)
    placa = CH.normalizar({"tipo": "pos", "d": "M16", "hef": 100, "ha": 200})
    assert placa["ligacao"] == "placa" and G.texto(placa) == "" and CH.texto(placa).endswith("(pós-instalado)")


def _modelo(tmp_path):
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", b, (300.0, 0, -16.9e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    m.arquivo = str(tmp_path / "tubo.$2k")
    return m, a


def test_2k_ida_e_volta(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m, a = _modelo(tmp_path)
    CH.definir(m, a, {**LAJE, "borda": 400})
    linhas = CH.linhas_s2k(m, str)
    assert linhas[0]["Ligacao"] == "laje" and linhas[0]["Laje"] == 150 and linhas[0]["Borda"] == 400
    assert CH.ler_s2k(linhas, int)[a] == m.chumbadores[a]
    M.escrever_s2k(m, tmp_path / "l.$2k")
    lido = ler_sap(tmp_path / "l.$2k").chumbadores[a]
    assert lido == CH.normalizar({**LAJE, "borda": 400}) and lido["ha"] == 150


class _Doc:
    def __init__(self):
        self.tabelas, self.pars = [], []

    def tabela(self, titulo, cols, lin, **k):
        self.tabelas.append((titulo, lin))

    def par(self, t):
        self.pars.append(t)


def test_resultado_texto_nota_e_memoria(tmp_path):
    from nucleo.memoria_calculo import secao_chumbador as SC
    m, a = _modelo(tmp_path)
    CH.definir(m, a, {**LAJE, "raio": None})
    p = Projeto(Path(m.arquivo), tmp_path / "trab", m)
    (r,) = CH.resultados(p, [p.rodar("C1", "1a", "interno")])
    rr = 84.0 + 5 / 8 * 25.4 / 2                                       # tubo Ø168: 84 + 15,9/2 → R 92
    assert G.raio(r["ch"]) == pytest.approx(rr)
    assert r["texto"] == ('4 × 5/8" ASTM F1554 Gr 36, hef 100 mm (pré-concretado) na laje de 150 mm (R 92 mm), '
                          "soldados na barra")
    assert "ressalto" not in r["texto"] and "ressalto" not in CH.resumo(r)
    assert CH.rotulo_vista(r).endswith(f"laje — {r['razao']:.2f}".replace(".", ","))
    nota = CH.nota_relatorio([r])
    assert G.NOTA_LAJE in nota and G.NOTA not in nota and "Placa de base rígida" not in nota
    assert "Solda barra–membro" in nota and r["razoes"]["solda"] is not None
    doc = _Doc()
    SC._adotado(doc, r)
    lin = dict(doc.tabelas[0][1])
    assert lin["Laje"] == "150 mm (espessura ha = 150 mm)" and "Ressalto" not in lin
    assert "sem chapa nem ressalto" in lin["Ligação"] and lin["Raio dos chumbadores"] == "92 mm"
    assert doc.pars == ["Profundidade de embutimento hef = 100 mm na laje de 150 mm (cobrimento de 50 mm sob a "
                        "cabeça); a barra apoia direto na laje e é soldada nos chumbadores."]


@pytest.mark.parametrize("cod, esperado", [("en", " in the 150 mm slab (R 59 mm), welded to the member"),
                                           ("es", " en la losa de 150 mm (R 59 mm), soldados a la barra")])
def test_texto_traduzido(monkeypatch, cod, esperado):
    from nucleo import idioma as I
    monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
    I.carregar()
    try:
        assert I.t(G.texto(CH.normalizar(LAJE))) == esperado
        assert I.t(G.LIGACOES["laje"]) != G.LIGACOES["laje"] and I.t(G.NOTA_LAJE) != G.NOTA_LAJE
    finally:
        monkeypatch.delenv("OPENFRIM_IDIOMA", raising=False)
        I.definir("pt")


def test_esquema_planta_e_corte_da_laje():
    from interface import chumbador_esquema as ES
    from nucleo import chumbadores_dados as D
    for kw in ({}, {"borda": 150}, {"borda": 5000}):
        prims = ES.esquema(dict(D.PADRAO, **LAJE, **kw), 400, 380)
        c = ES.cotas(prims)
        assert c["laje"] == "laje = 150" and c["hef"] == "hef = 100" and "B" not in c and "H" not in c
        assert ("ca" in c) == bool(kw) and any(p.get("e") == "borda" for p in prims) == bool(kw)
        assert sum(p["t"] == "circ" and p["e"] == "aco" for p in prims) == 4
        assert not any(p.get("e") in ("placa", "graute") for p in prims)
        tit = [p["texto"] for p in prims if p.get("nome") == "titulo_corte"]
        assert tit == ["Corte — direto na laje, barra soldada nos chumbadores"]
        for t in (p for p in prims if p["t"] in ("texto", "cota")):
            x, y, w, h = t["rect"]
            assert x >= 0 and y >= 0 and x + w <= 400 and y + h <= 380, t["texto"]
