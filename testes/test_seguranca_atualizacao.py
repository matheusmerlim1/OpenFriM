"""Atualização assinada no programa (nucleo/atualizacao.conferir_release, interface/atualizacao_ui) e conferência
do manifesto ao abrir (interface/integridade_ui). Par de chaves TEMPORÁRIO."""
import base64
import io
import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("cryptography")
from cryptography.hazmat.primitives import serialization as S  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from nucleo import atualizacao as A  # noqa: E402
from nucleo.seguranca import chave_publica as CP  # noqa: E402
from nucleo.seguranca import integridade as INT  # noqa: E402
from nucleo.seguranca import release as REL  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def chave(monkeypatch):
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)
    monkeypatch.setattr(CP, "CHAVE_PUBLICA", base64.b64encode(pub).decode())
    return k


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _sig(k, nome=A.PACOTE, sha="ab" * 32):
    return REL.montar(nome, sha, k.sign(REL.mensagem(nome, sha))).encode()


def test_conferir_release(chave):
    pedidos = []

    def abrir(req, timeout):
        pedidos.append(req.full_url)
        return _Resp(_sig(chave))
    assert A.conferir_release(abrir) is None and pedidos == [A.URL_SIG] and A.URL_SIG.startswith("https://")
    assert "não confere" in A.conferir_release(lambda r, timeout: _Resp(_sig(Ed25519PrivateKey.generate())))
    assert "outro arquivo" in A.conferir_release(lambda r, timeout: _Resp(_sig(chave, "outro.zip")))
    assert "malformada" in A.conferir_release(lambda r, timeout: _Resp(b"<html>404</html>"))

    def sem_rede(req, timeout):
        raise OSError("sem rede")
    assert "sem acesso" in A.conferir_release(sem_rede)


def test_sem_chave_publica_recusa(monkeypatch):
    monkeypatch.setattr(CP, "CHAVE_PUBLICA", "")
    assert "não configurada" in A.conferir_release(lambda r, timeout: _Resp(b"x"))


def test_dialogo_nao_chama_o_instalador_sem_assinatura(app, monkeypatch):
    from interface.atualizacao_ui import DialogoAtualizacao
    chamou = []
    monkeypatch.setattr(A, "instalado_pelo_instalador", lambda raiz=None: True)
    monkeypatch.setattr(A, "chamar_instalador", lambda: chamou.append(1) or True)
    d = DialogoAtualizacao(None, A.Resultado("a", "b", [A.Alteracao("b", "x")]), clone=False)
    d.atualizar(conferir=lambda: "a assinatura do pacote não confere com a chave do OpenFriM")
    assert not chamou and "Atualização recusada" in d.log.toPlainText() and "Nada foi instalado" in d.log.toPlainText()
    d.atualizar(conferir=lambda: None)
    assert chamou == [1]
    d.close()


def test_aviso_de_arquivo_alterado_ao_abrir(app, tmp_path, chave):
    from interface import integridade_ui
    p = tmp_path / "OpenFriM"
    p.mkdir()
    (p / "OpenFriM.exe").write_bytes(b"exe")
    INT.gravar_manifesto(p)
    sha = REL.sha256_arquivo(p / "manifesto.json")
    (p / "manifesto.json.sig").write_bytes(_sig(chave, "manifesto.json", sha))
    (p / "OpenFriM.exe").write_bytes(b"trocado")

    class J(QtWidgets.QWidget):
        linhas = []

        def log(self, t):
            self.linhas.append(t)
    j = J()
    assert integridade_ui.instalar(j, raiz=None) is None                  # fora do executável: nada
    integridade_ui.instalar(j, raiz=p, mostrar_caixa=False)
    for _ in range(200):
        app.processEvents()
        if j.linhas:
            break
        time.sleep(0.01)
    assert j.linhas and "OpenFriM.exe: alterado" in j.linhas[0]
    (p / "OpenFriM.exe").write_bytes(b"exe")                              # íntegro: nenhum aviso
    j.linhas.clear()
    integridade_ui.instalar(j, raiz=p, mostrar_caixa=False)
    for _ in range(30):
        app.processEvents()
        time.sleep(0.01)
    assert not j.linhas
    assert INT.principal(p) == 0
    j.deleteLater()
