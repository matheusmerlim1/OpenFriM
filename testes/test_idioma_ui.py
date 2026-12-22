"""Interface em inglês e espanhol (interface/idioma_qt.py): a tela mostra o idioma, a lógica continua recebendo o
português (getters e sinais), fluxos que comparam texto funcionam, relatório e figuras saem traduzidos, ⚙ grava o
idioma. Os ganchos do Qt são globais: o fixture os desinstala no fim do módulo (não contamina o resto da suíte)."""
import os
import zipfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import idioma as I  # noqa: E402
from testes.test_simulacoes import app, j  # noqa: E402,F401

ESPERADO = {"en": {"menu": "File", "config": "⚙ Settings", "aba": "1 Sketch", "vista": "von Mises stress",
                   "figura": "Figure", "intro": "INTRODUCTION", "secao": "RECT. TUBE 250 x 150 x 6.4"},
            "es": {"menu": "Archivo", "config": "⚙ Configuración", "aba": "1 Croquis",
                   "vista": "Tensión de von Mises", "figura": "Figura", "intro": "INTRODUCCIÓN",
                   "secao": "TUBO RECT. 250 x 150 x 6,4"}}


@pytest.fixture(scope="module", autouse=True, params=["en", "es"])
def lingua(request):
    """Liga o idioma (ganchos do Qt + pyvista) para o módulo todo e desliga no fim."""
    from interface import idioma_qt
    velho = os.environ.get("OPENFRIM_IDIOMA")
    os.environ["OPENFRIM_IDIOMA"] = request.param
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    idioma_qt.iniciar()
    yield request.param
    os.environ.pop("OPENFRIM_IDIOMA", None)
    if velho:
        os.environ["OPENFRIM_IDIOMA"] = velho
    idioma_qt.desinstalar()
    lb = QtWidgets.QLabel("Salvar")                       # desligado: o texto vai para a tela como veio
    assert idioma_qt.exibido(lb, "text") == "Salvar" and not idioma_qt.instalado() and I.atual() == "pt"


def test_portugues_nao_instala_nada():
    """Em português (processo novo, como o programa) nenhum método do Qt/pyvista é trocado."""
    import subprocess
    import sys
    from pathlib import Path
    codigo = ("import os, sys; sys.path.insert(0, '.'); os.environ['OPENFRIM_IDIOMA'] = 'pt'\n"
              "from PySide6.QtWidgets import QApplication, QLabel, QComboBox\n"
              "from PySide6.QtCore import SignalInstance\n"
              "antes = (QLabel.__dict__['setText'], QComboBox.__dict__['currentText'], SignalInstance.connect)\n"
              "app = QApplication([])\n"
              "from interface import idioma_qt\n"
              "assert idioma_qt.iniciar(app=app) == 'pt' and not idioma_qt.instalado()\n"
              "depois = (QLabel.__dict__['setText'], QComboBox.__dict__['currentText'], SignalInstance.connect)\n"
              "assert depois == antes\n"
              "print('ok')\n")
    env = {**os.environ, "OPENFRIM_IDIOMA": "pt", "QT_QPA_PLATFORM": "offscreen"}
    r = subprocess.run([sys.executable, "-P", "-c", codigo], cwd=Path(__file__).resolve().parent.parent, env=env,
                       capture_output=True, text=True, timeout=120)
    assert r.stdout.strip() == "ok", r.stderr


def test_menus_faixa_e_configuracoes(lingua, j):  # noqa: F811
    from interface.idioma_qt import exibido
    e = ESPERADO[lingua]
    menus = [exibido(a, "text").replace("&", "") for a in j.menuBar().actions()]
    assert e["menu"] in menus
    assert [a.text() for a in j.menuBar().actions()][0] == "&Arquivo"            # a lógica vê o português
    assert exibido(j.bt_config, "text") == e["config"] and j.bt_config.text() == "⚙ Configurações"
    assert exibido(j.cm.abas, "tabText", 0) == e["aba"] and j.cm.abas.tabText(0) == "1 Esboço"
    m = j._montar_menu_config()
    nomes = [a.text() for a in m.actions()]
    assert "Idioma / Language / Idioma" in nomes
    sub = next(a.menu() for a in m.actions() if a.text() == "Idioma / Language / Idioma")
    marcados = [a.property("idioma") for a in sub.actions() if a.isChecked()]
    assert [exibido(a, "text") for a in sub.actions()] == ["Português", "English", "Español"]
    assert marcados == [lingua]


def test_combo_mostra_traduzido_e_devolve_portugues(lingua, j):  # noqa: F811
    from interface.idioma_qt import exibido
    recebidos = []
    j.cb_vista.currentTextChanged.connect(recebidos.append)
    j.cb_vista.setCurrentText("Tensão de von Mises")
    assert j.cb_vista.currentText() == "Tensão de von Mises"
    assert exibido(j.cb_vista, "currentText") == ESPERADO[lingua]["vista"]
    assert j.cb_vista.findText("Tensão de von Mises") >= 0
    assert recebidos[-1] == "Tensão de von Mises"                                  # sinal entrega o original


def test_fluxo_completo_em_outro_idioma(lingua, app, tmp_path):  # noqa: F811
    """O fluxo do test_interface (abrir, rodar, verificar, trocar a vista pelo combo, figura, memória) sem mudança."""
    from testes.test_interface import test_fluxo_completo
    test_fluxo_completo(app, tmp_path)


def test_criterios_de_icamento_em_outro_idioma(lingua, app):  # noqa: F811
    """Caixas que comparam o texto escolhido ("Offshore"…) continuam certas."""
    from testes.test_icamento_criterios_ui import test_todas_tristate_e_opcoes
    test_todas_tristate_e_opcoes(app)


def test_legenda_de_secoes_traduzida(lingua):
    import pyvista as pv
    pl = pv.Plotter(off_screen=True)
    pl.add_mesh(pv.Sphere())
    leg = pl.add_legend([["TUBO RET. 250 x 150 x 6,4", "red"], ["Seções", "blue"]])
    assert leg.GetEntryString(0) == ESPERADO[lingua]["secao"]
    assert leg.GetEntryString(1) == {"en": "Sections", "es": "Secciones"}[lingua]
    pl.close()


def test_memoria_completa_traduzida(lingua, j, tmp_path):  # noqa: F811
    from testes.test_memoria_mc import portico
    _, combos = portico(j, "AISC 360-16")
    dados = {"numero": "MC-TESTE-001", "titulo": "Pórtico de teste", "verificar": True}
    feitos = j.gerar_relatorio({"word": tmp_path / "mc.docx"}, combos, ["Deformada"], dados)
    with zipfile.ZipFile(feitos["word"]) as z:
        x = z.read("word/document.xml").decode("utf-8")
    e = ESPERADO[lingua]
    assert e["intro"] in x and f">{e['figura']} <" in x
    if lingua == "en":
        assert "INTRODUÇÃO" not in x and ">Figura <" not in x and ">Tabela <" not in x


def test_configuracoes_grava_o_idioma(lingua, j):  # noqa: F811
    from interface import idioma_ui
    outro = "es" if lingua == "en" else "en"
    assert idioma_ui.definir(j, outro, perguntar=False)
    assert j.cfg.value("geral/idioma") == outro
    assert I.atual() == lingua                                   # só vale ao reiniciar
    idioma_ui.definir(j, "pt", perguntar=False)
    prog, args = idioma_ui.comando()
    assert prog and (args[:1] == ["-P"] or not args)


def test_atalhos_continuam_com_chaves_em_portugues(lingua, j):  # noqa: F811
    """Atalhos salvos ("atalhos/<categoria>/<comando>") e o mapa SW→OpenFriM usam o texto em português das
    ações/menus: em outro idioma coletar() continua dando as mesmas chaves; Procurar comando mostra traduzido e acha
    pelo nome traduzido."""
    from interface.atalhos import coletar
    from interface.idioma_qt import exibido
    from interface.procurar_comando import ProcurarComando
    from testes.test_atalhos_sw import test_mapa_so_aponta_comandos_que_existem_na_janela
    chaves = {c.chave for c in coletar(j)}
    assert "Arquivo/Salvar" in chaves and "Arquivo/Salvar como" in chaves
    test_mapa_so_aponta_comandos_que_existem_na_janela()
    d = ProcurarComando(j)
    salvar = {"en": "save as", "es": "guardar como"}[lingua]
    achados = [c.chave for c in d.encontrados(salvar)]
    assert "Arquivo/Salvar como" in achados
    d.filtrar(salvar)
    mostrado = exibido(d.lista.item(0), "text").lower()
    assert salvar in mostrado and "salvar" not in mostrado
    d.close()


def test_titulo_da_vista_traduzido(j, lingua):
    """22/dez: o título no alto da vista ("Modelo — cor por perfil") saía em português no exe em inglês."""
    j.novo("portico")
    j.desenhar()
    tx = j.vista.actors["cabecalho"].GetInput()
    assert "Modelo — cor por perfil" not in tx and tx.startswith({"en": "Model", "es": "Modelo"}[lingua])
    assert tx != "Modelo — cor por perfil"
