"""Organização r42: nucleo/projeto.py estava com 394 linhas — a execução de uma malha num motor (OpenSees, interno,
PyNite, Code_Aster) foi para nucleo/projeto_motores.executar; Projeto._executar continua (os testes de cache o
contam) e só a chama. MOTORES, ANALISES e motores_instalados ficam em nucleo/projeto (importados de lá e trocados
nos testes). Mesmo resultado: 1ª ordem, flambagem e o erro da inelástica do interno."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import projeto as P
from nucleo import projeto_motores as PM

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVOS = ("nucleo/projeto.py", "nucleo/projeto_motores.py", "nucleo/normas/asd89.py",
            "nucleo/normas/kl_global_lote.py", "interface/janela/cache_figuras.py", "interface/janela/imagens_figura.py")


def test_tamanho_e_linhas_curtas():
    for a in ARQUIVOS:
        linhas = (RAIZ / a).read_text(encoding="utf-8").splitlines()
        assert len(linhas) <= 380, (a, len(linhas))
        assert not [i for i, li in enumerate(linhas, 1) if len(li) > 120], a


def test_nomes_continuam_em_projeto():
    for nome in ("ANALISES", "ANALISES_MOTOR", "MOTORES", "motor_disponivel", "motores_instalados",
                 "opensees_disponivel", "definir_opensees", "Rodada", "Projeto", "avisos_solver"):
        assert hasattr(P, nome), nome
    assert P.executar_motor is PM.executar


def _proj(tmp_path):
    m = M.novo_modelo()
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W250X32.7")
    M.definir_apoio(m, a, (True,) * 6)
    return P.Projeto.abrir(M.escrever_s2k(m, tmp_path / "v.$2k"), tmp_path / "t")


def test_executar_pelo_projeto_igual(tmp_path):
    pj = _proj(tmp_path)
    c = pj.combos[0]
    mod = pj.malha(c)[0]
    for an in ("1a", "flamb"):
        a = pj._executar(mod, c, an, "interno")
        b = PM.executar(pj, mod, c, an, "interno")
        assert a[1:] == b[1:]
        for x, y in zip(a[0], b[0]):
            for k in ("desloc", "fator_carga"):
                vx, vy = getattr(x, k, None), getattr(y, k, None)
                assert (vx is None and vy is None) or np.array_equal(np.asarray(vx), np.asarray(vy)), (an, k)
    with pytest.raises(ValueError, match="solver interno"):
        pj._executar(mod, c, "inel2", "interno")
