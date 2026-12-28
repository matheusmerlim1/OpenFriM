"""Erros-37: END OFFSETS das barras (tabela FRAME OFFSET ALONG LENGTH ASSIGNMENTS do SAP2000) num .$2k de terceiros:
a leitura só avisava e a análise usava a barra inteira entre os nós (pórtico de bateria_sap_erros37 "off_rz0": V2 das
pontas 28 % fora, razão da viga 0,9619 × 0,9013). Agora (nucleo/sap/offsets_barra): trecho rígido = rz·L1/rz·L2 com
I/Z × fator rígido (A e J da barra), esforços só no comprimento livre (faces), liberação na face, norma com o
comprimento livre e o Cb nos quartos do livre — razões = SAP2000 26 (rz 0: iguais; rz 0,5/1 e liberação ≤ 0,2 %)."""
import json
import tempfile
from pathlib import Path

from testes.bateria_sap_util import diferencas
from testes.test_erro_momento_barra_sap import _of

SAP = json.loads(Path(__file__).with_name("erros37_sap.json").read_text(encoding="utf-8"))
TAB = "FRAME OFFSET ALONG LENGTH ASSIGNMENTS"


def _arquivo(t, v):
    from nucleo.edicao.exportar_sap import escrever_s2k
    import testes.bateria_sap_erros37 as B
    arq = escrever_s2k(B.portico_off_var(v), Path(t) / "m.$2k", limpo=True)
    B._trocar_tabelas(arq, {TAB: SAP[v]["tabelas"][TAB]})
    return arq


def _razoes(arq, t):
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(str(arq), Path(t) / "x")
    return {pj.sap.nome_barra(f): float(r["razao"]) for f, r in pj.verificar_aisc("1a", motor="interno").items()}


def test_portico_com_offsets_igual_ao_sap():
    for v, tol in (("off_rz0", 1e-4), ("off_rel", 3e-3)):
        with tempfile.TemporaryDirectory() as t:
            arq = _arquivo(t, v)
            d = diferencas(_of(arq, t), SAP[v])
            rz = _razoes(arq, t)
        for k in ("pontas.V2", "pontas.M3", "reacoes.F1", "reacoes.M2"):
            assert d[k][0] < tol, (v, k, d[k])
        assert all(abs(rz[k] - x) < 4 * tol * x for k, x in SAP[v]["razoes"].items()), (v, rz)


def test_grava_e_rele_os_offsets():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    with tempfile.TemporaryDirectory() as t:
        m = ler_sap(_arquivo(t, "off_rel"))
        assert m.barras[3]["off"] == (100.5, 300.0, 0.6) and m.barras[1]["off"] == (0.0, 103.5, 0.6)
        assert not any("offset" in a.lower() for a in m.avisos), m.avisos
        txt = escrever_s2k(m, Path(t) / "b.$2k", limpo=True).read_text(encoding="utf-8")
        assert TAB in txt and ler_sap(Path(t) / "b.$2k").barras[3]["off"] == (100.5, 300.0, 0.6)


def test_partir_e_emendar_mantem_os_offsets():
    from nucleo.edicao import emendar_barras, nos_barras as NB
    import testes.bateria_sap_erros37 as B
    m = B.portico_off()
    m.barras[3]["off"] = (100.5, 300.0, 0.6)
    NB.dividir_barra(m, 3, 2)
    fs = sorted(f for f, b in m.barras.items() if b["secao"] == "V")
    assert [m.barras[f].get("off") for f in fs] == [(100.5, 0.0, 0.6), (0.0, 300.0, 0.6)]
    n = m.barras[fs[0]]["j"]
    assert emendar_barras.emendar(m, n) is None
    assert m.barras[fs[0]]["off"] == (100.5, 300.0, 0.6)


def test_cb_nos_quartos_do_comprimento_livre():
    from types import SimpleNamespace
    from nucleo.normas.aisc360_16 import cb
    from nucleo.normas.sobrescritas import cb_da_secao
    pts = [(x, x * (1000.0 - x)) for x in range(0, 1001, 50)]
    sec = SimpleNamespace(cb_fixo=0.0, xl_cb=1.0)
    assert abs(cb_da_secao(sec, [(x + 100.0, m) for x, m in pts], 1000.0, cb) - cb(pts, 1000.0)) < 1e-12
