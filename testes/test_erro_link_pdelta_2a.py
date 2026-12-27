"""Erros-27: P-Δ dos links na 2ª ordem e no link até o chão × SAP2000 26 (caso P-Delta criado pela OAPI; links
também pela OAPI). Modelos testes/bateria_sap_erros27; valores em erros27_sap.json.

(1) A 2ª ordem (solver_rapido/solver_montagem.resolver_2a) não tinha o termo geométrico dos links (nucleo/
    links_pdelta, que só a flambagem usava): link de comprimento nulo entre nós (erros-26 k6_a30) até 3,5 % fora do
    SAP2000 (U1 do nó do link). Agora iguais.
(2) O link de comprimento nulo até o chão (mod.molas) também não tinha o termo, e o SAP2000 o tem: pilar em balanço
    sobre o link, λ1 1,560840 × 1,560797 do SAP2000. Agora λ e 2ª ordem iguais.
(3) Link com comprimento e DJ ≠ 0: 1ª ordem, λ e 2ª ordem iguais. O SAP2000 guarda o DJ que a OAPI põe num U2/U3
    FIXO e o usa, mas não o grava no .$2k (a linha Fixed=Yes não tem DJ): o arquivo não o representa — a bateria
    só põe DJ nas molas.
Decisão física (erros-26, usuário 27/dez): com U1 FIXO o SAP2000 tira o termo (salto em relação a U1 de 2e8 N/mm);
o programa segue o limite da mola rígida — conferido contra o SAP2000 com U1 de 2e8 N/mm, e a diferença para o
SAP2000 com U1 fixo fica registrada (test_u1_fixo_segue_a_mola_rigida)."""
import json
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros27_sap.json").read_text(encoding="utf-8"))


def _of(m, pasta, analise="2a"):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    Path(pasta).mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, Path(pasta) / "m.$2k", limpo=True), Path(pasta) / "p")
    r = pj.rodar("C1", analise, "interno")
    if analise == "flamb":
        return [float(x) for x, _ in r.modos][:3]
    mp, res, nj = pj.mapa("C1"), r.final, pj.sap.nome_junta
    out = {"reacoes": {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                       for x in tabela_reacoes(pj.sap, mp, res, "C1")},
           "desloc": {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
                      for x in tabela_deslocamentos(pj.sap, mp, res, "C1")}, "pontas": {}}
    for x in tabela_esforcos(pj.sap, mp, res, "C1"):
        v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e = out["pontas"].setdefault(pj.sap.nome_barra(x["Frame"]), [v, v])
        e[1] = v
    return out


def _max(of, sap, rot=3e-4, resto=1e-4):
    """(maior diferença fora as rotações, maior nas rotações) — SAP2000 com 6 casas nas rotações."""
    d = diferencas(of, sap)
    r = [v for k, (v, _) in d.items() if k.startswith("desloc.R")]
    o = [v for k, (v, _) in d.items() if not k.startswith("desloc.R")]
    assert o and max(o) < resto and max(r, default=0.0) < rot, d
    return max(o)


def _ref(nome):
    return SAP[nome]["pdelta"] if "pdelta" in SAP[nome] else SAP[nome]


def test_link_nulo_entre_nos_2a_ordem(tmp_path):
    from testes import bateria_sap_erros26 as B26
    _max(_of(B26.link_var(*B26.VARIANTES["k6_a30"]), tmp_path), _ref("pd_link_nulo"))


def test_link_com_comprimento_2a_ordem(tmp_path):
    from testes.bateria_sap_erros26 import link_comprimento
    _max(_of(link_comprimento(), tmp_path), _ref("pd_link_comp_u1_2e8"))


def test_link_chao_flambagem_e_2a_ordem(tmp_path):
    from testes.bateria_sap_erros27 import chao
    assert _of(chao(), tmp_path / "f", "flamb") == pytest.approx(_ref("chao")["lambda_sap"][:3], rel=1e-6)
    _max(_of(chao(), tmp_path / "s"), _ref("chao"))


def test_link_dj_1a_flambagem_e_2a_ordem(tmp_path):
    from testes.bateria_sap_erros27 import link_comprimento_dj
    m = link_comprimento_dj
    _max(_of(m(), tmp_path / "a", "1a"), SAP["dj"]["primeira"])
    lam = _of(m(), tmp_path / "f", "flamb")
    assert lam == pytest.approx(_ref("dj_u1_2e8")["lambda_sap"][:3], rel=1e-5)
    assert [lam[0], lam[2]] == pytest.approx([_ref("dj")["lambda_sap"][0], _ref("dj")["lambda_sap"][2]], rel=1e-6)
    _max(_of(m(), tmp_path / "s"), _ref("dj_u1_2e8"))


def test_u1_fixo_segue_a_mola_rigida(tmp_path):
    """Chão com U1 fixo: o programa = SAP2000 com U1 de 2e8 N/mm; o SAP2000 com U1 fixo tira o termo (λ1 1,56084,
    2ª ordem até ~2 % noutra reação) — divergência registrada (decisão física)."""
    from testes.bateria_sap_erros27 import K_CHAO_U1_FIXO, chao
    m = chao(K_CHAO_U1_FIXO)
    lam = _of(m, tmp_path / "f", "flamb")
    assert lam == pytest.approx(_ref("chao_u1_2e8")["lambda_sap"][:3], rel=1e-6)
    assert lam[0] < _ref("chao_u1_fixo")["lambda_sap"][0] * (1 - 2e-5)
    of = _of(chao(K_CHAO_U1_FIXO), tmp_path / "s")
    _max(of, _ref("chao_u1_2e8"), resto=2e-3)                     # U3: a mola de 2e8 encurta (250 kN / 2e8)
    assert max(v for v, _ in diferencas(of, _ref("chao_u1_fixo")).values()) > 5e-3


def test_sem_link_nada_muda():
    """Sem link com termo, iterar devolve o N das barras como está."""
    import numpy as np
    from nucleo.links_pdelta import iterar

    class M:
        links_kg = []
    N = np.array([1.0, -2.0])
    n2, d = iterar(M(), None, N, np.zeros(12))
    assert d is None and np.array_equal(n2, N)


def test_montagem_densa_igual_a_esparsa(tmp_path):
    """solver_montagem.resolver_2a (lote=False) com o mesmo termo do solver_rapido."""
    import numpy as np
    from nucleo import solver as S
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    from nucleo.sap.mastan import montar_mastan
    from testes.bateria_sap_erros26 import link_comprimento
    mod, _ = montar_mastan(ler_sap(escrever_s2k(link_comprimento(), tmp_path / "m.$2k", limpo=True)), "C1")
    assert mod.links_kg
    a, b = (S.resolver_2a_ordem(mod, lote=x).desloc for x in (True, False))
    assert np.abs(a - b).max() <= 1e-9 * np.abs(a).max()


def test_opensees_vai_ao_interno_com_aviso(tmp_path):
    """O OpenSees (zeroLength) não tem o P-Δ do link até o chão: 2ª ordem vai ao solver interno, com
    aviso (en/es em nucleo/idioma/*_nucleo_erros27.json); a 1ª ordem fica no OpenSees (PyNite/Code_Aster já vão ao
    interno com as molas de apoio)."""
    motor = "opensees"
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros27 import chao
    pj = Projeto.abrir(escrever_s2k(chao(), tmp_path / "m.$2k", limpo=True), tmp_path / "p")
    r = pj.rodar("C1", "flamb", motor)
    assert [float(x) for x, _ in r.modos][:3] == pytest.approx(_ref("chao")["lambda_sap"][:3], rel=1e-6)
    # erros-28: a flambagem fica no OpenSees (K/KG do interno com os deslocamentos da 1ª ordem dele), sem aviso
    assert not any("P-Δ do link" in a for a in r.avisos), r.avisos
    assert any("P-Δ do link" in a for a in pj.rodar("C1", "2a", motor).avisos)
    assert not any("P-Δ do link" in a for a in pj.rodar("C1", "1a", motor).avisos)
