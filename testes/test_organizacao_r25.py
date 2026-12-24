"""Organização r25: arquivos perto das 400 linhas divididos com os mesmos nomes importáveis (nucleo/solver_lote →
solver_lote_plano; nucleo/chumbadores → chumbadores_saida; nucleo/sw_com → sw_malha e sw_membro) e a cópia igual
(AST) solver_montagem._plano unida a solver_lote_plano.plano."""
import ast
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _linhas(m) -> int:
    return len(Path(m.__file__).read_text(encoding="utf-8").splitlines())


def test_solver_lote_plano_dividido_e_plano_unido():
    from nucleo import solver_lote as SL
    from nucleo import solver_lote_plano as SP
    from nucleo import solver_montagem as SM
    for n in ("pode", "plano", "plano_geometrico", "carga_fora_do_plano"):
        assert getattr(SL, n) is getattr(SP, n), n
    assert SM._plano is SP.plano
    arv = ast.parse((RAIZ / "nucleo" / "solver_montagem.py").read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.FunctionDef) and n.name == "_plano" for n in ast.walk(arv))
    for m in (SL, SP, SM):
        assert _linhas(m) <= 400


def test_chumbadores_saida_dividido():
    from nucleo import chumbadores as C
    from nucleo import chumbadores_saida as CS
    for n in ("CHAVES", "NOMES", "COLUNAS", "resumo", "tabela", "linhas_log", "rotulo_vista", "_lig_vista"):
        assert getattr(C, n) is getattr(CS, n), n
    assert len(C.COLUNAS) == 6 + len(C.CHAVES) + 3
    for m in (C, CS):
        assert _linhas(m) <= 400


def test_chumbadores_saida_importada_primeiro():
    """A saída não importa o módulo principal no topo: importá-la antes dele não cai em importação circular."""
    r = subprocess.run([sys.executable, "-c", "import nucleo.chumbadores_saida as S; import nucleo.chumbadores as C; "
                        "assert C.tabela is S.tabela"], cwd=RAIZ, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_sw_com_dividido():
    from nucleo import sw_com, sw_malha, sw_membro
    for n in ("_membro", "segmentos_perfil", "linhas_do_segmento", "_esboco_para_modelo", "_ponto", "PASSO_ARCO"):
        assert getattr(sw_com, n) is getattr(sw_membro, n), n
    assert sw_com.triangulos is sw_malha.triangulos
    for m in (sw_com, sw_malha, sw_membro):
        assert _linhas(m) <= 400
