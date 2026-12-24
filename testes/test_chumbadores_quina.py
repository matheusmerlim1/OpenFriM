"""Barra fora do centro do ressalto (24/dez): pilar treliçado num ressalto único, 1 chumbador por montante, na quina.
1 × 5/8" F1554 Gr 36 pré-concretado com cabeça, hef 400 mm, f'c 25 MPa fissurado; ressalto 400 × 400 × 300 sobre
laje de 150; montante a (−125; −125) do centro → bordas 75 (−X, −Y) e 325 (+X, +Y). Contas à mão do ACI 318-19
Cap. 17 (cone com ANc cortada e ψed, borda ao corte nas duas direções, ruptura lateral, cobrimento mínimo), .$2k ida e
volta (arquivo sem Ex/Ey = centrada), texto, memória, idioma, janela e desenho."""
import math
import os

import numpy as np
import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_dados as D
from nucleo import chumbadores_geom as G
from nucleo import modelador as M

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

QUINA = {"ligacao": "ressalto", "n": 1, "tipo": "pre", "d": "5/8", "material": "F1554-36", "hef": 400, "fc": 25,
         "bx": 400, "by": 400, "hp": 300, "laje": 150, "ex": -125, "ey": -125}


def test_bordas_e_filas_de_corte_na_quina():
    ch = CH.normalizar(QUINA)
    assert A.posicoes(ch) == pytest.approx(np.zeros((1, 2)))            # 1 chumbador no eixo da barra
    assert G.bordas(ch) == pytest.approx({"-x": 75, "+x": 325, "-y": 75, "+y": 325})
    filas = {f["face"]: f for f in G.linhas_corte(ch, A.posicoes(ch))}
    assert {k: f["ca1"] for k, f in filas.items()} == pytest.approx({"-x": 75, "+x": 325, "-y": 75, "+y": 325})
    assert filas["-x"]["c2"] == pytest.approx((75, 325)) and filas["-y"]["c2"] == pytest.approx((75, 325))
    centrado = CH.normalizar({**QUINA, "ex": 0, "ey": 0})              # ex = ey = 0: igual ao de antes
    assert G.bordas(centrado) == pytest.approx(dict.fromkeys(G.FACES, 200.0))
    assert G.excentricidade(CH.normalizar({**QUINA, "ligacao": "laje"})) == pytest.approx([0, 0])


def test_cone_na_quina_conferido_a_mao():
    """4 bordas a menos de 1,5·hef = 600 → hef' = ca,max/1,5 = 325/1,5 = 216,7 mm (17.6.2.1.2); 1,5·hef' = 325.
    ANc = (75 + 325) × (75 + 325) = 160 000 mm²; ANco = 9·216,7² = 422 500 mm²; ψed,N = 0,7 + 0,3·75/325.
    Nb = 10·√25·216,7^1,5; Ncb = ANc/ANco·ψed·Nb = 46 452 N; φ = 0,70."""
    ch = CH.normalizar(QUINA)
    f = A.forcas(ch, [0, 0, -5e3, 0, 0, 0])
    hef = 325 / 1.5
    assert A.hef_efetiva(ch, f["P"], G.bordas(ch)) == pytest.approx(hef)
    Ncb = 160000 / (9 * hef ** 2) * (0.7 + 0.3 * 75 / 325) * 10 * math.sqrt(25) * hef ** 1.5
    assert Ncb == pytest.approx(46452, rel=1e-4)
    assert A.resistencias(ch, f)["cone"] == pytest.approx(0.70 * Ncb)
    longe = CH.normalizar({**QUINA, "ex": 0, "ey": 0})                  # no centro: menos corte das faces
    assert A.resistencias(longe, f)["cone"] > A.resistencias(ch, f)["cone"]


def test_borda_ao_corte_e_ruptura_lateral_na_quina_conferidas_a_mao():
    """Corte para a face −X (ca1 = 75, ca2 = 75 e 325): le = min(hef; 8·da) = 127 mm; Vb = 0,6·(le/da)^0,2·√da·√f'c·
    ca1^1,5; AVc = (75 + 112,5) × 112,5 (ca2 de 75 corta um lado) = 21 094 mm²; AVco = 4,5·75²; ψed,V = 0,7 + 0,3·75/
    112,5 = 0,9; ψh = 1 (ha = 450 > 112,5) → φVcb = 0,70 × 8 825 N. Lateral (17.6.4.1): hef = 400 > 2,5·75 →
    Nsb = 13·75·√Abrg·√25 × (1 + 75/75)/4."""
    ch = CH.normalizar(QUINA)
    f = A.forcas(ch, [1e3, 0, -5e3, 0, 0, 0])
    da, _, abrg = D.diametro("5/8")
    le = min(400, 8 * da)
    Vb = 0.6 * (le / da) ** 0.2 * math.sqrt(da) * 5 * 75 ** 1.5
    Vcb = (75 + 112.5) * 112.5 / (4.5 * 75 ** 2) * 0.9 * Vb
    assert Vcb == pytest.approx(8825, rel=1e-3)
    phi = A.resistencias(ch, f)
    assert phi["borda"] == pytest.approx(0.70 * Vcb)
    assert phi["lateral"] == pytest.approx(0.70 * 13 * 75 * math.sqrt(abrg) * 5 * 0.5)


def test_cobrimento_minimo_e_chumbador_fora_do_ressalto():
    ch = CH.normalizar({**QUINA, "ex": -190, "ey": -190})               # bordas de 10 mm: abaixo do mínimo
    assert any("borda" in a.lower() or "cobrimento" in a.lower() for a in CH.avisos_geometria(ch))
    assert not any("fora do ressalto" in a for a in G.avisos(ch))
    fora = CH.normalizar({**QUINA, "ex": -210, "ey": 0})
    assert any("fora do ressalto" in a for a in G.avisos(fora))
    ok = CH.normalizar(QUINA)                                          # 75 mm ≥ 50 + d/2
    assert not any("cobrimento" in a.lower() for a in CH.avisos_geometria(ok))


def test_texto_e_2k_ida_e_volta(tmp_path):
    ch = CH.normalizar(QUINA)
    assert G.texto(ch) == " em ressalto 400 × 400 × 300 mm (no eixo da barra, barra a (-125; -125) mm do centro), " \
                          "soldados na barra"
    m = M.novo_modelo()
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    CH.definir(m, a, QUINA)
    linhas = CH.linhas_s2k(m, str)
    assert (linhas[0]["Ex"], linhas[0]["Ey"]) == (-125.0, -125.0)
    assert CH.ler_s2k(linhas, int)[a] == m.chumbadores[a]
    for k in ("Ex", "Ey"):                                             # arquivo de antes: barra centrada
        del linhas[0][k]
    assert (CH.ler_s2k(linhas, int)[a]["ex"], CH.ler_s2k(linhas, int)[a]["ey"]) == (0.0, 0.0)
    from nucleo.conversor_sap import ler_sap
    M.escrever_s2k(m, tmp_path / "q.$2k")
    lido = ler_sap(tmp_path / "q.$2k").chumbadores[a]
    assert (lido["ex"], lido["ey"], lido["n"]) == (-125.0, -125.0, 1)


def test_idioma_dos_textos_novos(monkeypatch):
    from nucleo import idioma as I
    for cod, pos, faces in (("en", "Member position in the pedestal (ex; ey)", "Anchor bolt distance to the faces"),
                            ("es", "Posición de la barra en el pedestal (ex; ey)", "Distancia de los pernos")):
        monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
        I.carregar()
        assert I.t("Posição da barra no ressalto (ex; ey)") == pos
        assert I.t("Distância dos chumbadores às faces (−X; +X; −Y; +Y)").startswith(faces)
        assert "(-125; -125)" in I.t(", barra a (-125; -125) mm do centro")
        assert I.t("1 chumbador (no eixo da barra)") != "1 chumbador (no eixo da barra)"
    monkeypatch.delenv("OPENFRIM_IDIOMA", raising=False)
    I.definir("pt")


def test_desenho_com_ressalto_fora_do_centro():
    from interface import chumbador_esquema as ES
    v = dict(D.PADRAO, **QUINA)
    for w, h in ((400, 380), (380, 350), (560, 420)):
        prims = ES.esquema(v, w, h)
        ts = [p for p in prims if p["t"] in ("texto", "cota")]
        for t in ts:
            x, y, tw, th = t["rect"]
            assert x >= 0 and y >= 0 and x + tw <= w and y + th <= h, t["texto"]
        conc = [p for p in prims if p.get("e") == "concreto" and p["t"] == "ret"]
        barra = [p for p in prims if p.get("e") == "barra" and p["t"] == "circ"][0]
        x0, y0, bw, bh = conc[0]["r"]
        cx, cy = barra["c"]
        assert x0 < cx < x0 + bw and y0 < cy < y0 + bh                  # barra dentro do ressalto…
        assert cx - x0 < bw / 2 and cy - y0 > bh / 2                    # …na quina −X, −Y (Y da tela para baixo)
    c = ES.cotas(ES.esquema(v, 400, 380))
    assert c["B"] == "B = 400" and c["L"] == "L = 400"


def test_janela_mostra_e_devolve_a_posicao_no_ressalto():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.chumbador_ui import DialogoChumbador
    dlg = DialogoChumbador(None, QUINA)
    assert dlg.sp_ex.isVisibleTo(dlg) and dlg.sp_ey.isVisibleTo(dlg) and dlg.cb_n.currentData() == 1
    v = CH.normalizar(dlg.valores())
    assert (v["ex"], v["ey"], v["n"], v["bx"]) == (-125.0, -125.0, 1, 400.0)
    dlg.cb_lig.setCurrentIndex(dlg.cb_lig.findData("placa"))
    assert not dlg.sp_ex.isVisibleTo(dlg)
    dlg.close()


def test_memoria_mostra_posicao_e_bordas():
    from nucleo.memoria_calculo import secao_chumbador as SC
    from testes.test_chumbadores_laje import _Doc
    ch = CH.normalizar(QUINA)
    doc = _Doc()
    SC._adotado(doc, {"ch": ch, "texto": "1 × 5/8\"" + G.texto(ch), "fator": 1.0})
    lin = dict(doc.tabelas[0][1])
    assert lin["Ressalto"] == "400 × 400 × 300 mm" and lin["Quantidade no apoio"] == "1"
    assert lin["Posição da barra no ressalto (ex; ey)"] == "-125; -125 mm"
    assert lin["Distância dos chumbadores às faces (−X; +X; −Y; +Y)"] == "75; 325; 75; 325 mm"
    doc = _Doc()
    SC._adotado(doc, {"ch": CH.normalizar({**QUINA, "ex": 0, "ey": 0}), "texto": "", "fator": 1.0})
    assert "Posição da barra no ressalto (ex; ey)" not in dict(doc.tabelas[0][1])      # centrada: como antes
