"""Solda barra–membro no ressalto, notas só com o que se aplica e mínimos da N-0134 opcionais (21/dez).
Solda conferida à mão pela NBR 8800:2008 6.2.5 e pela AISC 360-16 J2.4; notas por cenário; mínimos do ACI 318-19
17.9 (padrão) × N-0134 (opção); gravação no .$2k (arquivo antigo = sem N-0134, solda padrão); janela offscreen."""
import math
import os

import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_dados as D
from nucleo import chumbadores_geom as G
from nucleo import chumbadores_solda as S
from nucleo import chumbadores_vergalhao as VG
from nucleo import modelador as M

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# 4 × 5/8" F1554 Gr 36 (fy 248 MPa) pré-concretado no ressalto, nas diagonais a (±100, ±100)
RES = {"ligacao": "ressalto", "n": 4, "raio": 100 * math.sqrt(2), "tipo": "pre", "d": "5/8", "material": "F1554-36",
       "hef": 200, "fc": 25, "bx": 300, "by": 300, "hp": 300, "laje": 150}
# F1 = 20 kN e F3 = −40 kN (arrancamento de 40 kN): cada chumbador T = 10 kN, V = 5 kN → √(T² + V²) = 11 180,3 N
R = [20e3, 0, -40e3, 0, 0, 0]


def test_solda_nbr8800_conferida_a_mao():
    """2 filetes b = 5 mm × Lw = 100 mm, E70 (fw = 485 MPa), NBR 8800 6.2.5:
    solda: 0,60·485·(0,707·5·100)/1,35 = 0,60·485·353,5/1,35 = 76 198,9 N por filete;
    metal-base da barra: 0,60·248·(5·100)/1,10 = 67 636,4 N por filete → governa; 2 filetes = 135 272,7 N;
    razão = 11 180,3/135 272,7 = 0,08265."""
    ch = CH.normalizar({**RES, "norma_solda": S.NBR})
    w, mb = S.resistencia_filete(ch)
    assert w == pytest.approx(76198.9, abs=0.1) and mb == pytest.approx(67636.4, abs=0.1)
    assert S.resistencia(ch) == pytest.approx(135272.7, abs=0.1)
    r = CH.verificar(ch, [("C1", R, 1.0)])
    assert r["razoes"]["solda"] == pytest.approx(11180.34 / 135272.73, rel=1e-5)
    assert CH.rotulos(ch)["solda"] == "solda barra–membro (NBR 8800 6.2.5)"


def test_solda_aisc_conferida_a_mao():
    """2 filetes b = 6 mm × Lw = 80 mm, E60 (FEXX = 415 MPa), barra F1554 Gr 55 (Fy = 380 MPa), AISC 360-16:
    solda J2.4: 0,75·0,60·415·(0,707·6·80) = 0,75·0,60·415·339,36 = 63 375,5 N por filete → governa;
    metal-base J4.2: 1,00·0,60·380·(6·80) = 109 440 N; 2 filetes = 126 751,0 N; razão = 11 180,3/126 751,0 = 0,08821."""
    ch = CH.normalizar({**RES, "material": "F1554-55", "solda_b": 6, "solda_lw": 80, "solda_eletrodo": "E60",
                        "norma_solda": S.AISC})
    w, mb = S.resistencia_filete(ch)
    assert w == pytest.approx(63375.5, abs=0.1) and mb == pytest.approx(109440.0)
    r = CH.verificar(ch, [("C1", R, 1.0)])
    assert r["razoes"]["solda"] == pytest.approx(11180.34 / 126750.96, rel=1e-5)
    assert CH.rotulos(ch)["solda"] == "solda barra–membro (AISC 360 J2.4)"


def test_solda_governa_so_no_ressalto_e_a307():
    fraca = CH.normalizar({**RES, "solda_b": 1, "solda_lw": 10, "solda_linhas": 1})
    r = CH.verificar(fraca, [("C1", R, 1.0)])
    assert r["governa"] == "solda" and r["razao"] > 1.0
    placa = CH.normalizar({"tipo": "pre", "d": "M16", "hef": 200})
    assert CH.verificar(placa, [("C1", R, 1.0)])["razoes"]["solda"] is None
    assert S.fy_barra(CH.normalizar({**RES, "material": "A307"})) == pytest.approx(0.6 * 414)   # sem fy: 0,6·futa
    with pytest.raises(ValueError):
        CH.normalizar({**RES, "solda_eletrodo": "E99"})


def test_norma_da_solda_pelo_modelo_e_tabela(tmp_path):
    from pathlib import Path

    from nucleo.projeto import Projeto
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
    m.arquivo = str(tmp_path / "t.$2k")
    p = Projeto(Path(m.arquivo), tmp_path / "trab", m)
    rod = p.rodar("C1", "1a", "interno")
    (r,) = CH.resultados(p, [rod])
    assert r["ch"]["norma_solda"] == S.AISC and r["razoes"]["solda"] > 0      # modelo AISC 360-16 (padrão)
    nome, cols, lin = CH.tabela(p, [rod])
    k = cols.index("Solda barra–membro")
    assert isinstance(lin[0][k], float) and lin[0][-1] == "–"                # Observação: só não conformidades
    m.verificacao["Norma"] = "NBR 8800:2008"
    (r,) = CH.resultados(p, [rod])
    assert r["ch"]["norma_solda"] == S.NBR and "NBR 8800:2008 6.2.5" in CH.nota_relatorio([r])


def _r(ch):
    return {"ch": CH.normalizar(ch), "razao": 0.5, "governa": "cone"}


def test_notas_so_com_o_que_se_aplica():
    res = [_r({**RES, "norma_solda": S.NBR})]                               # ressalto, pré-concretado genérico
    t = CH.nota_relatorio(res)
    assert D.NOTA_ACI in t and G.NOTA in t and S.nota(res[0]["ch"]) in t
    assert D.NOTA_PLACA not in t and D.NOTA_POS not in t and "não é verificada" not in t and "à parte" not in t
    assert "2 filetes de perna 5 mm × 100 mm" in t and "E70XX (fw = 485 MPa)" in t
    placa_pos = [_r({"tipo": "pos", "d": "M16", "hef": 100, "np": 30})]
    t = CH.nota_relatorio(placa_pos)
    assert D.NOTA_PLACA in t and D.NOTA_POS in t and G.NOTA not in t and "Solda" not in t
    placa_pre = CH.nota_relatorio([_r({"tipo": "pre", "d": "M16", "hef": 200})])
    assert D.NOTA_PLACA in placa_pre and D.NOTA_POS not in placa_pre
    eta = CH.nota_relatorio([_r({"produto": "hilti-has-d", "d": "M16"})])
    assert D.NOTA_ACI not in eta and D.NOTA_PLACA in eta and "EN 1992-4 (7.2.3)" in eta
    verg = CH.notas([_r({**RES, "material": "CA-50", "d": "V16", "hef": 250})])
    assert VG.NOTA in verg and "CA-50 S" in VG.NOTA and "não verificada" not in " ".join(verg)
    assert len(CH.notas(res + res)) == len(CH.notas(res))                    # sem repetir


def test_minimos_aci_padrao_e_n0134_opcional():
    # placa, pré-concretado M20 (porca apertada): s ≥ 4·20 = 80 mm; borda ≥ 6·20 = 120 mm (ACI 318-19 17.9.2)
    placa = {"tipo": "pre", "d": "M20", "hef": 250, "sx": 90, "sy": 90, "borda": 110}
    av = CH.avisos_geometria(CH.normalizar(placa))
    assert av == ["distância à borda 110 mm < 120 mm (6d torqueado, ACI 318-19 17.9.2)"]
    av = CH.avisos_geometria(CH.normalizar({**placa, "n0134": True}))         # N-0134: s ≥ 100 mm
    assert "espaçamento sx = 90 mm < 100 mm (3d e 100 mm, N-0134)" in av
    assert "distância à borda 110 mm < 120 mm (6d torqueado, ACI 318-19 17.9.2)" in av   # ACI mais exigente
    # ressalto (soldado, sem torque): borda ≥ cobrimento 50 + d/2; N-0134: ≥ max(4d; 100) = 100 mm
    res = CH.normalizar({**RES, "bx": 300, "by": 300, "raio": 100 * math.sqrt(2)})   # bordas a 50 mm
    assert any("< 58 mm (cobrimento 50 mm + d/2" in a for a in CH.avisos_geometria(res))
    assert any("< 100 mm (4d e 100 mm, N-0134)" in a for a in CH.avisos_geometria({**res, "n0134": True}))
    # pós-instalado: embutimento ≥ 5d só com a N-0134; o automático também só começa em 5d com ela
    pos = CH.normalizar({"tipo": "pos", "d": "M20", "hef": 80, "np": 30})
    assert not any("5d" in a for a in CH.avisos_geometria(pos))
    assert any("5d = 100 mm" in a for a in CH.avisos_geometria({**pos, "n0134": True}))
    assert CH.hefs_genericos(pos, "M20")[0] == 80.0
    assert CH.hefs_genericos({**pos, "n0134": True}, "M20")[0] == 100.0


def test_n0134_e_solda_no_2k():
    m = M.novo_modelo()
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    CH.definir(m, a, {**RES, "n0134": True, "solda_b": 8, "solda_lw": 150, "solda_eletrodo": "E60",
                      "solda_linhas": 3})
    linhas = CH.linhas_s2k(m, str)
    lido = CH.ler_s2k(linhas, int)[a]
    assert lido == m.chumbadores[a] and lido["n0134"] and lido["solda_eletrodo"] == "E60" and lido["solda_linhas"] == 3
    for k in ("N0134", "SoldaB", "SoldaLw", "Eletrodo", "SoldaLinhas"):      # arquivo de antes
        del linhas[0][k]
    velho = CH.ler_s2k(linhas, int)[a]
    assert not velho["n0134"] and all(velho[k] == D.PADRAO[k] for k in S.PADRAO)


def test_janela_solda_e_n0134():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.chumbador_ui import DialogoChumbador
    from testes.test_chumbadores_ui import _sem_corte
    dlg = DialogoChumbador(None, None)
    _sem_corte(dlg)
    assert dlg.ck_n0134.isVisibleTo(dlg) and not dlg.ck_n0134.isChecked() and not dlg.sp_sb.isVisibleTo(dlg)
    dlg.cb_tipo.setCurrentIndex(dlg.cb_tipo.findData("pre"))
    dlg.cb_d.setCurrentIndex(dlg.cb_d.findData("M20"))
    dlg.sp_sx.setValue(90.0)
    assert "espaçamento" not in dlg.lb_aviso.text()                          # 90 ≥ 4d = 80 (ACI)
    dlg.ck_n0134.setChecked(True)
    assert "N-0134" in dlg.lb_aviso.text()
    dlg.cb_lig.setCurrentIndex(dlg.cb_lig.findData("ressalto"))
    _sem_corte(dlg)
    assert all(w.isVisibleTo(dlg) for w in (dlg.sp_sb, dlg.sp_lw, dlg.cb_eletrodo, dlg.sp_filetes))
    dlg.sp_sb.setValue(6.0)
    dlg.cb_eletrodo.setCurrentIndex(dlg.cb_eletrodo.findData("E60"))
    v = CH.normalizar(dlg.valores())
    assert (v["n0134"], v["solda_b"], v["solda_eletrodo"], v["solda_linhas"]) == (True, 6.0, "E60", 2)
    dlg2 = DialogoChumbador(None, v)
    assert dlg2.ck_n0134.isChecked() and dlg2.sp_sb.value() == 6.0 and dlg2.cb_eletrodo.currentData() == "E60"
    dlg.cb_prod.setCurrentIndex(dlg.cb_prod.findData("hilti-has-d"))
    assert not dlg.ck_n0134.isVisibleTo(dlg)                                # produto: mínimos do ETA
