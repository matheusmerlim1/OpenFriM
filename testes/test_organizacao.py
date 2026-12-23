"""Verificação da organização do código (pedido de 10/dez): arquivos pequenos (≤ 400 linhas), cada módulo com
docstring, todos os módulos importáveis (sem import circular), núcleo independente da interface gráfica e nenhum
nome indefinido (pyflakes)."""
import ast
import importlib
import os
import pkgutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
PASTAS = ("interface", "nucleo", "testes", "ferramentas")
LIMITE = 400


def _arquivos():
    for pasta in PASTAS:
        yield from (p for p in (RAIZ / pasta).rglob("*.py") if "__pycache__" not in p.parts)
    yield RAIZ / "opensees_interface.py"


def test_nenhum_arquivo_passa_de_400_linhas():
    grandes = {str(p.relative_to(RAIZ)): n for p in _arquivos()
               if (n := p.read_text(encoding="utf-8").count("\n")) > LIMITE}
    assert not grandes, f"arquivos com mais de {LIMITE} linhas: {grandes}"


def test_todo_modulo_do_programa_tem_docstring():
    sem = [str(p.relative_to(RAIZ)) for p in _arquivos() if p.parts[-2] in ("interface", "nucleo") or
           p.relative_to(RAIZ).parts[0] in ("interface", "nucleo")
           if ast.get_docstring(ast.parse(p.read_text(encoding="utf-8"))) is None]
    assert not sem, f"módulos sem docstring: {sem}"


def _modulos(pacote):
    mod = importlib.import_module(pacote)
    yield pacote
    for info in pkgutil.walk_packages(mod.__path__, pacote + "."):
        yield info.name


@pytest.mark.parametrize("pacote", ["nucleo", "interface"])
def test_todos_os_modulos_importam(pacote):
    """Importa cada módulo num processo limpo: pega import circular e import quebrado depois de mover código."""
    nomes = list(_modulos(pacote))
    script = ("import importlib, sys\n"
              "falhas = []\n"
              "for n in sys.argv[1:]:\n"
              "    try:\n"
              "        importlib.import_module(n)\n"
              "    except Exception as e:\n"
              "        falhas.append(f'{n}: {e!r}')\n"
              "print(chr(10).join(falhas))\n")
    r = subprocess.run([sys.executable, "-P", "-c", script, *nomes], cwd=RAIZ, capture_output=True, text=True,
                       env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(RAIZ)},
                       timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert not r.stdout.strip(), r.stdout


def test_nucleo_nao_depende_da_interface():
    """Arquitetura em camadas: o núcleo (modelo, análise, normas) não importa nada da interface gráfica."""
    ruins = []
    for p in (RAIZ / "nucleo").rglob("*.py"):
        for no in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            mods = [a.name for a in no.names] if isinstance(no, ast.Import) else \
                [no.module or ""] if isinstance(no, ast.ImportFrom) and not no.level else []
            if any(m.split(".")[0] in ("interface", "PySide6", "pyvistaqt") for m in mods):
                ruins.append(f"{p.relative_to(RAIZ)}:{no.lineno}")
    assert not ruins, f"núcleo importando interface/Qt: {ruins}"


def test_sem_import_dinamico_no_programa():
    """Rodada 7 de organização: nada de __import__("…") no programa (interface, núcleo) — import normal, que o
    leitor acha e o gerar_exe empacota."""
    ruins = []
    for pasta in ("interface", "nucleo"):
        for p in (RAIZ / pasta).rglob("*.py"):
            for no in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if isinstance(no, ast.Call) and isinstance(no.func, ast.Name) and no.func.id == "__import__":
                    ruins.append(f"{p.relative_to(RAIZ)}:{no.lineno}")
    assert not ruins, f"__import__ no programa: {ruins}"


def test_sem_nomes_indefinidos():
    pyflakes = pytest.importorskip("pyflakes.api")
    from pyflakes import messages as M
    from pyflakes.reporter import Reporter
    import io
    erros = []

    class Coleta(Reporter):
        def flake(self, msg):
            if isinstance(msg, (M.UndefinedName, M.UndefinedLocal, M.UndefinedExport)):
                erros.append(str(msg))
    rep = Coleta(io.StringIO(), io.StringIO())
    for p in _arquivos():
        pyflakes.check(p.read_text(encoding="utf-8"), str(p.relative_to(RAIZ)), rep)
    assert not erros, "\n".join(erros)


def test_saiba_mais_mostra_autor_e_github(app):
    from interface.app import Janela
    from interface.sobre_ui import AUTOR, GITHUB, texto_sobre
    assert AUTOR == "Matheus Pinheiro Raposo"
    assert GITHUB == "https://github.com/matheusmerlim1/OpenFriM"
    assert AUTOR in texto_sobre() and f'href="{GITHUB}"' in texto_sobre()
    j = Janela(fora_da_tela=True)
    try:
        j._montar_menu_config()
        assert "Saiba mais…" in [a.text() for a in j.menu_config.actions()]
        d = j.saiba_mais(exec_=False)
        assert d.texto.openExternalLinks()
        assert AUTOR in d.texto.toPlainText() and GITHUB in d.texto.toPlainText()
    finally:
        j.modificado = False
        j.close()


@pytest.fixture(scope="module")
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_imports_internos_de_nucleo_resolvem():
    """Todo "from nucleo.X import nome" aponta para um nome que existe (regressão 23/dez: _cobre saiu
    de membros.py na rodada 7 e origem_atualizar.py ainda o importava de lá)."""
    raiz = Path(__file__).resolve().parents[1]
    ruins = []
    for p in list((raiz / "nucleo").rglob("*.py")) + list((raiz / "interface").rglob("*.py")):
        arv = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(arv):
            if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("nucleo") and not n.level:
                try:
                    mod = importlib.import_module(n.module)
                except Exception:
                    continue
                for a in n.names:
                    if a.name != "*" and not hasattr(mod, a.name):
                        try:
                            importlib.import_module(f"{n.module}.{a.name}")
                        except Exception:
                            ruins.append(f"{p.relative_to(raiz)}: {n.module}.{a.name}")
    assert not ruins, ruins
