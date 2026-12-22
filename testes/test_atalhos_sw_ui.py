"""Interface: botão Importar do SOLIDWORKS (prévia, marcar, aplicar) e a caixa Procurar comando (Ctrl+Shift+P).

Registro e nomes do SW são FALSOS (monkeypatch em nucleo.atalhos_sw); as configurações são um dicionário."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QAction  # noqa: E402

from interface import atalhos as AT  # noqa: E402
from interface import procurar_comando as PC  # noqa: E402
from nucleo import atalhos_sw as SW  # noqa: E402

A = SW.AtalhoSW
FALSOS = [A(32885, "Circle", "C", "teclado"), A(32775, "Extruded Cut", "Ctrl+E", "teclado"),
          A(33065, "Mate", "Ctrl+M", "teclado"), A(32817, "Plane", "pl", "busca"),
          A(33594, "Normal To", "Ctrl+8", "removido")]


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


def _linha(d, tipo, atalho):
    return next(r for r, ln in enumerate(d.linhas) if ln.tipo == tipo and ln.atalho == atalho)


def test_importar_previa_marca_e_aplica(j, monkeypatch):
    monkeypatch.setattr(SW, "ler_maquina", lambda *a, **k: (2023, list(FALSOS)))
    cfg = Cfg()
    da = AT.DialogoAtalhos(j, cfg)
    d = da.importar_sw(exec_=False)
    assert "SOLIDWORKS 2023" in d.lb.text() and "3 atalho(s) de teclado" in d.lb.text()
    rc, re_, rm = _linha(d, "teclado", "C"), _linha(d, "teclado", "Ctrl+E"), _linha(d, "teclado", "Ctrl+M")
    assert d.marcado(rc) and not d.marcado(re_)                     # conflito com Exportar (Ctrl+E): desmarcado
    assert "Exportar para o SAP2000" in d.t.item(re_, 5).text()
    assert d.t.isRowHidden(rm) and d.t.item(rm, 4).text() == "—"      # sem equivalente: recolhido
    d.ck_todos.setChecked(True)
    assert not d.t.isRowHidden(rm)
    rn = _linha(d, "removido", "Ctrl+8")
    d.marcar(re_, True)
    d.marcar(rn, True)
    assert d.aplicar() == 4
    assert da.mapa["Ferramentas/Círculo"] == "C" and da.mapa["Ferramentas/Corte"] == "Ctrl+E"
    assert da.mapa["Arquivo/Exportar para o SAP2000 (.sdb ou .s2k)"] == ""          # passou para o Corte
    assert da.mapa["Vista › Orientação (como no SOLIDWORKS)/Normal a"] == ""
    assert cfg == {}                                                     # só grava no OK do diálogo de atalhos
    da.aceitar()
    assert cfg["atalhos/Ferramentas/Círculo"] == "C" and cfg["atalhos_busca/pl"] == "Ferramentas/Plano"
    assert AT.ler_busca(cfg) == {"pl": "Ferramentas/Plano"}


def test_sem_solidworks_mensagem_clara(j, monkeypatch):
    monkeypatch.setattr(SW, "ler_maquina", lambda *a, **k: None)
    d = AT.DialogoAtalhos(j, Cfg()).importar_sw(exec_=False)
    assert "SOLIDWORKS não encontrado" in d.lb.text() and ".sldreg" in d.lb.text() and d.linhas == []


def test_importar_de_arquivo_sldreg(j, monkeypatch, tmp_path):
    monkeypatch.setattr(SW, "ler_maquina", lambda *a, **k: None)
    monkeypatch.setattr(SW, "leitor_dll", lambda caminho: {32873: "Line"}.get)
    p = tmp_path / "x.sldreg"
    p.write_text("Windows Registry Editor Version 5.00\n[HKEY_CURRENT_USER\\Software\\SolidWorks\\SOLIDWORKS 2022\\"
                 "User Interface\\Settings\\Search Shortcuts]\n\"CommandIDs\"=\"32873\"\n\"32873\"=\"li\"\n",
                 encoding="utf-16")
    da = AT.DialogoAtalhos(j, Cfg())
    d = da.importar_sw(exec_=False)
    assert d.abrir_arquivo(str(p)) and d.rb_arq.isChecked()
    assert "SOLIDWORKS 2022 (do arquivo)" in d.lb.text()
    r = _linha(d, "busca", "li")
    assert d.linhas[r].chave == "Ferramentas/Linha" and d.marcado(r)
    d.aplicar()
    assert da.atalhos_busca["li"] == "Ferramentas/Linha"


def test_procurar_comando_no_dialogo_e_sem_conflito(j):
    cmds = {c.chave: c for c in AT.coletar(j)}
    assert cmds["Ferramentas/Procurar comando"].padrao == PC.ATALHO == "Ctrl+Shift+P"
    assert AT.conflitos({k: c.padrao for k, c in cmds.items()}) == {}            # Ctrl+Shift+P estava livre
    AT.aplicar_salvos(j, Cfg({"atalhos/Ferramentas/Procurar comando": "Ctrl+K"}))
    assert j.ac_procurar_comando.shortcut().toString() == "Ctrl+K"               # configurável como os outros


def test_procurar_filtra_sem_acento_e_executa(j):
    chamado = []
    a = QAction("Comando de teste", j)
    a.triggered.connect(lambda: chamado.append(1))
    j._acoes_cm["Comando de teste"] = a
    d = PC.abrir(j, exec_=False)
    assert [c.chave for c in d.encontrados("circulo")][0] == "Ferramentas/Círculo"
    assert all("Procurar comando" not in c.chave for c in d.encontrados("procurar"))
    d.ed.setText("teste comando")
    assert d.lista.count() == 1
    d.eventFilter(d.ed, _tecla(Qt.Key_Return))
    assert chamado == [1]


def test_procurar_entende_atalho_de_busca_do_sw(j):
    chamado = []
    a = QAction("Alvo da busca", j)
    a.triggered.connect(lambda: chamado.append(1))
    j._acoes_cm["Alvo da busca"] = a
    j.cfg.setValue("atalhos_busca/zq", "Ferramentas/Alvo da busca")
    try:
        d = PC.abrir(j, exec_=False)
        d.ed.setText("ZQ")
        assert d.lista.item(0).data(Qt.UserRole) == "Ferramentas/Alvo da busca"
        assert d.lista.item(0).text().startswith("★ ") and "busca: zq" in d.lista.item(0).text()
        assert d.executar() and chamado == [1]
    finally:
        j.cfg.remove("atalhos_busca/zq")


def _tecla(k):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    return QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier)
