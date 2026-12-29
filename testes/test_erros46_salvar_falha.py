"""Regressão (erros-46): falha ao salvar (sem acesso, disco cheio, rede).
- Projeto.salvar(novo) trocava o arquivo do projeto ANTES de gravar: um "Salvar como" que falhava deixava o projeto
  apontando para o arquivo que não existe (o Ctrl+S seguinte ia para lá);
- na janela a exceção caía no registro de erros do programa e, no "Salvar as alterações antes?" do fechar, a
  janela fechava sem salvar (o QCloseEvent já vem aceito). Agora: mensagem, salvar devolve None e o fechar para."""
import pytest

from nucleo.projeto import Projeto

QtWidgets = pytest.importorskip("PySide6.QtWidgets")


def test_salvar_como_que_falha_nao_troca_o_arquivo(tmp_path):
    pj = Projeto.novo(tmp_path)
    ok = pj.salvar(tmp_path / "a.$2k")
    (tmp_path / "pasta.$2k").mkdir()                    # destino impossível: é uma pasta
    with pytest.raises(OSError):
        pj.salvar(tmp_path / "pasta.$2k")
    assert pj.arquivo == ok
    assert not list(tmp_path.glob("*.gravando"))


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_janela_avisa_e_nao_fecha_sem_salvar(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    import interface.pt as PT
    from interface.app import Janela
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path))
    (tmp_path / "x.$2k").mkdir()
    w.proj.arquivo = tmp_path / "x.$2k"
    avisos = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: avisos.append(a[1:3]))
    monkeypatch.setattr(PT, "perguntar", lambda *a, **k: QMessageBox.Save)
    monkeypatch.setattr(w.vista, "iren", object(), raising=False)
    w.modificado = True
    assert w.salvar() is None
    assert avisos and avisos[0][0] == "Erro ao salvar o modelo"
    assert w.modificado
    assert w._descartar_ok() is False                   # o fechar (closeEvent) ignora o evento: a janela fica
    w.modificado = False
    monkeypatch.undo()
    w.deleteLater()
