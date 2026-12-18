"""Aviso durante a cópia local da versão nova (nucleo/aviso_copia + nucleo/copia_local, 18/dez): ~543 MB copiados
da rede em ~20 s sem nenhum retorno visual. Janela Win32 nativa (ctypes, sem Qt), aberta só quando há cópia, com o
andamento em MB; qualquer falha → sem aviso e a cópia segue."""
import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from nucleo import aviso_copia as A
from nucleo import copia_local as C

RAIZ = Path(__file__).resolve().parents[1]


class _Aviso:
    """Aviso falso: registra textos e andamento."""
    abertos: list = []

    def __init__(self, texto):
        self.texto, self.passos = texto, []
        _Aviso.abertos.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def andamento(self, copiados, total):
        self.passos.append((copiados, total))


def _programa(pasta: Path) -> Path:
    (pasta / "_internal" / "sub").mkdir(parents=True)
    (pasta / "_internal" / "sub" / "x.pyd").write_bytes(b"p" * 3000)
    (pasta / "_internal" / "a.dll").write_bytes(b"d" * 5000)
    (pasta / "OpenFriM.exe").write_bytes(b"exe-1")
    (pasta / "versao.json").write_text(json.dumps({"commit": "abc123def456"}), encoding="utf-8")
    return pasta


def test_texto_do_andamento():
    assert A.texto_andamento("Copiando", 100 * 2 ** 20, 543 * 2 ** 20) == "Copiando\n100 de 543 MB (18 %)"
    assert A.texto_andamento("Copiando", 5 * 2 ** 20, 0) == "Copiando\n5 MB copiados"


def test_aviso_so_na_copia_e_com_andamento_ate_o_total(tmp_path):
    origem = _programa(tmp_path / "rede")
    _Aviso.abertos = []
    dest = C.preparar(origem, tmp_path / "local", aviso=_Aviso)
    assert dest and (dest / "_internal" / "a.dll").exists()
    (av,) = _Aviso.abertos
    assert av.texto == C.AVISO
    total = C.tamanho(origem)
    assert total == 3000 + 5000 + 5 + len((origem / "versao.json").read_bytes())
    assert av.passos and av.passos[-1] == (total, total)
    assert [p[0] for p in av.passos] == sorted(p[0] for p in av.passos)
    C.preparar(origem, tmp_path / "local", aviso=_Aviso)       # já copiada: sem aviso
    assert len(_Aviso.abertos) == 1


def test_lancar_com_print_nao_mostra_aviso(tmp_path, monkeypatch):
    monkeypatch.delenv(C.ORIGEM, raising=False)
    monkeypatch.setenv(C.VARIAVEL, "1")
    origem = _programa(tmp_path / "rede")
    _Aviso.abertos = []

    class _P:
        def wait(self):
            return 0
    cod = C.lancar(["x", "--print", "s.png"], exe=str(origem / "OpenFriM.exe"), frozen=True, base=tmp_path / "l",
                   abrir=lambda *a, **k: _P(), aviso=_Aviso)
    assert cod == 0 and not _Aviso.abertos


def test_falha_no_aviso_nao_impede_a_copia(tmp_path, monkeypatch):
    monkeypatch.setattr(A.Aviso, "_janela", lambda self: 1 / 0)
    with A.Aviso("x") as av:
        av.andamento(1, 2)
    assert av.hwnd is None
    monkeypatch.setenv(A.VARIAVEL, "0")
    assert not A.ativo()
    with A.Aviso("y") as av:
        assert av._th is None


@pytest.mark.skipif(sys.platform != "win32", reason="janela Win32")
def test_janela_nativa_aparece_mostra_andamento_e_fecha(monkeypatch):
    monkeypatch.delenv(A.VARIAVEL, raising=False)
    u32 = ctypes.windll.user32
    u32.IsWindow.argtypes = u32.IsWindowVisible.argtypes = [ctypes.c_void_p]
    with A.Aviso("Teste do aviso", intervalo=0.01) as av:
        h = av.hwnd
        assert h and u32.IsWindowVisible(h)
        av.andamento(10 * 2 ** 20, 100 * 2 ** 20)
        buf = ctypes.create_unicode_buffer(200)
        for _ in range(100):
            u32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
            u32.GetWindowTextW(h, buf, 200)
            if "10 de 100 MB" in buf.value:
                break
            time.sleep(0.01)
        assert "Teste do aviso" in buf.value and "10 de 100 MB (10 %)" in buf.value
    assert av.hwnd is None and not u32.IsWindow(h)


def test_aviso_so_usa_biblioteca_padrao():
    """Roda antes de carregar Qt/numpy da rede."""
    cod = ("import sys; sys.path.insert(0, %r); import nucleo.aviso_copia, nucleo.copia_local; "
           "print(sorted(m for m in ('numpy', 'PySide6', 'vtkmodules', 'interface') if m in sys.modules))" % str(RAIZ))
    out = subprocess.run([sys.executable, "-P", "-c", cod], capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "[]", out.stderr
