"""Ângulo do 1º chumbador da circunferência do ressalto/laje (24/dez, campo ang0 em graus a partir de +X; None = π/n,
o de antes). Pilar Ø6" (152,4) com 4 × 5/8" tangentes ao tubo (R = 76,2 + 7,9 = 84,1) num ressalto 300 × 300:
a 0° os chumbadores ficam em (±84,1; 0) e (0; ±84,1) e a borda mais perto a 150 − 84,1 = 65,9 mm (nas diagonais,
150 − 84,1·cos 45° = 90,5). Contas à mão, .$2k ida e volta (arquivo sem Ang0 = π/n), memória, janela e idioma."""
import math

import numpy as np
import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_geom as G
from nucleo import modelador as M

RES = {"ligacao": "ressalto", "n": 4, "raio": 84.1, "tipo": "pre", "d": "5/8", "material": "F1554-36", "hef": 400,
       "fc": 25, "bx": 300, "by": 300, "hp": 300, "laje": 150}


def test_posicoes_e_bordas_a_zero_grau_conferidas_a_mao():
    ch = CH.normalizar({**RES, "ang0": 0})
    assert A.posicoes(ch) == pytest.approx(np.array([[84.1, 0], [0, 84.1], [-84.1, 0], [0, -84.1]]), abs=1e-9)
    assert G.bordas(ch) == pytest.approx(dict.fromkeys(G.FACES, 65.9))
    diag = CH.normalizar(RES)                                          # padrão: π/4 → diagonais (como antes)
    assert diag["ang0"] is None and G.angulo0(diag) == pytest.approx(math.pi / 4)
    assert G.bordas(diag) == pytest.approx(dict.fromkeys(G.FACES, 150 - 84.1 * math.cos(math.pi / 4)))
    assert CH.normalizar({**RES, "ang0": 390})["ang0"] == pytest.approx(30)
    assert CH.normalizar({**RES, "ang0": -1})["ang0"] is None


def test_ruptura_lateral_pela_borda_de_65_9():
    """Lateral (17.6.4.1): hef 400 > 2,5·65,9 → Nsb = 13·ca1·√Abrg·√25; ca2 = 150 (face perpendicular) < 3·ca1 →
    × (1 + 150/65,9)/4; φ = 0,70 (o chumbador de x = +84,1 tem ca1 = 65,9 e ca2 = 150)."""
    ch = CH.normalizar({**RES, "ang0": 0})
    from nucleo import chumbadores_dados as D
    abrg = D.diametro("5/8")[2]
    f = A.forcas(ch, [0, 0, -20e3, 0, 0, 0])
    esperado = 0.70 * 13 * 65.9 * math.sqrt(abrg) * 5 * (1 + 150 / 65.9) / 4
    assert A.resistencias(ch, f)["lateral"] == pytest.approx(esperado, rel=1e-6)
    diag = CH.normalizar(RES)                                          # diagonais: ca1 = ca2 = 90,5 → × 0,5
    ca = 150 - 84.1 * math.cos(math.pi / 4)
    lat = A.resistencias(diag, A.forcas(diag, [0, 0, -20e3, 0, 0, 0]))["lateral"]
    assert lat == pytest.approx(0.70 * 13 * ca * math.sqrt(abrg) * 5 * 0.5, rel=1e-6)


def test_2k_ida_e_volta_e_arquivo_antigo(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m = M.novo_modelo()
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    CH.definir(m, a, {**RES, "ang0": 0})
    linhas = CH.linhas_s2k(m, str)
    assert linhas[0]["Ang0"] == 0.0 and CH.ler_s2k(linhas, int)[a] == m.chumbadores[a]
    del linhas[0]["Ang0"]                                              # arquivo de antes: π/n
    assert CH.ler_s2k(linhas, int)[a]["ang0"] is None
    CH.definir(m, a, RES)
    assert CH.linhas_s2k(m, str)[0]["Ang0"] == "-"
    CH.definir(m, a, {**RES, "ang0": 0})
    M.escrever_s2k(m, tmp_path / "a.$2k")
    assert ler_sap(tmp_path / "a.$2k").chumbadores[a]["ang0"] == 0.0


def test_memoria_mostra_o_angulo():
    from nucleo.memoria_calculo import secao_chumbador as SC
    from testes.test_chumbadores_laje import _Doc
    doc = _Doc()
    SC._adotado(doc, {"ch": CH.normalizar({**RES, "ang0": 0}), "texto": "", "fator": 1.0})
    assert dict(doc.tabelas[0][1])["Ângulo do 1º chumbador"] == "0° (de +X; os demais a cada 90°)"
    doc = _Doc()
    SC._adotado(doc, {"ch": CH.normalizar(RES), "texto": "", "fator": 1.0})
    assert dict(doc.tabelas[0][1])["Ângulo do 1º chumbador"] == "45° (de +X; os demais a cada 90°)"
    doc = _Doc()
    SC._adotado(doc, {"ch": CH.normalizar({**RES, "n": 1}), "texto": "", "fator": 1.0})
    assert "Ângulo do 1º chumbador" not in dict(doc.tabelas[0][1])         # 1 chumbador: sem ângulo


def test_janela_e_croqui():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.chumbador_ui import DialogoChumbador
    dlg = DialogoChumbador(None, {**RES, "ang0": 0})
    assert dlg.sp_ang0.isVisibleTo(dlg) and dlg.sp_ang0.value() == 0
    assert CH.normalizar(dlg.valores())["ang0"] == 0.0
    dlg.sp_ang0.setValue(-1)                                           # automático
    assert CH.normalizar(dlg.valores())["ang0"] is None
    dlg.close()
    from interface import chumbador_esquema as ES
    from nucleo import chumbadores_dados as D
    prims = ES.esquema(dict(D.PADRAO, **{**RES, "ang0": 0}), 400, 380)
    barra = [p for p in prims if p.get("e") == "barra" and p["t"] == "circ"][0]["c"]
    aco = [p["c"] for p in prims if p.get("e") == "aco" and p["t"] == "circ"]
    assert any(abs(y - barra[1]) < 0.5 and x > barra[0] for x, y in aco)    # um chumbador no eixo +X da barra


def test_idioma(monkeypatch):
    from nucleo import idioma as I
    for cod in ("en", "es"):
        monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
        I.carregar()
        for s in ("Ângulo do 1º chumbador:", "Ângulo do 1º chumbador", "0° (de +X; os demais a cada 90°)"):
            assert I.t(s) != s, (cod, s)
    monkeypatch.delenv("OPENFRIM_IDIOMA", raising=False)
    I.definir("pt")
