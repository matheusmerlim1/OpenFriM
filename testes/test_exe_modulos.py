"""Executável (PyInstaller): todo módulo do programa tem de entrar. Erro de 16/dez: a 0.4.7 abria com
"No module named 'interface.busca_perfil'" — o módulo só era carregado por __import__("..."), que o PyInstaller
não enxerga."""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def test_gerar_exe_coleta_todos_os_modulos_do_programa():
    s = (RAIZ / "ferramentas" / "gerar_exe.py").read_text(encoding="utf-8")
    for pacote in ("interface", "nucleo"):
        assert re.search(rf'"--collect-submodules",\s*"{pacote}"', s), pacote


def test_modulos_carregados_por_texto_existem():
    """Todo __import__("interface.x"/"nucleo.x") aponta para um arquivo que existe (nome errado = erro só no exe)."""
    for arq in list((RAIZ / "interface").rglob("*.py")) + list((RAIZ / "nucleo").rglob("*.py")):
        for mod in re.findall(r'__import__\(\s*"((?:interface|nucleo)\.[\w.]+)"', arq.read_text(encoding="utf-8")):
            caminho = RAIZ.joinpath(*mod.split("."))
            assert caminho.with_suffix(".py").exists() or (caminho / "__init__.py").exists(), f"{arq.name}: {mod}"
