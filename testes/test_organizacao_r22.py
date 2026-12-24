"""Organização r22: arquivos perto das 400 linhas divididos com os mesmos nomes importáveis dos módulos antigos
(interface/icones_extra → icones_resultados)."""
import ast
from pathlib import Path

import pytest
from PySide6 import QtWidgets

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _linhas(m) -> int:
    return len(Path(m.__file__).read_text(encoding="utf-8").splitlines())


def _nomes_dos_ramos(arq: str) -> list[str]:
    """Nomes dos ramos `nome == "x"` / `nome in (...)` da cadeia if/elif da função de ícones do arquivo."""
    f = next(n for n in ast.parse((RAIZ / arq).read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef))
    no = next(n for n in f.body if isinstance(n, ast.If))
    out = []
    while isinstance(no, ast.If):
        c = no.test.comparators[0]
        out += [c.value] if isinstance(c, ast.Constant) else [e.value for e in c.elts]
        no = no.orelse[0] if len(no.orelse) == 1 else None
    return out


def _imagem(nome):
    from interface.icones import icone
    return icone(nome).pixmap(32, 32).toImage()


def test_icones_extra_dividido(app):
    """interface/icones_extra.py (386 linhas): os ícones de análise/resultados/vistas em interface/icones_resultados
    (_icone_resultados, chamado no fim do _icone_extra); cada nome desenha algo e nenhum nome se repete."""
    from interface import icones_extra as IE
    from interface import icones_resultados as IR
    res = _nomes_dos_ramos("interface/icones_resultados.py")
    ext = _nomes_dos_ramos("interface/icones_extra.py")
    assert len(res) == len(set(res)) and len(ext) == len(set(ext)) and not set(res) & set(ext)
    vazio = _imagem("__nenhum__")
    for nome in res:
        assert _imagem(nome) != vazio, nome
    assert IE._icone_resultados is IR._icone_resultados
    for m in (IE, IR):
        assert _linhas(m) <= 400


def test_dividir_a_tela_com_o_proprio_icone(app):
    """O "dividir" aparecia duas vezes no _icone_extra: o 2º (duas vistas lado a lado, do Dividir a tela) nunca era
    desenhado e o botão mostrava o da linha partida do esboço. Agora é "dividir_tela"."""
    assert _imagem("dividir_tela") != _imagem("dividir")
    assert 'c("dividir_tela", "Dividir a tela"' in (RAIZ / "interface/janela/ribbon.py").read_text(encoding="utf-8")


def test_dica_campo_anim_dividido():
    """interface/dica_campo_anim.py (385 linhas): cores, cota, treliça plana, seção e número em
    interface/dica_campo_anim_base; os mesmos objetos importáveis de interface.dica_campo_anim."""
    from interface import dica_campo_anim as DA
    from interface import dica_campo_anim_base as DB
    for n in ("AZUL", "COTA", "ESBOCO", "CINZA", "FUNDO", "_p", "_cota", "_trelica", "_secao", "_num"):
        assert getattr(DA, n) is getattr(DB, n), n
    for m in (DA, DB):
        assert _linhas(m) <= 400
