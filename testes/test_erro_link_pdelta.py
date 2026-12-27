"""Erros-26: P-Δ do link de comprimento nulo entre dois nós na flambagem (nucleo/links_pdelta). Antes o link de mola
não tinha rigidez geométrica: λ1 15,7592 × 15,2385 do SAP2000 26 (+3,4 %). Rodadas no SAP2000 26 (link criado pela
OAPI; testes/bateria_sap_erros26, valores em erros26_sap.json "link_pdelta") isolaram o termo: só com força axial
no link (U1) e deformação transversal possível — P na direção 1 girada pela rotação média dos nós, binário P·Δ
metade em cada nó. Com U1 de mola, λ dos 3 primeiros modos iguais ao SAP2000 (1e-5).

Divergência por decisão física (a da mola de ponta, erros-24): com U1 FIXO o SAP2000 26 tira o termo (λ igual ao
de antes), mas com U1 de 2e8 N/mm o mantém — o λ não tende ao do fixo (salto de ~3 %). O programa põe o termo
também no fixo (P da penalidade): o fixo é o limite da mola rígida."""
import json
from pathlib import Path

import pytest

from testes.bateria_sap_erros26 import VARIANTES, link_var

SAP = json.loads(Path(__file__).with_name("erros26_sap.json").read_text(encoding="utf-8"))["link_pdelta"]
COM_MOLA_U1 = ["k6_a30", "k6_a0", "trans_a30", "u13", "u12", "t_k1e3", "t_k1e6", "t_k1e8", "u1so", "rot_a30",
               "u2so"]


def _lam(nome, pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(link_var(*VARIANTES[nome]), Path(pasta) / "m.$2k", limpo=True),
                       Path(pasta) / "p")
    return [float(x) for x, _ in pj.rodar("C1", "flamb", "interno").modos]


@pytest.mark.parametrize("nome", COM_MOLA_U1)
def test_link_pdelta_igual_ao_sap(nome, tmp_path):
    assert _lam(nome, tmp_path)[:3] == pytest.approx(SAP[nome]["lambda_sap"][:3], rel=1e-5)


def test_sap_sem_parametros_de_pdelta_do_link():
    """O termo não vem dos parâmetros de P-Δ do link (PropLink.GetPDelta: todos 0 no SAP2000 26)."""
    assert all(v[1:] == [0.0] * 4 for r in SAP.values() for v in (r.get("pdelta_link") or {}).values())


def test_u1_fixo_e_o_limite_da_mola_rigida(tmp_path):
    """Coerência física: U1 fixo = U1 de 2e8 N/mm (SAP2000: 13,6038 com 2e8; sem dado do fixo no SAP2000, que daria
    o λ sem o termo, 14,0006 com 2e8 → ver test_u1_fixo_diverge_do_sap)."""
    fixo = _lam("t_fixo", tmp_path)[:3]
    assert fixo == pytest.approx(SAP["t_k1e8"]["lambda_sap"][:3], rel=1e-4)
    k1e3, k1e6 = SAP["t_k1e3"]["lambda_sap"][0], SAP["t_k1e6"]["lambda_sap"][0]
    assert k1e3 > k1e6 > fixo[0]                       # o λ cai e tende ao do fixo quando a mola endurece


@pytest.mark.parametrize("nome", ["u1fixo_a30", "u3so"])
def test_u1_fixo_diverge_do_sap(nome, tmp_path):
    """SAP2000 26 sem o termo com U1 fixo: λ1 15,6675 (u1fixo_a30) e 13,4609 (u3so); o programa 15,1505 e 13,0854
    (−3,3 % e −2,8 %). Divergência registrada — aguarda decisão do usuário só se ele preferir o SAP2000."""
    lam = _lam(nome, tmp_path)
    assert lam[0] < SAP[nome]["lambda_sap"][0] * 0.98


def test_sem_link_kg_nada_muda():
    import numpy as np

    from nucleo.links_pdelta import somar

    class M:
        links_kg = []
    KG = np.eye(3)
    assert somar(M(), KG, KG, np.zeros(3)) is KG
