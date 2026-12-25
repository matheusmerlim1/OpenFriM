"""Usuários simulados × SAP2000: os modelos que os usuários simulados montaram pela interface (exportados pelo próprio
programa, testes/usuarios/modelos/*.$2k) contra os valores do SAP2000 26 gravados em testes/usuarios/sap_<projeto>.json
(instância própria e oculta, OAPI, AISC 360-16 ASD; testes.usuarios.sap_comparar). Sem SAP aqui: só os números.

- galpão (treliça plana sobre pilares): reações, razões e λ iguais ao SAP rodando o .$2k como está (1 elemento por
  barra). Com a malha de 500 mm aplicada no SAP o resultado do SAP muda (ver xfail) — o OpenFriM, que também divide
  em 500 mm, fica com o do SAP sem malha.
- pórtico: igual ao SAP (reações e λ com a malha de 500 mm; razões com o SAP sem malha).
- andaime: com a abraçadeira rígida (o que o .$2k leva) reações e λ iguais ao SAP com a malha de 500 mm; com a
  abraçadeira que gira (padrão do programa) não — o .$2k exportado não leva a hipótese (ver xfail)."""
import json
from pathlib import Path

import pytest

from testes.usuarios.sap_comparar import resultados_of

AQUI = Path(__file__).with_name("usuarios")
TOL = 2e-3


def _ref(nome):
    return json.loads((AQUI / f"sap_{nome}.json").read_text(encoding="utf-8"))


def _dif_reacoes(of, sap):
    """Maior diferença das reações, relativa ao maior valor absoluto da mesma componente (como bateria_sap_util)."""
    pior = 0.0
    for k in range(6):
        escala = max([abs(v[k]) for v in sap["reacoes"].values()] + [1e-9])
        if escala < 1e-6:
            continue
        for chave, v in of["reacoes"].items():
            if chave in sap["reacoes"]:
                pior = max(pior, abs(v[k] - sap["reacoes"][chave][k]) / escala)
    return pior


def _of(nome, tmp_path, **kw):
    return resultados_of(AQUI / "modelos" / f"{nome}.$2k", tmp_path, **kw)


def test_galpao_igual_ao_sap_sem_malha(tmp_path):
    sap = _ref("galpao_sem_malha")
    of = _of("galpao", tmp_path)
    assert _dif_reacoes(of, sap) < TOL
    assert max(abs(of["razoes"][f] - r) for f, r in sap["razoes"].items()) < TOL
    assert of["lambda"][0] == pytest.approx(sap["lambda"][0], rel=TOL)


@pytest.mark.xfail(reason="artefato da malha automática do SAP2000: divide as diagonais em X ao meio e funde os dois "
                          "pontos do cruzamento num nó (X ligado); o .$2k gravado não pede malha por comprimento e o "
                          "SAP2000 sem ela = OpenFriM — prova em test_erro_sap_malha_x_cruzado", strict=True)
def test_galpao_igual_ao_sap_malha_500(tmp_path):
    sap = _ref("galpao")
    of = _of("galpao", tmp_path)
    assert _dif_reacoes(of, sap) < TOL
    assert of["lambda"][0] == pytest.approx(sap["lambda"][0], rel=TOL)


def test_andaime_abracadeira_rigida_igual_ao_sap(tmp_path):
    sap = _ref("andaime")
    so = sap["combos"][:3]
    of = _of("andaime", tmp_path, abr_rigidas=True, so=so)
    assert _dif_reacoes(of, sap) < TOL
    assert of["lambda"][0] == pytest.approx(sap["lambda"][0], rel=TOL)


@pytest.mark.xfail(reason="abraçadeira que gira (padrão) não vai para o .$2k: reação M3 da base 0 × 0,035 kN·m, "
                          "F1 até 43 %, torção dos tubos 0 × SAP", strict=False)
def test_andaime_padrao_igual_ao_sap(tmp_path):
    sap = _ref("andaime")
    of = _of("andaime", tmp_path, so=sap["combos"][:3])
    assert _dif_reacoes(of, sap) < 0.01


def test_portico_igual_ao_sap(tmp_path):
    sap, sap0 = _ref("portico"), _ref("portico_sem_malha")
    of = _of("portico", tmp_path)
    assert _dif_reacoes(of, sap) < TOL
    assert of["lambda"][0] == pytest.approx(sap["lambda"][0], rel=TOL)            # malha de 500 mm nos dois
    assert max(abs(of["razoes"][f] - r) for f, r in sap0["razoes"].items()) < TOL


def test_padrao_fora_das_combinacoes(tmp_path):
    """Combinações geradas antes de criar o padrão LIVE (perfil SAP2000): o roteiro acusa o padrão esquecido."""
    from nucleo.projeto import Projeto
    from testes.usuarios.roteiro_comum import padroes_fora_das_combinacoes
    m = Projeto.abrir(str(AQUI / "modelos" / "portico.$2k"), tmp_path).sap
    assert padroes_fora_das_combinacoes(m) == []
    for cb in m.combos.values():
        cb["casos"] = [c for c in cb["casos"] if c[0] != "LIVE"]
    assert padroes_fora_das_combinacoes(m) == ["LIVE"]
