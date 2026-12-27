"""Erros-28 (3): a flambagem do OpenSees (nucleo/opensees.rodar("flamb")) chamava flambagem_normais SEM os
deslocamentos da 1ª ordem — sem o P-Δ dos links de mola (nucleo/links_pdelta) — e por isso o erros-27 desviava o
modelo com link até o chão para o solver interno. Agora o OpenSees passa res[-1].desloc e a flambagem fica nele:
λ iguais aos do interno e do SAP2000 26 (erros27_sap.json, modelo bateria_sap_erros27.chao)."""
from __future__ import annotations

import pytest


def test_opensees_flambagem_com_link_ate_o_chao(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros27 import chao
    from testes.test_erro_link_pdelta_2a import _ref
    pj = Projeto.abrir(escrever_s2k(chao(), tmp_path / "m.$2k", limpo=True), tmp_path / "p")
    os_ = pj.rodar("C1", "flamb", "opensees")
    lam = [float(x) for x, _ in os_.modos][:3]
    assert lam == pytest.approx(_ref("chao")["lambda_sap"][:3], rel=1e-6)
    assert lam == pytest.approx([float(x) for x, _ in pj.rodar("C1", "flamb", "interno").modos][:3], rel=1e-9)
    assert not any("solver interno" in a for a in os_.avisos), os_.avisos


def test_opensees_passa_desloc(monkeypatch, tmp_path):
    """O OpenSees entrega os deslocamentos da 1ª ordem à flambagem (o que faltava)."""
    from nucleo import flambagem_esparsa as FE
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros27 import chao
    vistos = []
    orig = FE.flambagem_normais

    def espia(mod, N, *a, **k):
        vistos.append(k.get("desloc"))
        return orig(mod, N, *a, **k)
    monkeypatch.setattr(FE, "flambagem_normais", espia)
    pj = Projeto.abrir(escrever_s2k(chao(), tmp_path / "m.$2k", limpo=True), tmp_path / "p")
    pj.rodar("C1", "flamb", "opensees")
    assert vistos and vistos[-1] is not None
