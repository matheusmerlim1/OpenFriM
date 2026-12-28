"""Erros-38: mola de linha da barra (Line Spring, FRAME SPRING ASSIGNMENTS do SAP2000). Antes a tabela era ignorada
sem aviso: a viga sobre base elástica ficava sem apoio vertical (bateria_sap_erros38 "mola_linha_2": U3 do meio
−28,5 mm e reações nulas; SAP2000 −88,7 mm). Agora (nucleo/sap/molas_linha) a barra é dividida em ⌈L/500⌉ trechos
iguais e a mola vira molas de nó (k·L/n; metade nas pontas), como o SAP2000 26 — reações das pontas, U3, R2 e
esforços a 1e-4 em barras de 1 000, 2 600, 3 000 e 9 000 mm."""
import json
import tempfile
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas
from testes.test_erro_momento_barra_sap import _of

SAP = json.loads(Path(__file__).with_name("erros38_sap.json").read_text(encoding="utf-8"))


def _modelo(nome):
    from testes.bateria_sap_erros38 import K_LINHA, mola_linha
    a = nome.split("_")[2:]
    m, fs = mola_linha(int(a[0]), *(float(x) for x in a[1:]))
    for f in fs:
        m.barras[f]["mola_linha"] = [(2, K_LINHA)]
    return m


def _sap(nome):
    s = SAP[nome]
    return {"pontas": s["pontas"], **{k: {j: v for j, v in s[k].items() if not j.startswith("~")}
                                       for k in ("reacoes", "desloc")}}


@pytest.mark.parametrize("nome", ["mola_linha_2", "mola_linha_6", "mola_linha_1_2600", "mola_linha_1_9000"])
def test_igual_ao_sap(nome):
    from nucleo.edicao.exportar_sap import escrever_s2k
    with tempfile.TemporaryDirectory() as t:
        arq = escrever_s2k(_modelo(nome), Path(t) / "ml.$2k", limpo=True)
        assert "TABLE:  \"FRAME SPRING ASSIGNMENTS\"" in arq.read_text(encoding="utf-8")
        of = _of(arq, t)
    d = diferencas(of, _sap(nome))
    assert not of["avisos"] and set(of["reacoes"]) >= {"1", "2"}, of
    assert d and max(v for v, _ in d.values()) < 1e-4, d


def test_le_a_tabela_do_sap():
    from nucleo.sap.leitura import ler_sap
    from nucleo.sap.molas_linha import cortes, divisao, linhas_s2k
    tab = SAP["mola_linha_2"]["tabelas"]["FRAME SPRING ASSIGNMENTS"]
    T, avisos = {"FRAME SPRING ASSIGNMENTS": tab + [dict(tab[0], SimpleType="Compression Only")]}, []
    from nucleo.sap.molas_linha import ler
    barras = {1: {}, 2: {}}
    ler(T, barras, lambda x: int(float(x)), 1.0, 1.0, avisos.append)
    assert barras[1]["mola_linha"] == [(2, 0.05), (2, 0.05)] and barras[2]["mola_linha"] == [(2, 0.05)]
    assert any("Compression Only" in a for a in avisos)
    assert divisao(2600.0) == pytest.approx([2600.0 * k / 6 for k in range(7)]) and len(divisao(1000.0)) == 3
    assert cortes(1000.0, [0.0, 250.0, 1000.0]) == [0.0, 250.0, 500.0, 1000.0]
    with tempfile.TemporaryDirectory() as t:
        from nucleo.edicao.exportar_sap import escrever_s2k
        m = ler_sap(escrever_s2k(_modelo("mola_linha_2"), Path(t) / "a.$2k", limpo=True))
    assert [r["Stiffness"] for r in linhas_s2k(m, str)] == [0.05, 0.05]


def test_mola_na_ponta_presa_nao_age():
    """Mola num GDL preso (Z do nó 1 preso): só o apoio (como o SAP2000) — a reação do nó é a do apoio."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = _modelo("mola_linha_2")
    m.restricoes[1] = (True, True, True, True, False, False)
    with tempfile.TemporaryDirectory() as t:
        of = _of(escrever_s2k(m, Path(t) / "p.$2k", limpo=True), t)
    F3 = sum(r[2] for r in of["reacoes"].values())
    assert abs(of["desloc"]["1"][2]) < 1e-9 and F3 > 0
