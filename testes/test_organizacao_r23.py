"""Organização r23: arquivos perto das 400 linhas divididos com os mesmos nomes importáveis dos módulos antigos
(nucleo/abracadeiras → abracadeiras_saida; interface/perfil_esboco_ui → perfil_esboco_pintura) e a cópia igual
_valores_mao/_valores_pv unida em conf_trelica.valores_inteiros."""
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


def test_abracadeiras_dividido():
    """nucleo/abracadeiras.py (365 linhas): destaque, textos, resumo, tabela e tabela do .$2k em abracadeiras_saida;
    os mesmos objetos importáveis de nucleo.abracadeiras; a saída lê TIPOS na hora (importar a saída primeiro vale)."""
    from nucleo import abracadeiras_saida as AS
    from nucleo import abracadeiras as AB
    for n in ("mais_carregada", "texto_abracadeira", "resumo", "_num_ou_traco", "tabela", "TABELA_EXC", "linhas_s2k",
              "ler_s2k"):
        assert getattr(AB, n) is getattr(AS, n), n
    for m in (AB, AS):
        assert _linhas(m) <= 400
    x = {"no": 7, "tipo": "RA", "papel2": "travessa", "feature": "andaime", "combo": "C1", "razao": 0.5,
         "governa": "Fs1", "aviso": "", "Ed": {"Fs1": 1.0, "Fs2": 2.0, "Fp": 0.5, "MB": 0.0, "MT": 0.0},
         "Rd": {"Fs": 8.0, "Fp": None}, "razoes": {"Fp": 0.1}, "info": None}
    res = {"abracadeiras": [x], "norma": AB.NORMA, "classe": "B", "gama_f": 1.5, "gama_m": 1.1, "giro": True}
    assert AB.TIPOS["RA"] in AB.texto_abracadeira(x) and "1 abraçadeira(s)" in AB.resumo(res)
    nome, cols, lin = AB.tabela(res)
    assert len(cols) == len(lin[0]) and lin[0][9] == "-" and lin[0][11] == 0.5
    assert AB.ler_s2k([{"Frame": "3", "X": "1,5", "Y": 0, "Z": 2}], int) == {3: [1.5, 0.0, 2.0]}


def test_perfil_esboco_ui_dividido(app):
    """interface/perfil_esboco_ui.py (369 linhas): a pintura (grade, regiões, traços, cotas, prévia) no mixin
    PinturaEsbocoMixin, base da EsbocoPerfil; as cores importáveis dos dois; o widget ainda pinta."""
    from interface import perfil_esboco_pintura as PP
    from interface import perfil_esboco_ui as PU
    assert issubclass(PU.EsbocoPerfil, PP.PinturaEsbocoMixin)
    assert PU.EsbocoPerfil.paintEvent is PP.PinturaEsbocoMixin.paintEvent
    for n in ("COR_ENT", "COR_SEL", "COR_COTA", "COR_SOLTA", "COR_REG"):
        assert getattr(PU, n) is getattr(PP, n), n
    for m in (PU, PP):
        assert _linhas(m) <= 400
    w = PU.EsbocoPerfil()
    try:
        w.resize(200, 150)
        assert not w.grab().isNull()
    finally:
        w.deleteLater()


class _Painel:
    def valores(self):
        return {"a": 2.0, "b": "3", "c": 1.5}


def test_valores_inteiros_unido():
    """_valores_mao (mão francesa) e _valores_pv (pega viga) eram a mesma função (AST): agora as duas chamam
    conf_trelica.valores_inteiros com os INTEIROS do seu módulo."""
    from interface.esboco import acoes_mao as AM
    from interface.esboco import acoes_pegaviga as AP
    from interface.esboco.conf_trelica import valores_inteiros
    assert valores_inteiros(_Painel(), ("a", "b")) == {"a": 2, "b": 3, "c": 1.5}
    for mod, nome in ((AM, "_valores_mao"), (AP, "_valores_pv")):
        cls = next(c for c in vars(mod).values() if isinstance(c, type) and nome in vars(c))
        fn = ast.parse((RAIZ / mod.__file__).read_text(encoding="utf-8"))
        corpo = next(n for n in ast.walk(fn) if isinstance(n, ast.FunctionDef) and n.name == nome)
        assert "valores_inteiros" in ast.unparse(corpo)
        falso = type("F", (), {"pfs": _Painel()})()
        orig = mod.INTEIROS
        try:
            mod.INTEIROS = ("a",)
            assert getattr(cls, nome)(falso) == {"a": 2, "b": "3", "c": 1.5}
        finally:
            mod.INTEIROS = orig
