"""Rodada 54 de organização: interface/grafico_prop.py e interface/janela/desenho.py (363 linhas) divididos em mixins.
Cada método movido é o MESMO código do arquivo de antes (árvore sintática igual à do commit ac29720 — só uma linha
longa quebrada dentro dos parênteses), as classes de antes herdam os métodos do mixin novo (os mesmos objetos) e nada
da classe de antes sumiu."""
import ast
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "ac29720"


def _antes(caminho: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:{caminho}"],
                              capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


def _metodos(txt: str, classe: str) -> dict:
    for n in ast.parse(txt).body:
        if isinstance(n, ast.ClassDef) and n.name == classe:
            return {f.name: ast.dump(f) for f in n.body if isinstance(f, ast.FunctionDef)}
    raise AssertionError(classe)


CASOS = [("interface/grafico_prop.py", "PainelGrafico", "interface/grafico_prop_edicao.py",
          "PainelGraficoEdicaoMixin"),
         ("interface/janela/desenho.py", "DesenhoMixin", "interface/janela/desenho_resultado.py",
          "DesenhoResultadoMixin")]


@pytest.mark.parametrize("arq, classe, novo, mixin", CASOS)
def test_metodos_movidos_iguais_e_nada_sumiu(arq, classe, novo, mixin):
    antes = _metodos(_antes(arq), classe)
    fica = _metodos((RAIZ / arq).read_text(encoding="utf-8"), classe)
    foi = _metodos((RAIZ / novo).read_text(encoding="utf-8"), mixin)
    assert foi and not set(fica) & set(foi)
    assert set(fica) | set(foi) == set(antes)
    for nome, d in {**fica, **foi}.items():
        assert d == antes[nome], nome


def test_classes_herdam_os_mesmos_metodos():
    pytest.importorskip("PySide6")
    pytest.importorskip("pyvista")
    from interface import grafico_prop as GP
    from interface import grafico_prop_edicao as GE
    from interface.janela import desenho as D
    from interface.janela import desenho_modelo as DM
    from interface.janela import desenho_resultado as DR
    assert issubclass(GP.PainelGrafico, GE.PainelGraficoEdicaoMixin)
    for nome in ("_editou", "_habilitar", "aplicar_a_todos", "estilo_tela", "_compactar"):
        assert getattr(GP.PainelGrafico, nome) is getattr(GE.PainelGraficoEdicaoMixin, nome)
    assert issubclass(D.DesenhoMixin, DR.DesenhoResultadoMixin) and issubclass(D.DesenhoMixin, DM.DesenhoModeloMixin)
    assert D.DesenhoMixin._desenhar is DR.DesenhoResultadoMixin._desenhar
    assert "_desenhar_vista" in D.DesenhoMixin.__dict__


@pytest.mark.parametrize("arq", ["interface/grafico_prop.py", "interface/grafico_prop_edicao.py",
                                 "interface/janela/desenho.py", "interface/janela/desenho_resultado.py"])
def test_tamanho_e_docstring(arq):
    txt = (RAIZ / arq).read_text(encoding="utf-8")
    assert len(txt.splitlines()) <= 300 and max(len(x) for x in txt.splitlines()) <= 120
    assert ast.get_docstring(ast.parse(txt))
