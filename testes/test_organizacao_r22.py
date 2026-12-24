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


def test_acoes_trelica_dividido():
    """interface/esboco/acoes_trelica.py (374 linhas): os campos do PropertyManager (CONF_TRELICA, TIPOS, FORMAS,
    _DICA_PERFIL, _perfis…) em interface/esboco/conf_trelica; os mesmos objetos importáveis de acoes_trelica e o CONF
    das ferramentas de soldagem com eles."""
    from interface.esboco import acoes_trelica as AT
    from interface.esboco import conf_trelica as CT
    from interface.esboco.acoes_soldagem import CONF
    for n in ("_MM", "_SIM_NAO", "FORMAS", "_EXC", "_DICA_PERFIL", "_perfis", "CONF_TRELICA", "TIPOS"):
        assert getattr(AT, n) is getattr(CT, n), n
    for k, v in CT.CONF_TRELICA.items():
        assert CONF[k] is v, k
    for m in (AT, CT):
        assert _linhas(m) <= 400


def test_esboco_dialogos_dividido():
    """interface/esboco_dialogos.py (376 linhas): a caixa Modificar da cota em interface/esboco/dialogo_modificar; os
    mesmos objetos importáveis de esboco_dialogos (também os de dialogos_relacoes, sem import sem uso)."""
    from interface import esboco_dialogos as ED
    from interface.esboco import dialogo_modificar as DM
    from interface.esboco import dialogos_relacoes as DR
    from nucleo import esboco_rel
    assert ED.DialogoModificar is DM.DialogoModificar and ED.ESTILO_MODIFICAR is DM.ESTILO_MODIFICAR
    for n in ("COR_ESTADO", "DialogoCotaSel", "DialogoDeslocar", "DialogoPadraoCircular", "DialogoPadraoLinear",
              "PainelRelacoes", "_botoes", "_sp", "botoes_relacao"):
        assert getattr(ED, n) is getattr(DR, n), n
    assert ED.R is esboco_rel
    for m in (ED, DM):
        assert _linhas(m) <= 400


def test_carga_clique_dividido():
    """nucleo/carga_clique.py (383 linhas): conferência do que foi digitado (avisos_parametros) e prévia das setas
    (previa, _seta) em nucleo/carga_clique_previa; os mesmos objetos em nucleo.carga_clique; qualquer um dos dois
    pode ser importado primeiro (processo novo)."""
    import subprocess
    import sys
    from nucleo import carga_clique as CC
    from nucleo import carga_clique_previa as PV
    for n in ("avisos_parametros", "_seta", "previa"):
        assert getattr(CC, n) is getattr(PV, n), n
    for m in (CC, PV):
        assert _linhas(m) <= 400
    for ordem in ("carga_clique_previa, carga_clique", "carga_clique, carga_clique_previa"):
        r = subprocess.run([sys.executable, "-c", f"from nucleo import {ordem}; "
                            "from nucleo.carga_clique_previa import previa; import nucleo.carga_clique as C; "
                            "assert C.previa is previa"], cwd=RAIZ, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


def test_arvore_estudo_dividida():
    """interface/estudo_pm/arvore.py (385 linhas): o menu do botão direito em interface/estudo_pm/arvore_menu
    (MenuArvoreMixin, base da ArvoreEstudo); os mesmos métodos na árvore."""
    from interface.estudo_pm import arvore as AV
    from interface.estudo_pm import arvore_menu as AM
    for n in ("_menu", "montar_menu"):
        assert getattr(AV.ArvoreEstudo, n) is getattr(AM.MenuArvoreMixin, n), n
        assert n not in vars(AV.ArvoreEstudo), n
    for m in (AV, AM):
        assert _linhas(m) <= 400


def test_copias_unidas_r22():
    """Cópias iguais unidas (AST normalizado): duplo clique numa cota da lista de relações do painel de propriedades
    = o do PainelRelacoes."""
    from interface import esboco_dialogos as ED
    assert ED.PainelPropriedades._duplo is ED.PainelRelacoes._duplo
