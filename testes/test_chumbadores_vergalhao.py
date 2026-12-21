"""Vergalhão CA-50 como chumbador (21/dez, nucleo/chumbadores_vergalhao): dados da NBR 7480, contas conferidas à mão
(barra reta pela aderência do ACI 318-19 25.4.2.4 e barra com gancho pelo 17.6.3.2.2 b), cone sem a fórmula de
cabeça, sem ruptura lateral, textos e avisos, automático (série do vergalhão e entre todos os produtos), gravação no
.$2k (arquivo antigo = reto) e a janela (offscreen, textos sem corte)."""
import math
import os

import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_auto as AU
from nucleo import chumbadores_dados as D
from nucleo import chumbadores_vergalhao as VG
from nucleo import modelador as M

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# placa 2 × 2, sx = sy = 200 mm, longe de bordas, f'c 25 MPa fissurado, 4 × vergalhão Ø16 CA-50 reto, hef 250 mm
PLACA = {"material": "CA-50", "d": "V16", "hef": 250, "fc": 25, "linhas": 2, "colunas": 2, "sx": 200, "sy": 200}
# ressalto 300 × 300 × 300 sobre laje de 150 (ha 450), 4 barras nas diagonais em (±100, ±100): 50 mm das faces
RES = {**PLACA, "ligacao": "ressalto", "n": 4, "raio": 100 * math.sqrt(2), "bx": 300, "by": 300, "hp": 300,
       "laje": 150}


def test_dados_nbr7480_e_normalizar():
    areas = {"V8": 50.3, "V10": 78.5, "V12.5": 122.7, "V16": 201.1, "V20": 314.2, "V25": 490.9, "V32": 804.2}
    for d, a in areas.items():                                       # NBR 7480: área nominal (mm²)
        assert D.diametro(d)[1] == pytest.approx(a, abs=0.05) and D.diametro(d)[2] == 0.0
    assert D.familia("V16") == D.VERGALHOES and D.texto_diametro("V12.5") == "Ø12,5"
    assert D.material("CA-50")[1:] == (500.0, 540.0, False)          # alongamento 8 % < 14 %: frágil
    c = CH.normalizar({"material": "CA-50", "d": "M20", "tipo": "pos"})
    assert (c["d"], c["tipo"], c["ponta"], c["eh"]) == ("V16", "pre", "reto", None)
    assert CH.normalizar({"material": "F1554-36", "d": "V20"})["d"] == D.PADRAO["d"]
    with pytest.raises(ValueError):
        CH.normalizar({**PLACA, "ponta": "dobrado"})


def test_barra_reta_conferida_a_mao():
    ch = CH.normalizar(PLACA)
    # cb = min(longe; 200/2) = 100 → cb/db = 6,25 → 2,5; ψt = ψe = 1, ψs = 0,8 (16 ≤ 19), ψg = 1,15 (fy 500 > 420)
    # ld = 500/(1,1·√25)·(0,8·1,15)/2,5·16 = 90,909·0,368·16 = 535,27 mm (≥ 300)
    assert VG.cb(ch) == 100.0 and VG.ld(ch) == pytest.approx(535.27, abs=0.01)
    f = A.forcas(ch, [0, 0, -40e3, 0, 0, 0])                         # 40 kN de arrancamento → 10 kN por barra
    r = A.resistencias(ch, f)
    As = math.pi * 16 ** 2 / 4                                        # 201,06 mm²
    # aderência: φ·As·fy·hef/ld = 0,75·201,06·500·250/535,27 = 35 215 N
    assert r["pullout"] == pytest.approx(0.75 * As * 500 * 250 / 535.2727, rel=1e-5)
    assert r["pullout"] == pytest.approx(35215, abs=1)
    # aço frágil: φNsa = 0,65·201,06·540 = 70 573 N; φVsa = 0,60·0,6·201,06·540 = 39 086 N (17.7.1.2 a)
    assert r["aco_tracao"] == pytest.approx(70573, abs=1) and r["aco_corte"] == pytest.approx(39086, abs=1)
    # cone: Nb = 10·√25·250^1,5 = 197 642 N; ANc/ANco = 950²/(9·250²) = 1,6044 → φNcbg = 0,70·317 106 = 221 974 N
    assert r["cone"] == pytest.approx(221974, abs=2) and r["lateral"] is None
    assert A.razoes(ch, f)["pullout"] == pytest.approx(10e3 / 35215, rel=1e-4)
    assert CH.rotulos(ch)["pullout"] == VG.ROTULOS["reto"]
    av = CH.avisos_geometria(ch)
    assert any("ld = 535 mm" in a for a in av) and not any("solda" in a for a in av)
    assert "CA-50 S" in VG.NOTA                                       # especificação afirmativa na nota
    longa = CH.normalizar({**PLACA, "hef": 600})                     # hef ≥ ld: limite = escoamento As·fy
    assert A.resistencias(longa, f)["pullout"] == pytest.approx(0.75 * As * 500)
    assert not any("ld =" in a for a in CH.avisos_geometria(longa))


def test_barra_reta_no_ressalto_cb_pela_face():
    ch = CH.normalizar({**RES, "d": "V25", "hef": 350})
    # cb = min(50 até a face; 200/2) = 50 → 50/25 = 2,0; ψs = 1,0 (25 > 19), ψg = 1,15
    # ld = 500/(1,1·5)·1,15/2,0·25 = 1 306,8 mm; φNp = 0,75·490,87·500·350/1 306,8 = 49 301 N
    assert VG.cb(ch) == pytest.approx(50.0) and VG.ld(ch) == pytest.approx(1306.82, abs=0.01)
    f = A.forcas(ch, [0, 0, -40e3, 0, 0, 0])
    assert A.resistencias(ch, f)["pullout"] == pytest.approx(49301, abs=1)


def test_gancho_conferido_a_mao():
    ch = CH.normalizar({**PLACA, "ponta": "gancho"})
    f = A.forcas(ch, [0, 0, -40e3, 0, 0, 0])
    # eh padrão = 4,5·16 = 72 mm; Np = 0,9·25·72·16 = 25 920 N; φ = 0,70 → 18 144 N (fissurado)
    assert VG.eh_calculo(ch) == 72.0 and A.resistencias(ch, f)["pullout"] == pytest.approx(18144)
    nf = CH.normalizar({**ch, "fissurado": False})                    # ψc,P = 1,4 → 25 401,6 N
    assert A.resistencias(nf, f)["pullout"] == pytest.approx(25401.6)
    assert VG.eh_calculo(CH.normalizar({**ch, "eh": 100})) == 72.0   # limitado a 4,5·da
    e60 = CH.normalizar({**ch, "eh": 60})                             # 3·16 = 48 ≤ 60 ≤ 72: 0,7·0,9·25·60·16 = 15 120
    assert A.resistencias(e60, f)["pullout"] == pytest.approx(15120)
    curto = CH.normalizar({**ch, "eh": 40})                           # < 3·da: vale como barra reta
    assert A.resistencias(curto, f)["pullout"] == pytest.approx(35215, abs=1)
    assert any("< 3·d" in a for a in CH.avisos_geometria(curto))
    assert CH.rotulos(ch)["pullout"] == VG.ROTULOS["gancho"] and CH.rotulos(curto)["pullout"] == VG.ROTULOS["reto"]


def test_cone_sem_formula_de_cabeca_e_sem_lateral():
    f = A.forcas(CH.normalizar(PLACA), [0, 0, -40e3, 0, 0, 0])
    v = CH.normalizar({**PLACA, "hef": 300, "borda": 60})
    b = CH.normalizar({**v, "material": "F1554-36", "d": "M16"})
    # vergalhão: Nb = 10·5·300^1,5 = 259 808 N (barra com cabeça: 3,9·5·300^(5/3), 17.6.2.2.3)
    assert A._nb(v, 300.0) == pytest.approx(10 * 5 * 300 ** 1.5)
    assert A._nb(b, 300.0) == pytest.approx(3.9 * 5 * 300 ** (5 / 3))
    assert A.resistencias(v, f)["lateral"] is None and A.resistencias(b, f)["lateral"] is not None


def test_textos_ressalto_e_vista():
    ch = CH.normalizar({**RES, "ponta": "gancho"})
    assert CH.texto(ch).startswith("4 × vergalhão Ø16 CA-50 com gancho, embutimento 250 mm (pré-concretado) em "
                                   "ressalto 300 × 300 × 300 mm")
    av = CH.avisos_geometria(ch)
    assert not any("solda" in a for a in av)                         # solda verificada (razão), sem aviso
    r = {"ch": ch, "razao": 0.5, "governa": "pullout"}
    assert CH.rotulo_vista(r) == "4×Ø16 CA-50 gancho hef 250 ressalto — 0,50"
    assert CH.rotulo_governa(r) == VG.ROTULOS["gancho"]
    assert VG.NOTA in CH.notas([r])


def test_automatico_serie_do_vergalhao_no_ressalto():
    ch = CH.normalizar({**RES, "d": "V8", "hef": 100, "auto": True})
    cargas = [("C1", [0, 0, -30e3, 0, 0, 0], 1.0)]                   # 7,5 kN por barra
    esc, res = CH.automatico(ch, cargas)
    assert (esc["d"], esc["hef"]) == ("V8", 125.0)                    # Ø8 reto: hef 100 não passa na aderência
    assert esc["d"] in D.VERGALHOES and esc["material"] == "CA-50" and res["razao"] <= 1.0
    assert esc["hef"] <= 450 - 50                                     # ha − cobrimento
    hefs = CH.hefs_genericos(ch, esc["d"])
    i = hefs.index(esc["hef"])
    if i > 0:                                                         # embutimento anterior não passa
        assert CH.verificar({**esc, "hef": hefs[i - 1]}, cargas)["razao"] > 1.0


def test_automatico_todos_inclui_vergalhao_no_pre_concretado():
    todos = CH.normalizar({**PLACA, "material": "F1554-36", "d": "M16", "tipo": "pre", "produto": "todos"})
    cand = [c for _, c, _ in AU.candidatos(todos)]
    verg = [i for i, c in enumerate(cand) if c["material"] == "CA-50"]
    assert verg and all(cand[i]["produto"] is None and D.vergalhao(cand[i]["d"]) for i in verg)
    i_m16 = next(i for i, c in enumerate(cand) if c["d"] == "M16" and c["hef"] == 250)
    i_v16 = next(i for i, c in enumerate(cand) if c["d"] == "V16" and c["hef"] == 250)
    assert i_m16 < i_v16                                              # empate: barra roscada primeiro
    pos = CH.normalizar({**todos, "tipo": "pos", "np": 20})
    assert not any(c["material"] == "CA-50" for _, c, _ in AU.candidatos(pos))
    escolhido_v = CH.normalizar({**PLACA, "produto": "todos"})        # escolhido CA-50: roscada volta ao padrão
    mats = {c["material"] for _, c, _ in AU.candidatos(escolhido_v) if c["produto"] is None}
    assert mats == {D.PADRAO["material"], "CA-50"}


def test_gravado_no_2k_e_arquivo_antigo_e_reto():
    m = M.novo_modelo()
    a = M.adicionar_no(m, 0, 0, 0)
    M.definir_apoio(m, a, (True,) * 6)
    CH.definir(m, a, {**RES, "d": "V12.5", "ponta": "gancho", "eh": 50})
    linhas = CH.linhas_s2k(m, str)
    assert (linhas[0]["Material"], linhas[0]["Diametro"], linhas[0]["Ponta"], linhas[0]["Eh"]) == (
        "CA-50", "V12.5", "gancho", 50.0)
    assert CH.ler_s2k(linhas, int)[a] == m.chumbadores[a]
    for k in ("Ponta", "Eh"):                                         # arquivo de antes: reto
        del linhas[0][k]
    lido = CH.ler_s2k(linhas, int)[a]
    assert (lido["ponta"], lido["eh"], lido["d"]) == ("reto", None, "V12.5")


def test_arquivo_salvo_e_lido(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m = M.novo_modelo()
    a = M.adicionar_no(m, 0, 0, 0)
    M.definir_apoio(m, a, (True,) * 6)
    CH.definir(m, a, {**RES, "raio": 141.0, "ponta": "gancho"})
    M.escrever_s2k(m, tmp_path / "v.$2k")
    assert ler_sap(tmp_path / "v.$2k").chumbadores[a] == CH.normalizar({**RES, "raio": 141.0, "ponta": "gancho"})


def test_janela_vergalhao():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.chumbador_ui import DialogoChumbador
    from testes.test_chumbadores_ui import _sem_corte
    dlg = DialogoChumbador(None, None)
    assert not dlg.cb_ponta.isVisibleTo(dlg) and dlg.cb_d.findData("V16") < 0
    dlg.cb_mat.setCurrentIndex(dlg.cb_mat.findData("CA-50"))
    _sem_corte(dlg)
    lista = [dlg.cb_d.itemData(i) for i in range(dlg.cb_d.count())]
    assert tuple(lista) == D.VERGALHOES and dlg.cb_d.currentData() == "V16" and dlg.cb_d.currentText() == "Ø16"
    assert dlg.cb_tipo.currentData() == "pre" and not dlg.cb_tipo.isEnabled()
    assert dlg.cb_ponta.isVisibleTo(dlg) and not dlg.sp_eh.isVisibleTo(dlg)
    dlg.cb_ponta.setCurrentIndex(dlg.cb_ponta.findData("gancho"))
    dlg.sp_eh.setValue(60)
    _sem_corte(dlg)
    assert dlg.sp_eh.isVisibleTo(dlg) and "solda" not in dlg.lb_aviso.text()
    v = CH.normalizar(dlg.valores())
    assert (v["material"], v["d"], v["tipo"], v["ponta"], v["eh"]) == ("CA-50", "V16", "pre", "gancho", 60.0)
    dlg2 = DialogoChumbador(None, v)                                  # reabrir mostra o vergalhão
    assert dlg2.cb_d.currentData() == "V16" and dlg2.cb_ponta.currentData() == "gancho" and dlg2.sp_eh.value() == 60
    dlg2.cb_mat.setCurrentIndex(dlg2.cb_mat.findData("F1554-36"))    # volta à barra roscada
    assert dlg2.cb_d.currentData() == D.PADRAO["d"] and dlg2.cb_tipo.isEnabled()
    assert not dlg2.cb_ponta.isVisibleTo(dlg2)
