"""Erros-22: mecanismo × SAP2000 26 — nunca "LinAlgError: Singular matrix" até a tela.

1. Barra com o mesmo GDL liberado nas duas pontas (P, V2, V3, T; M2+V3, M3+V2): a barra curta (um elemento só na
   malha) parava com "Singular matrix" na condensação. O SAP2000 não aceita essas liberações; o programa parte a
   barra no meio (nucleo/liberacoes_instaveis) e avisa — o movimento solto vai para o nó do meio.
2. Nó com o GDL solto dos dois lados (bateria_sap_erros22.mecanismo): o SAP2000 roda com "THE STRUCTURE IS
   UNSTABLE OR ILL-CONDITIONED" e o GDL parado; o programa já dava o mesmo (registro).
3. Carga no mecanismo (mecanismo_carregado: torsor no nó com a torção solta): o SAP2000 roda, a carga do
   mecanismo fica fora dos esforços e das reações e o giro sai 1e18; o programa parava (LinAlgError) ou, com o GDL
   sem rigidez, perdia a carga calado. Agora os mesmos esforços do SAP2000 e o aviso "Estrutura instável".
Valores do SAP2000 em erros22_sap.json."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros22_sap.json").read_text(encoding="utf-8"))


def _of(m):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        return resultados_of(escrever_s2k(m, Path(t) / "m.$2k", limpo=True), t, so=["C1"])


def _projeto(m, t):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    return Projeto.abrir(escrever_s2k(m, Path(t) / "m.$2k", limpo=True), Path(t) / "p")


def test_nos_soltos_iguais_ao_sap():
    from testes.bateria_sap_erros22 import mecanismo
    d = diferencas(_of(mecanismo()), SAP["mecanismo"])
    assert d and max(v for v, _ in d.values()) < 1e-3, d
    assert "UNSTABLE" in " ".join(SAP["mecanismo"]["log"])


def test_carga_no_mecanismo_como_o_sap():
    from testes.bateria_sap_erros22 import mecanismo_carregado
    sap = json.loads(json.dumps(SAP["mecanismo_carregado"]))
    assert sap["desloc"]["C1|2"][3] > 1e17                     # o giro do mecanismo no SAP2000 (sem sentido)
    sap["desloc"].pop("C1|2")
    d = diferencas(_of(mecanismo_carregado()), sap)
    assert d and max(v for v, _ in d.values()) < 1e-3, d
    with tempfile.TemporaryDirectory() as t:
        for an in ("1a", "2a"):
            av = _projeto(mecanismo_carregado(), t).rodar("C1", an, "interno").avisos
            assert any(a.startswith("Estrutura instável") and "2 RX" in a for a in av), (an, av)


def _viga(L, rel, comp=0.0, dividida=False):
    """Viga engastada em X de comprimento L com rel nas duas pontas (ou já dividida em duas no meio, com rel só
    nas pontas de fora); carga vertical e, opcional, compressão no nó da ponta (apoio só em X livre)."""
    from nucleo.conversor_sap import Padrao
    from nucleo.edicao import nos_barras as NB
    from testes.bateria_sap_modelos import FIXO, _base, _combo, _dist, _sec
    m = _base(0.0)
    _sec(m, "V", "W200X22.5")
    xs = (0.0, L / 2, L) if dividida else (0.0, L)
    ns = [NB.adicionar_no(m, x, 0, 0) for x in xs]
    fs = [NB.adicionar_barra(m, a, b, "V") for a, b in zip(ns, ns[1:])]
    m.restricoes[ns[0]] = FIXO
    m.restricoes[ns[-1]] = (False,) + FIXO[1:] if comp else FIXO
    m.barras[fs[0]]["rel_i"] = tuple(r + "I" for r in rel)
    m.barras[fs[-1]]["rel_j"] = tuple(r + "J" for r in rel)
    p = Padrao("P", 0.0)
    p.barras += [_dist(f, 5.0, L=L / len(fs)) for f in fs]
    if comp:
        p.nos.append((ns[-1], np.array([-comp, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


@pytest.mark.parametrize("rel", [("T",), ("P",), ("T", "M2", "M3"), ("V3",)])
def test_barra_curta_com_liberacao_instavel_roda(rel):
    from nucleo.saida_sap import tabela_reacoes
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(_viga(400.0, rel), t)
        r = pj.rodar("C1", "1a", "interno")                    # antes: LinAlgError: Singular matrix
        assert any(a.startswith("Liberação instável") for a in r.avisos), r.avisos
        reac = {x["Joint"]: [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                for x in tabela_reacoes(pj.sap, pj.mapa("C1"), r.final, "C1")}
        pj.rodar("C1", "2a", "interno")
    with tempfile.TemporaryDirectory() as t:                  # o mesmo que o modelo já partido (o SAP2000 aceita)
        pj = _projeto(_viga(400.0, rel, dividida=True), t)
        r2 = pj.rodar("C1", "1a", "interno")
        reac2 = {x["Joint"]: [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                 for x in tabela_reacoes(pj.sap, pj.mapa("C1"), r2.final, "C1")}
    assert not any(a.startswith("Liberação instável") for a in r2.avisos)
    a, b = [v for _, v in sorted(reac.items())], [v for _, v in sorted(reac2.items())]   # apoios das 2 pontas
    assert len(a) == len(b) == 2
    for x, y in zip(a, b):
        assert x == pytest.approx(y, abs=1e-6)


def test_flambagem_com_liberacao_instavel_roda():
    with tempfile.TemporaryDirectory() as t:
        lam = _projeto(_viga(400.0, ("T",), comp=50000.0), t).rodar("C1", "flamb", "interno").modos
    assert lam and float(lam[0][0]) > 0                        # antes: LinAlgError: Singular matrix


def test_regra_do_sap():
    from nucleo.liberacoes_instaveis import instavel
    assert instavel(("TI",), ("TJ",)) == ["T"]
    assert instavel(("PI", "V2I"), ("PJ", "V2J")) == ["P", "V2"]
    assert instavel(("M3I",), ("M3J", "V2J")) == ["M3+V2"]
    assert instavel(("M2I", "V3I"), ("M2J",)) == ["M2+V3"]
    assert instavel(("M2I", "M3I", "TI"), ("M2J", "M3J")) == []          # rótula com a torção numa ponta: estável
    assert instavel(("V2I",), ("M3J",)) == [] and instavel((), ("TJ",)) == []


def test_runner_do_sap_recusa_liberacao_instavel(tmp_path):
    """O SAP2000 recusa a liberação instável ao ler o .$2k (janela na tela): o runner não manda."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import validar
    v = validar(escrever_s2k(_viga(400.0, ("T",)), tmp_path / "m.$2k", limpo=True))
    assert any("liberação instável" in e for e in v["erros"]), v
    assert validar(escrever_s2k(_viga(400.0, ("T",), dividida=True), tmp_path / "n.$2k", limpo=True))["erros"] == []
