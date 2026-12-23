"""Rodada 13 de tempo (23/dez): a memória cria as combinações de serviço do Anexo C (ELS-…) ANTES de verificar pela
norma — antes a verificação da 1ª memória ia ao cache com a chave do modelo sem as ELS e as ELS entravam depois; na
memória seguinte (outra sessão: modelo salvo com as ELS, sem verificação na tela) a chave era outra e a verificação
pela norma (no andaime grande com o OpenSees, mais de 4 min) era refeita do zero."""
import re

from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def _uso(j):
    lin = [x for x in j.txt_log.toPlainText().splitlines() if "reaproveitado do cache" in x][-1]
    return [int(x) for x in re.findall(r"(\d+) (?:figura|rodada|verifica)", lin)]


def test_segunda_memoria_reaproveita_a_verificacao(j, tmp_path, monkeypatch):  # noqa: F811
    from nucleo import cache_disco as CD, projeto as PJ
    monkeypatch.setattr(CD, "PEQUENO_BARRAS", 0)                     # as rodadas do pórtico vão ao disco
    portico(j, "NBR 8800:2008")
    saida = tmp_path / "mc.docx"
    combos = j.proj.combos_aco()
    assert not any(c.startswith("ELS") for c in j.proj.sap.combos)
    j.aisc = {}
    j.gerar_relatorio({"word": saida}, combos, ["Deformada"], {"titulo": "T", "verificar": True})
    aisc = dict(j.aisc)
    assert any(c.startswith("ELS") for c in j.proj.sap.combos)        # o Anexo C criou as de serviço
    j.aisc = {}                                                        # outra sessão: sem verificação na tela
    j.proj.rodadas.clear()
    feitas = []
    orig = PJ.verificar_modelo
    monkeypatch.setattr(PJ, "verificar_modelo", lambda *a, **k: (feitas.append(1), orig(*a, **k))[1])
    j.gerar_relatorio({"word": saida}, combos, ["Deformada"], {"titulo": "T", "verificar": True})
    assert _uso(j)[2] == 1 and not feitas                              # a verificação veio do cache
    assert _uso(j)[1] >= len(combos)                                   # e as rodadas que ela usou
    assert {f: r["razao"] for f, r in j.aisc.items()} == {f: r["razao"] for f, r in aisc.items()}


def test_sem_combinacao_de_resistencia_as_els_ficam_fora_da_verificacao(j, tmp_path):  # noqa: F811
    portico(j, "AISC 360-16")
    j.proj.sap.combos["C1"]["aco"] = None                              # C1 do usuário, sem "Strength"
    assert not any(d.get("aco") == "Strength" for d in j.proj.sap.combos.values())
    j.aisc = {}
    j.gerar_relatorio({"word": tmp_path / "mc.docx"}, ["C1"], ["Deformada"], {"titulo": "T", "verificar": True})
    assert any(c.startswith("ELS") for c in j.proj.sap.combos)
    assert j.aisc and not any(str(r.get("combo", "")).startswith("ELS") for r in j.aisc.values())
