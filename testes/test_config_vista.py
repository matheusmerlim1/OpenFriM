"""Opções de vista pedidas em 09/dez: valores/legenda separados, botão ⚙ Configurações, Abrir aceita IGES,
sem botões Importar na barra, Meus perfis."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def j(tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "cfg.ini"))
    from interface.app import Janela
    w = Janela(fora_da_tela=True)
    yield w
    w.modificado = False
    w.close()


def test_valores_e_legenda_independentes(j):
    j.ck_valores.setChecked(False)
    assert not j.ac_valores.isChecked()
    j.ac_legenda.setChecked(False)
    assert not j.ck_legenda.isChecked()
    assert j.cfg.value("vista/legenda") == "0" and j.cfg.value("vista/valores") == "0"


def test_legenda_oculta_nao_desenha_barra(j):
    j.ck_legenda.setChecked(False)
    j._legenda_info = "x"

    class Pl:
        def add_scalar_bar(self, **k):
            raise AssertionError("não devia desenhar a legenda")

    class Ator:
        class mapper:
            class lookup_table:
                annotations = {}
    est = j.grafico.estilo("Esforço V2")
    j._legenda(Pl(), Ator(), "Esforço V2", "Esforço V2 (kN)", est, (0.1, 0.5), 12, 0.0, 1.0, None, (0.0, 1.0))
    assert j._legenda_info is None


def test_menu_configuracoes(j):
    m = j._montar_menu_config()
    textos = [a.text() for a in m.actions()]
    assert "Mostrar valores" in textos and "Mostrar legenda (barra de cores)" in textos
    assert any("Cores das linhas" in t for t in textos) and any("Meus perfis" in t for t in textos)
    a = next(a for a in m.actions() if a.text() == "Mostrar valores")
    a.setChecked(not a.isChecked())
    assert j.ck_valores.isChecked() == a.isChecked()


def test_sem_botoes_importar_na_barra(j):
    from PySide6.QtWidgets import QToolBar
    nomes = [a.text() for tb in j.findChildren(QToolBar) for a in tb.actions()]
    assert "Importar IGES" not in nomes and "Importar SOLIDWORKS" not in nomes


def test_abrir_iges_vira_importar(j, monkeypatch):
    chamado = []
    monkeypatch.setattr(j, "importar_iges", lambda arq: chamado.append(arq))
    j.abrir("C:/x/linhas.IGS")
    assert chamado == ["C:/x/linhas.IGS"]


def test_meus_perfis_novo_e_remover(j, tmp_path):
    from interface.meus_perfis_ui import DialogoMeusPerfis
    from nucleo import perfis_usuario as PU
    from nucleo.modelador import catalogo
    d = DialogoMeusPerfis(j)
    nome = d.novo(preencher=lambda dlg: (dlg.ed_nome.setText("MEU-W1"), dlg._ok(), True)[-1])
    assert nome == "MEU-W1" and "MEU-W1" in PU.nomes() and "MEU-W1" in catalogo()
    assert str(tmp_path) in str(PU.arquivo())
    from interface.esboco_ui import grupos_perfis
    assert any("MEU-W1" in ps for tipos in grupos_perfis().values() for ps in tipos.values())
    d.lista.setCurrentRow(PU.nomes().index("MEU-W1"))
    assert d.remover_sel(confirmar=False)
    assert "MEU-W1" not in catalogo()


def test_botoes_da_aba_resultados_tem_icones_diferentes(j):
    """10/dez: "mesmo ícone, são coisas diferentes" — cada botão com seu ícone; perfis ↔ linhas troca o ícone."""
    def img(a):
        return a.icon().pixmap(32, 32).toImage()
    acs = [j.ac_perfis_res, j.ac_diagrama, j.ac_valores, j.ac_legenda, j.ac_perfis]
    imgs = [img(a) for a in acs]
    for i in range(len(imgs)):
        for k in range(i + 1, len(imgs)):
            assert imgs[i] != imgs[k], (acs[i].text(), acs[k].text())
    antes = img(j.ac_perfis)
    j.ck_perfis.setChecked(not j.ck_perfis.isChecked())
    assert img(j.ac_perfis) != antes


def test_menu_configuracoes_troca_tema(j):
    """10/dez: tema claro/escuro também no botão ⚙ Configurações."""
    m = j._montar_menu_config()
    mt = next(a.menu() for a in m.actions() if a.text() == "Tema")
    alvo = "escuro" if j.tema == "claro" else "claro"
    next(a for a in mt.actions() if a.text().lower() == alvo).trigger()
    assert j.tema == alvo and j.ac_escuro.isChecked() == (alvo == "escuro")


def test_estrutura_e_cores_na_barra_de_cima(j):
    """16/dez: 'Estrutura: linhas/perfis' e 'Cores das linhas…' ficam na barra de cima (antes de ⚙), fora da aba
    Perfil — usados a qualquer momento; o texto não fica cortado."""
    from PySide6.QtGui import QFontMetrics
    acs = j.tb_principal.actions()
    i_mola = acs.index(j.ac_mola_tb)
    assert acs.index(j.ac_perfis) < i_mola and acs.index(j.ac_cores) < i_mola
    j.resize(1600, 900)
    j.show()
    for a in (j.ac_perfis, j.ac_cores):
        bt = j.tb_principal.widgetForAction(a)
        assert bt.isVisible()
        assert bt.width() >= QFontMetrics(bt.font()).horizontalAdvance(a.text().replace("\n", " "))
    j.ac_perfis.trigger()
    assert j.ac_perfis.text() == "Estrutura: linhas"
    nomes_cm = [a.text() for a in j.findChildren(type(j.ac_perfis)) if a is not j.ac_perfis and a.text().startswith("Estrutura")]
    assert not nomes_cm                                       # não há uma cópia na faixa de comandos


def test_secoes_barras_e_tabela_de_areas_so_no_painel_direito(j):
    """16/dez: Seções, Barras e Tabela de áreas saíram da faixa — os dados ficam nas abas do painel direito. UX A16
    (645e60f) trouxe de volta o botão grande Seções na aba 2, de propósito (editor à esquerda, na ordem do projeto;
    test_ux_fluxo_faixa) — o teste continuava cobrando a faixa de 16/dez e falhava na base (erros-10)."""
    b2 = {t.replace("\n", " ") for t in j.cm.paginas["2 Perfil"].botoes}
    assert not {"Barras", "Tabela de áreas"} & b2 and "Seções" in b2
    abas = [j.editor.abas.tabText(k) for k in range(j.editor.abas.count())]
    assert {"Seções", "Barras", "Áreas"} <= set(abas)
    j.ac_direita.setChecked(False)
    j.ac_direita.setChecked(True)
    assert j.mostrar_aba("Barras") and j.editor.abas.tabText(j.editor.abas.currentIndex()) == "Barras"


def test_fundo_da_vista_pela_engrenagem(j):
    """16/dez: ⚙ Configurações › Fundo da vista — branco, degradê, cinza, escuro, outra cor ou o do tema; fica salvo."""
    from interface import fundo_vista as FV
    m = j._montar_menu_config()
    sub = next(a.menu() for a in m.actions() if a.menu() is not None and a.text() == "Fundo da vista")
    nomes = [a.text() for a in sub.actions()]
    assert nomes == [v[0] for v in FV.FUNDOS.values()]
    next(a for a in sub.actions() if a.text() == "Branco").trigger()
    assert j.cfg.value("vista/fundo") == "branco"
    assert tuple(round(x, 3) for x in j.vista.renderer.GetBackground()) == (1.0, 1.0, 1.0)
    FV.definir(j, "cor", "#336699")
    r, g, b = j.vista.renderer.GetBackground()
    assert (round(r * 255), round(g * 255), round(b * 255)) == (0x33, 0x66, 0x99)
    FV.definir(j, "solidworks")
    assert j.vista.renderer.GetGradientBackground()
    j.definir_tema("escuro")                                  # trocar o tema não apaga a escolha
    assert j.vista.renderer.GetGradientBackground() and j.cfg.value("vista/fundo") == "solidworks"
    FV.definir(j, "tema")
    assert FV.escolha(j.cfg)[0] == "tema"
    j.definir_tema("claro")
