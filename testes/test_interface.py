"""Janela fora da tela (QT_QPA_PLATFORM=offscreen): abrir, rodar, verificar, selecionar barra, salvar figura, memória."""
import os

import numpy as np

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402
from testes.test_projeto import S2K  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_fluxo_completo(app, tmp_path):
    from interface.app import Janela
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))   # a janela já abre com peça nova; carrega como o Abrir
    j.cb_combo.setCurrentText("C1")
    j.cb_motor.setCurrentIndex(1)                         # solver interno: não depende do OpenSees.exe
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    j.selecionar(1)
    assert "razão" in j.lb_barra.text() and j.tb_est.rowCount() >= 2
    for v in ("Deformada", "Esforço M3", "Razão (norma)"):
        j.cb_vista.setCurrentText(v)
        png = j.salvar_figura(legenda=v)
        assert os.path.getsize(png) > 10_000
    j.gerar_memoria(str(tmp_path / "m.docx"))
    assert (tmp_path / "m.docx").stat().st_size > 30_000
    j.close()


def test_modelar_na_tela_e_analisar(app, tmp_path):
    """Mesmo programa para modelar e analisar: tudo pelos widgets, sem linha de comando."""
    from interface.app import VISTAS, Janela
    from testes.test_iges import _iges
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path / "trab"))
    ed = j.editor
    ed.cb_perfil.setCurrentText("W150X29.8")
    ed._secao_catalogo()
    igs = tmp_path / "estrutura.igs"
    igs.write_text(_iges([(110, 0, [0, 0, 0, 0, 0, 3000], 0), (110, 0, [0, 0, 3000, 4000, 0, 3000], 0),
                          (110, 0, [4000, 0, 3000, 4000, 0, 0], 0)]), encoding="latin-1")
    assert len(j.importar_iges(str(igs), "W150X29.8", grupos=[], tol=1.0)) == 3
    base = [int(ed.t_nos.texto(i, 0)) for i in range(ed.t_nos.rowCount()) if ed.t_nos.texto(i, 3) == "0"]
    ed.editar("Nós", ("nos", base))                                      # apoios nos nós de cota 0 (painel esquerdo)
    p = ed.paineis["Nós"]
    p.campos["apoio"].setCurrentIndex(p.campos["apoio"].findData("Engaste"))
    assert ed.aplicar_edicao()
    assert len(j.proj.sap.restricoes) == 2
    ed.e_pad.setText("LIVE")
    ed._novo_padrao()
    j.abrir_carga_clique("dist", "LIVE")                                 # carga distribuída na viga (barra 2), 3 kN/m
    j.cc_definir_selecao([2])
    j.pcc.campos["direcao"].setCurrentIndex(j.pcc.campos["direcao"].findData("Gravity"))
    j.pcc.campos["valor"].setValue(3.0)
    assert j.cc_aplicar(False)
    c = j.proj.sap.padroes["LIVE"].barras
    assert len(c) == 1 and c[0].barra == 2 and c[0].trechos[0][2] == 3.0
    ed.e_comb.setText("C1")
    ed._nova_combo()
    ed.editar("Combinações", ("combo", "C1"))                            # fatores pelo painel da esquerda
    ed.paineis["Combinações"].campos["fatores"].setText("1,2 DEAD + 1,6 LIVE")
    assert ed.aplicar_edicao()
    assert j.proj.sap.combos["C1"]["casos"] == [("DEAD", 1.2), ("LIVE", 1.6)]
    ed.cb_metodo.setCurrentText("LRFD")
    assert j.proj.sap.preferencias_aco["Provision"] == "LRFD"
    j.cb_combo.setCurrentText("C1")
    j.cb_motor.setCurrentIndex(1)
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    assert set(j.aisc) == {1, 2, 3}
    j.ck_rotulos.setChecked(True)
    for v in VISTAS[:-1]:
        j.cb_vista.setCurrentText(v)
        png = j.salvar_figura(str(tmp_path / f"{v}.png"), tamanho=(800, 500))
        assert os.path.getsize(png) > 5_000, v
    assert os.path.getsize(j.print_janela(str(tmp_path / "janela.png"))) > 5_000
    salvo = j.proj.salvar(tmp_path / "portico.$2k")
    assert Projeto.abrir(salvo).sap.combos["C1"]["casos"] == [("DEAD", 1.2), ("LIVE", 1.6)]
    j.modificado = False
    j.close()


def test_visual_windows11(app):
    from interface.app import aplicar_estilo
    assert aplicar_estilo(app) == "windows11"          # PySide6 ≥ 6.7 no Windows
    assert app.style().name().lower() == "windows11"


def test_modelo_novo_barra_direto_do_catalogo_e_camera(app, tmp_path):
    """Regressão (08/dez, usuário: "não aparece nada"): modelo novo → nós fora da câmera e barra exigindo seção
    definida antes. Agora a câmera reenquadra quando o modelo cresce e a aba Barras aceita perfil do catálogo."""
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    ed = j.editor
    for e, v in zip(ed.e_p1 + ed.e_p2, ["0", "0", "0", "6000", "0", "4000"]):
        e.setText(v)
    ed.cb_secao_nova.setCurrentText("w200x46.1")
    ed._nova_barra()
    assert list(j.proj.sap.secoes) == ["W200X46.1"] and len(j.proj.sap.barras) == 1
    assert j._lim_camera == (0.0, 0.0, 0.0, 6000.0, 0.0, 4000.0)
    j.vista.render()
    x0, x1, y0, y1, z0, z1 = j.vista.bounds
    assert x1 - x0 >= 6000 and z1 - z0 >= 4000                   # a barra está na cena
    cam = np.array(j.vista.camera.focal_point)
    assert np.allclose(cam, [3000, 0, 2000], atol=600)           # e a câmera olha para ela
    j.close()


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


def test_desenhar_barras_clicando(app, tmp_path):
    """Clique perto de nó gruda nele; clique no vazio cai no plano Z, na grade; cliques seguidos encadeiam barras."""
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    ed = j.editor
    for e, v in zip(ed.e_p1 + ed.e_p2, ["0", "0", "0", "6000", "0", "0"]):
        e.setText(v)
    ed.cb_secao_nova.setCurrentText("IPE200")
    ed._nova_barra()
    j.vista.ren_win.SetSize(900, 600)                 # sem tela a vista nasce com 0 × 0 px
    j.camera("xy")                                    # planta: clique no vazio cai no plano Z = 0
    j.vista.render()
    j.alternar_desenho(True)
    assert j.clique_desenho(*_tela(j, (0, 0, 0))) is None             # 1º clique: início no nó 1
    alvo = _tela(j, (3010, 2960, 0))                                     # ponto solto → grade de 100 mm
    f = j.clique_desenho(*alvo)
    m = j.proj.sap
    assert f is not None and np.allclose(m.juntas[m.barras[f]["j"]], [3000, 3000, 0])
    f2 = j.clique_desenho(*_tela(j, (6000, 0, 0)))                      # continua do último ponto até o nó 2
    assert m.barras[f2]["i"] == m.barras[f]["j"] and m.barras[f2]["j"] == 2
    j._fim_sequencia()
    assert j._ponto_ini is None and len(m.barras) == 3
    j.alternar_desenho(False)
    j.modificado = False
    j.close()


def test_maximizar_vista_recolhe_paineis(app):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j.show()
    assert all(d.isVisible() for d in j._docks.values())
    j.maximizar_vista(True)
    assert not any(d.isVisible() for d in j._docks.values()) and j.ac_max_tb.isChecked()
    j.maximizar_vista(False)
    assert all(d.isVisible() for d in j._docks.values())
    j.close()


def test_aba_norma_preenche_e_gera_combinacoes_e_compara(app, tmp_path):
    """Pedidos (09/dez): escolher a norma já preenche os parâmetros dela (método, 1/3, Cm, análise) e gera as
    combinações a partir do Tipo dos padrões; 'Comparar normas' verifica por várias e mostra o parecer."""
    from interface.app import Janela
    from interface.comparar_ui import DialogoNormas, DialogoParecer
    from nucleo.comparacao import verificar_normas
    from nucleo import modelador as M
    from nucleo.conversor_sap import Padrao
    m = M.novo_modelo()
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 6000, 0, 0)
    M.adicionar_barra(m, a, b, "W250X32.7")
    M.definir_apoio(m, a, M.APOIOS["Rótula (fixo)"])
    M.definir_apoio(m, b, M.APOIOS["Garfo (U1 U2 U3 R1)"])
    m.padroes["WX"] = Padrao("WX", tipo="Wind")
    M.carga_distribuida(m, "DEAD", 1, "Gravity", 4.0)
    M.carga_distribuida(m, "WX", 1, "Gravity", 1.0)
    m.combos["C1"] = {"tipo": "Linear Add", "casos": [("DEAD", 1.0), ("WX", 1.0)], "aco": "Strength"}
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(M.escrever_s2k(m, tmp_path / "v.$2k"), tmp_path / "t"))
    ed = j.editor
    assert ed.t_pad.texto(1, 2) == "Wind"                                       # coluna Tipo na aba Cargas
    ed.cb_norma.setCurrentText("API RP 2A-WSD")
    assert ed.e_combos13.text() == "C1" and "1/3 em: C1" in ed.lb_preset.text()  # preenchido pela norma
    ed.cb_norma.setCurrentText("NBR 8800:2008")
    assert set(ed.cb_par) == {"psi0_uso"} and ed.bt_gerar.isEnabled()
    ed.cb_norma.setCurrentText("NBR 14762:2010")                                # formados a frio (20/dez)
    assert set(ed.cb_par) == {"psi0_uso"} and j.proj.sap.verificacao["Norma"] == "NBR 14762:2010"
    ed.ck_kl.setChecked(True)                                                   # KL pela flambagem global
    assert j.proj.sap.verificacao["KLGlobal"] == "Sim"
    ed.ck_kl.setChecked(False)
    assert "KLGlobal" not in j.proj.sap.verificacao
    ed.e_lz.setText("500")                                                      # Lz fixo (torção travada)
    ed.e_lz.editingFinished.emit()
    assert j.proj.sap.verificacao["Lz"] == "500"
    ed.e_lz.setText("")
    ed.e_lz.editingFinished.emit()
    assert "Lz" not in j.proj.sap.verificacao
    ed.cb_norma.setCurrentText("NBR 8800:2008")
    nomes = ed._gerar_combos()
    m2 = j.proj.sap
    assert nomes and all(m2.combos[n]["aco"] == "Strength" for n in nomes) and m2.combos["C1"]["aco"] is None
    ed.cb_norma.setCurrentText("AISC 360-16")
    assert not ed.bt_gerar.isEnabled() and m2.preferencias_aco["AnalMethod"] == "Direct Analysis"
    d = DialogoNormas(j, m2)
    assert d.normas() == ["AISC 360-16"]
    res = verificar_normas(j.proj, ["NBR 8800:2008", "DNV-OS-C101 (LRFD)"], motor="interno")
    j._mostrar_parecer = False
    j._comparou(res)
    assert j.aisc[1]["norma"] in ("NBR 8800:2008", "DNV-OS-C101 (LRFD)")
    dp = DialogoParecer(j, res)
    assert dp.tabela.rowCount() == 1 and "PARECER" in dp.texto.toPlainText()
    assert dp.resumo.rowCount() == 2 and dp.texto.isHidden()                    # detalhes só no botão
    dp.bt_detalhes.click()
    assert not dp.texto.isHidden() and "Esconder" in dp.bt_detalhes.text()
    j.modificado = False
    j.close()
