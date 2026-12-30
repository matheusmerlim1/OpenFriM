"""Rodada 52 de tempo/organização: arquivos de 365–370 linhas divididos. Cada função/método movido é o MESMO texto do
arquivo de antes da divisão (tirado do git, commit 9e2fe58), os nomes continuam importáveis do módulo de antes como os
mesmos objetos e o comportamento é o mesmo (o módulo de antes é carregado do git e comparado)."""
import ast
import inspect
import subprocess
import sys
import types
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
ANTES = "9e2fe58"                       # último commit com os arquivos inteiros


def _antes(caminho: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "show", f"{ANTES}:{caminho}"],
                              capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("sem o git/histórico para o arquivo de antes")


def _modulo_antes(caminho: str, nome: str):
    """O módulo de antes, executado de novo a partir do texto do git (sem registrar no lugar do atual)."""
    m = types.ModuleType(nome + "_antes_r52")
    m.__file__ = str(RAIZ / caminho)
    sys.modules[m.__name__] = m
    try:
        exec(compile(_antes(caminho), m.__file__, "exec"), m.__dict__)
    finally:
        sys.modules.pop(m.__name__, None)
    return m


def _fonte(obj) -> str:
    return inspect.getsource(obj).replace("\r\n", "\n").rstrip()


def _nomes_def(txt: str, classe: str | None = None) -> set[str]:
    """Nomes de nível de módulo (ou métodos da classe) definidos no texto."""
    arv = ast.parse(txt)
    corpo = arv.body
    if classe:
        corpo = next(n for n in arv.body if isinstance(n, ast.ClassDef) and n.name == classe).body
    nomes = set()
    for n in corpo:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            nomes.add(n.name)
        elif isinstance(n, ast.Assign):
            nomes |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return nomes


# ---------------------------------------------------------------- chumbador_esquema (370) → + chumbador_esquema_base
CH = "interface/chumbador_esquema.py"
CH_BASE = ("_medir_padrao", "_n", "diametro", "_Vista", "_Esquema")


@pytest.mark.parametrize("nome", CH_BASE)
def test_chumbador_base_mesmo_texto(nome):
    from interface import chumbador_esquema_base as B
    assert _fonte(getattr(B, nome)) in _antes(CH), nome


def test_chumbador_reexporta_e_nada_some():
    from interface import chumbador_esquema as ES, chumbador_esquema_base as B
    for nome in CH_BASE:
        assert getattr(ES, nome) is getattr(B, nome), nome
    for nome in _nomes_def(_antes(CH)):
        assert hasattr(ES, nome), nome
    from interface import sapata_esquema as SA                     # usa _Esquema, _Vista e _n de chumbador_esquema
    assert SA._Esquema is B._Esquema and SA._Vista is B._Vista and SA._n is B._n


def test_chumbador_mesmo_desenho():
    from interface import chumbador_esquema as ES
    from nucleo import chumbadores_dados as D
    velho = _modulo_antes(CH, "chumbador_esquema")
    casos = ({}, {"borda": 150, "ha": 300, "graute": True, "linhas": 3, "tipo": "pre"},
             {"borda": 5000, "ha": 9000, "sx": 600, "sy": 80, "colunas": 4}, {"linhas": 1, "colunas": 3, "sx": 150},
             {"ligacao": "ressalto", "tipo": "pre", "laje": 150, "n": 6},
             {"ligacao": "ressalto", "tipo": "pre", "laje": 0, "bx": 600, "by": 400},
             {"material": "CA-50", "d": "V16", "ponta": "gancho", "tipo": "pre", "borda": 300})
    for kw in casos:
        v = dict(D.PADRAO, **kw)
        for W, H, medir in ((400, 380, None), (260, 500, lambda t: (6.5 * len(t), 12.0))):
            assert ES.esquema(v, W, H, medir) == velho.esquema(v, W, H, medir), kw
        assert ES.diametro(v) == velho.diametro(v)


def _metodos_movidos(caminho: str, classe_antes: str, nova, mudados=frozenset()) -> tuple[set, set]:
    """Os métodos da classe nova são o mesmo texto da classe de antes e nada da classe de antes sumiu (`mudados`:
    os que uma rodada posterior mudou de propósito)."""
    txt = _antes(caminho)
    proprios = [n for n, v in vars(nova).items() if inspect.isfunction(v)]
    assert proprios
    for nome in proprios:
        assert nome in mudados or _fonte(getattr(nova, nome)) in txt, nome
    return set(proprios), _nomes_def(txt, classe_antes)


# ---------------------------------------------------------------- janela/arquivo (368) → + janela/arquivo_exportar
def test_arquivo_exportar_mesmo_texto_e_mesma_resolucao():
    from interface.app import Janela
    from interface.janela import arquivo as A, arquivo_exportar as AE
    movidos, antes = _metodos_movidos("interface/janela/arquivo.py", "ArquivoMixin", AE.ExportarMixin)
    assert movidos == {"exportar_sap", "exportar_sw", "_sw_gravado"}
    for nome in antes:
        assert hasattr(A.ArquivoMixin, nome), nome
    for nome in movidos:                               # nenhum outro mixin da Janela passa à frente
        assert getattr(Janela, nome) is getattr(AE.ExportarMixin, nome), nome
        assert nome not in vars(A.ArquivoMixin)
    assert A.FILTROS_SALVAR == _modulo_constante("interface/janela/arquivo.py", "FILTROS_SALVAR")


def _modulo_constante(caminho: str, nome: str):
    for n in ast.parse(_antes(caminho)).body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == nome for t in n.targets):
            return ast.literal_eval(n.value)
    raise KeyError(nome)


# ---------------------------------------------------------------- esboco/paineis (368) → + esboco/paineis_util
PA_UTIL = ("_cabecalho", "confirmar_campos", "botao_recarregar", "acender_recarregar", "_spin", "_grupo", "combo",
           "estreitar", "rolagem")


def test_paineis_util_mesmo_texto_e_reexportado():
    from interface.esboco import paineis as P, paineis_util as U
    txt = _antes("interface/esboco/paineis.py")
    for nome in PA_UTIL:
        assert _fonte(getattr(U, nome)) in txt, nome
        assert getattr(P, nome) is getattr(U, nome), nome
    for nome in ("DICA_RECARREGAR", "ESTILO_RECARREGAR"):
        assert getattr(P, nome) == getattr(U, nome) == _modulo_constante("interface/esboco/paineis.py", nome)
    for nome in _nomes_def(txt):
        assert hasattr(P, nome), nome
    for cls in ("PainelEsboco", "PainelEscolherPlano"):           # as classes ficaram e são o mesmo texto
        assert _fonte(getattr(P, cls)) in txt, cls


# ---------------------------------------------------------------- esboco/acoes_grupos (367) → + acoes_grupos_canto
def test_acoes_grupos_canto_mesmo_texto_e_mesma_resolucao():
    from interface.esboco import acoes_grupos as AG, acoes_grupos_canto as AC
    from interface.esboco.controle import ControleEsboco
    movidos, antes = _metodos_movidos("interface/esboco/acoes_grupos.py", "AcoesGruposMixin",
                                      AC.AcoesCantoMembroMixin)
    assert movidos == {"_de_linha", "bolinhas_membro", "valores_canto_membro", "clique_bolinha_membro",
                       "abrir_canto_membro", "_popup_membro", "_pc_membro_mudou", "_pc_membro_ok",
                       "_pc_membro_cancelar", "_fechar_popup_membro"}
    for nome in antes:
        assert hasattr(AG.AcoesGruposMixin, nome), nome
    for nome in movidos:                               # nenhum outro mixin do ControleEsboco passa à frente
        assert getattr(ControleEsboco, nome) is getattr(AC.AcoesCantoMembroMixin, nome), nome
    for nome in ("COR_OUTROS", "COR_DESTAQUE", "COR_BOLA", "COR_BOLA_OK", "COR_BOLA_ATIVA"):
        assert hasattr(AG, nome)


# ---------------------------------------------------------------- otimizada_ui (365) → + otimizada_execucao
def test_otimizada_execucao_mesmo_texto_e_mesma_resolucao():
    from interface import otimizada_execucao as OE, otimizada_ui as OU
    # otimizada r1 (29/dez): rodar/_mostrar/gerar_relatorio levam a ordem da faixa aos gráficos e ao relatório;
    # aplicar foi para interface/otimizada_adotar (AdotarMixin, botão "Adotar V3 no modelo…")
    r1 = {"rodar", "_mostrar", "gerar_relatorio"}
    movidos, antes = _metodos_movidos("interface/otimizada_ui.py", "DialogoOtimizada", OE.ExecucaoOtimizadaMixin, r1)
    assert movidos == {"rodar", "cancelar", "_progresso", "_variante", "_terminou", "_falhou", "_fim_thread",
                       "_mostrar", "gerar_relatorio"}
    for nome in antes:
        assert hasattr(OU.DialogoOtimizada, nome), nome
    for nome in movidos:                               # o QDialog não passa à frente do mixin
        assert getattr(OU.DialogoOtimizada, nome) is getattr(OE.ExecucaoOtimizadaMixin, nome), nome
    from interface.otimizada_adotar import AdotarMixin
    assert OU.DialogoOtimizada.aplicar is AdotarMixin.aplicar
    assert OU._foto is OE._foto and _fonte(OE._foto) in _antes("interface/otimizada_ui.py")
    assert OU.DialogoOtimizada.closeEvent.__qualname__ == "DialogoOtimizada.closeEvent"
