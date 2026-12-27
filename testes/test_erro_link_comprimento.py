"""Erros-26: link COM comprimento e rigidez finita — antes barra rígida (aviso "rigidez finita tratada como rígida").
Agora (nucleo/links_comprimento) é a matriz do link de dois nós do SAP2000: deformações internas com a mola de
cortante a dj da ponta J (0 sem dado, como o SAP2000 grava: DJ = 0), K = Σ k·bᵀb, fixo por penalidade; na
flambagem, a treliça da corda (P/L)(I − e1·e1ᵀ) (nucleo/links_pdelta). × SAP2000 26 (links criados pela OAPI):
reações, deslocamentos e esforços iguais; λ1 e λ3 iguais. λ2 (link com U1 FIXO): o SAP2000 tira o P-Δ do link
(16,1316) mas o põe com U1 de 2e8 N/mm (16,0319) — o programa dá 16,0319 também no fixo (decisão física).
Modelo testes/bateria_sap_erros26.link_comprimento; valores em erros26_sap.json."""
import json
import tempfile
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas

_D = json.loads(Path(__file__).with_name("erros26_sap.json").read_text(encoding="utf-8"))
SAP, SAP_2E8 = _D["link_comprimento"], _D["link_comprimento_u1_2e8"]


def _s2k(pasta, u1=None):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros26 import link_comprimento
    return escrever_s2k(link_comprimento(True, u1), Path(pasta) / "m.$2k", limpo=True)


def test_link_comprimento_igual_ao_sap():
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        of = resultados_of(_s2k(t), t, so=["C1"])
    of = {k: {n.split("|")[-1]: v for n, v in of[k].items()} for k in ("reacoes", "desloc", "pontas")}
    d = diferencas(of, SAP)
    assert d and max(v for v, _ in d.values()) < 1e-3, d       # SAP2000 com 6 casas nas rotações


def _lam(pasta, u1=None):
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(_s2k(pasta, u1), Path(pasta) / "p")
    return [float(x) for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3]


def test_flambagem_link_comprimento(tmp_path):
    lam = _lam(tmp_path)
    assert [lam[0], lam[2]] == pytest.approx([SAP["lambda_sap"][0], SAP["lambda_sap"][2]], rel=1e-5)
    assert lam[1] == pytest.approx(SAP_2E8["lambda_sap"][1], rel=1e-5)      # fixo = limite da mola rígida
    assert lam[1] < SAP["lambda_sap"][1] * 0.995                            # o SAP2000 sem o termo no fixo


def test_u1_de_mola_rigida_igual_ao_sap(tmp_path):
    assert _lam(tmp_path, 2.0e8) == pytest.approx(SAP_2E8["lambda_sap"][:3], rel=1e-5)


def test_sem_aviso_de_rigido_e_dj_lido(tmp_path):
    from nucleo.sap.leitura import ler_sap
    from nucleo.sap.mastan import montar_mastan
    m = ler_sap(_s2k(tmp_path))
    _, mapa = montar_mastan(m, "C1")
    assert not any("tratada como rígida" in a or "não é representada" in a for a in mapa["avisos"]), mapa["avisos"]
    (tmp_path / "b").mkdir()
    p = Path(_s2k(tmp_path / "b"))
    txt = p.read_text(encoding="utf-8").replace("TransKE=4000   TransCE=0", "TransKE=4000   TransCE=0   DJ=100", 1)
    p.write_text(txt, encoding="utf-8")
    assert any(pr.get("dj") == (100.0, 0.0) for pr in ler_sap(str(p)).props_link.values())


def test_matriz_rigida_no_corpo_rigido():
    """Movimento de corpo rígido (translação + giro pequeno em torno de I) não deforma o link."""
    import numpy as np
    from nucleo.links_comprimento import linhas
    L = 300.0
    th = np.array([1e-3, 2e-3, -1.5e-3])
    u_i, u_j = np.zeros(3), np.cross(th, [L, 0.0, 0.0])
    d = np.r_[u_i, th, u_j, th]
    assert np.allclose(linhas(L) @ d, 0.0, atol=1e-12)
