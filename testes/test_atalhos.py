"""Personalizar atalhos de teclado (como Ferramentas › Personalizar › Teclado do SOLIDWORKS)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface import atalhos as AT  # noqa: E402


class Cfg(dict):
    def value(self, k, d=None):
        return self.get(k, d)

    def setValue(self, k, v):
        self[k] = v

    def remove(self, k):
        self.pop(k, None)


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    yield j
    j.modificado = False
    j.close()


def test_conflitos_so_com_repetidos():
    assert AT.conflitos({"a": "Ctrl+S", "b": "ctrl+s", "c": "", "d": ""}) == {"ctrl+s": ["a", "b"]}


def test_lista_todos_os_comandos_de_menus_e_ferramentas(j):
    cmds = {c.chave: c for c in AT.coletar(j)}
    assert cmds["Arquivo/Salvar"].padrao == "Ctrl+S"
    assert "Ferramentas/Linha" in cmds and cmds["Ferramentas/Linha"].padrao == "L"
    assert any(k.startswith("Vista › Orientação") for k in cmds)                # submenus também
    assert cmds["Ajuda/Procurar atualizações"].padrao == ""                     # comando sem atalho: dá para criar


def test_criar_atalho_conflito_passa_para_o_novo_e_salva(j):
    cfg = Cfg()
    d = AT.DialogoAtalhos(j, cfg)
    assert d.definir("Ajuda/Procurar atualizações", "Ctrl+Shift+U", perguntar=lambda donos: True)
    assert not d.definir("Arquivo/Novo modelo", "Ctrl+S", perguntar=lambda donos: False)     # recusou: nada muda
    assert d.mapa["Arquivo/Salvar"] == "Ctrl+S" and d.mapa["Arquivo/Novo modelo"] == "Ctrl+N"
    assert d.definir("Arquivo/Novo modelo", "Ctrl+S", perguntar=lambda donos: donos == ["Arquivo/Salvar"])
    assert d.mapa["Arquivo/Salvar"] == "" and d.mapa["Arquivo/Novo modelo"] == "Ctrl+S"
    d.aceitar()
    assert cfg == {"atalhos/Ajuda/Procurar atualizações": "Ctrl+Shift+U", "atalhos/Arquivo/Novo modelo": "Ctrl+S",
                   "atalhos/Arquivo/Salvar": ""}
    cmds = {c.chave: c for c in AT.coletar(j)}
    assert cmds["Arquivo/Novo modelo"].acao.shortcut().toString() == "Ctrl+S"
    # outra janela (programa reaberto) aplica o que foi salvo
    from interface.app import Janela
    j2 = Janela(fora_da_tela=True)
    try:
        assert AT.aplicar_salvos(j2, cfg) == 3
        c2 = {c.chave: c for c in AT.coletar(j2)}
        assert c2["Ajuda/Procurar atualizações"].acao.shortcut().toString() == "Ctrl+Shift+U"
        assert c2["Arquivo/Salvar"].acao.shortcut().isEmpty() and c2["Arquivo/Salvar"].padrao == "Ctrl+S"
    finally:
        j2.modificado = False
        j2.close()


def test_restaurar_todos_volta_ao_padrao_e_limpa_as_configuracoes(j):
    cfg = Cfg({"atalhos/Arquivo/Salvar": "F9"})
    AT.aplicar_salvos(j, cfg)
    d = AT.DialogoAtalhos(j, cfg)
    assert d.mapa["Arquivo/Salvar"] == "F9"
    d.restaurar_todos()
    d.aceitar()
    assert cfg == {} and {c.chave: c for c in AT.coletar(j)}["Arquivo/Salvar"].acao.shortcut().toString() == "Ctrl+S"


def test_busca_filtra_por_nome_e_tecla(j):
    d = AT.DialogoAtalhos(j, Cfg())
    d.busca.setText("ctrl+s")
    visiveis = [d.cmds[r].nome for r in range(d.t.rowCount()) if not d.t.isRowHidden(r)]
    assert "Salvar" in visiveis and "Linha" not in visiveis


def test_personalizar_atalhos_tambem_em_configuracoes(j):
    """15/dez: o diálogo de personalizar atalhos também no botão ⚙ Configurações (só estava no menu Ajuda)."""
    m = j._montar_menu_config()
    chamado = []
    j.personalizar_atalhos = lambda: chamado.append(1)
    next(a for a in m.actions() if a.text() == "Personalizar atalhos de teclado…").trigger()
    assert chamado == [1]
