"""Rodada 47 de tempo — o PySide6 confere a fonte de cada módulo importado depois dele (inspect.getsource) e o
linecache guardava o arquivo inteiro: ~800 arquivos e ~41 MB de memória privada na janela vazia. A checagem continua
com a mesma resposta; a fonte sai do cache logo depois (interface/pyside_linecache)."""
import linecache
import os
import subprocess
import sys
import types

from interface import pyside_linecache as PL


def _modulo(tmp_path, nome, texto):
    arq = tmp_path / f"{nome}.py"
    arq.write_text(texto, encoding="utf-8")
    m = types.ModuleType(nome)
    m.__file__ = str(arq)
    return m


def test_mesma_resposta_e_fonte_fora_do_cache(tmp_path):
    assert PL.instalar() and PL.instalar()                       # idempotente
    F = sys.modules["shibokensupport.feature"]
    leve = F._mod_uses_pyside
    assert leve._openfrim_leve and not getattr(leve.original, "_openfrim_leve", False)
    usa = _modulo(tmp_path, "usa_qt", "from PySide6 import QtCore\nx = 1\n")
    nao = _modulo(tmp_path, "sem_qt", "x = 2\n")
    for m, esperado in ((usa, True), (nao, False)):
        assert leve(m) is esperado
        assert m.__file__ not in linecache.cache                 # a fonte não ficou guardada
        assert leve.original(m) is esperado                      # a original responde igual (e guardaria a fonte)
        assert m.__file__ in linecache.cache
        linecache.cache.pop(m.__file__)


def test_janela_importada_sem_fontes_no_cache():
    """Num processo novo: importar a janela inteira deixa só um punhado de arquivos no linecache (antes ~740)."""
    cod = ("import linecache, interface.app; "
           "print(len([k for k in linecache.cache if not k.startswith('<')]))")
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    amb = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=raiz)
    r = subprocess.run([sys.executable, "-P", "-c", cod], cwd=raiz, env=amb, capture_output=True, text=True,
                       timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    assert int(r.stdout.split()[-1]) < 50
