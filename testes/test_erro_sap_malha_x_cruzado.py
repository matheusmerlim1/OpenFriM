"""Galpão dos usuários simulados (testes/usuarios/modelos/galpao.$2k) × SAP2000 26 com a malha automática de 500 mm
(erros-8, 25/dez): o SAP2000 mudava a própria estática com a malha (reações +2,5 %, λ1 5,32 × 2,82, diagonal 28 com
razão 0,398 × 0,157) e o OpenFriM ficava igual ao SAP2000 SEM malha.

Causa: as diagonais em X das paredes se cruzam no meio sem nó. Com MaxLength ≤ 1000 mm o SAP2000 divide cada
diagonal ao meio e os dois pontos gerados no mesmo lugar viram UM nó do modelo de análise — o X passa a ser ligado no
cruzamento (com 2000 mm não divide e não liga). É artefato da malha automática: o modelo desenhado (e o .$2k que o
programa grava, AutoMesh só nos nós, MaxLength = 0) tem o X solto, e assim o SAP2000 dá o mesmo que o OpenFriM
(test_usuario_sap.test_galpao_igual_ao_sap_sem_malha). A referência certa é a do SAP2000 sem malha de comprimento;
o OpenFriM não muda. Este teste prova a causa: com os 8 cruzamentos ligados por um nó no programa, os resultados
são os do SAP2000 com a malha de 500 mm."""
import itertools
from pathlib import Path

import numpy as np
import pytest

from testes.test_usuario_sap import AQUI, _dif_reacoes, _ref
from testes.usuarios.sap_comparar import resultados_of


def _cruzamentos(m) -> list:
    """[(barra a, barra b, ponto)] das barras que se cruzam fora das pontas sem nó."""
    out = []
    for a, b in itertools.combinations(list(m.barras), 2):
        a0, a1 = m.juntas[m.barras[a]["i"]], m.juntas[m.barras[a]["j"]]
        b0, b1 = m.juntas[m.barras[b]["i"]], m.juntas[m.barras[b]["j"]]
        M = np.column_stack([a1 - a0, b0 - b1])
        st, _, rk, _ = np.linalg.lstsq(M, b0 - a0, rcond=None)
        if rk < 2 or not all(1e-3 < t < 1 - 1e-3 for t in st):
            continue
        p = a0 + st[0] * (a1 - a0)
        if np.linalg.norm(p - (b0 + st[1] * (b1 - b0))) < 1e-3:
            out.append((a, b, p))
    return out


def test_x_ligado_no_cruzamento_e_o_sap2000_com_malha(tmp_path):
    from nucleo.edicao import nos_barras as NB
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    m = Projeto.abrir(str(AQUI / "modelos" / "galpao.$2k"), tmp_path / "a").sap
    cruz = _cruzamentos(m)
    assert len(cruz) == 8                                  # 8 X de diagonais, todos no meio
    for a, b, p in cruz:
        n = NB.adicionar_no(m, *p)
        NB.partir_barra(m, a, n)
        NB.partir_barra(m, b, n)
    of = resultados_of(escrever_s2k(m, Path(tmp_path) / "x.$2k"), tmp_path / "b")
    sap = _ref("galpao")                                   # SAP2000 com a malha de 500 mm
    assert _dif_reacoes(of, sap) < 2e-3
    assert of["lambda"][0] == pytest.approx(sap["lambda"][0], rel=2e-3)
    assert _dif_reacoes(of, _ref("galpao_sem_malha")) > 0.02     # o X solto (desenhado) é o outro


def test_exportacao_nao_pede_malha_de_comprimento(tmp_path):
    """O .$2k do programa não liga a malha por comprimento nas barras (MaxLength = 0): aberto no SAP2000 o X fica
    solto, como no programa."""
    txt = (AQUI / "modelos" / "galpao.$2k").read_text(encoding="utf-8", errors="replace")
    linhas = [ln for ln in txt.splitlines() if "AutoMesh=" in ln]
    assert linhas and all("MaxLength=0 " in ln + " " for ln in linhas)
