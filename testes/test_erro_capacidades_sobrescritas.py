"""Erros-30 (3): capacidades sobrescritas no dimensionamento de aço do SAP2000 (OVERWRITES - STEEL DESIGN) — ficavam
só no aviso "não aplicadas". Medido no SAP2000 26 (sobrescritas pela OAPI; erros29_ow_sap.json cap_* e
erros30_sap.json cap2/capv):
- AISC 360-16/22: Pnc, Mn3, Mn2 nominais ÷ Ω (1,67); Pnt ÷ 2,00 (o Ω da ruptura, não 1,67 do escoamento); com Mn3
  sobrescrito o SAP2000 não aplica as regras H1.2 (tração) nem H1.3 (força nula, sem M22): Mc = Mn3/Ω direto;
- AISC ASD 89 / API RP 2A: Fa, Fb3, Fb2 substituem as admissíveis; Ft substitui 0,60·Fy só no fa da tração (H2-1)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

AQUI = Path(__file__).parent
S29 = json.loads((AQUI / "erros29_ow_sap.json").read_text(encoding="utf-8"))
S30 = json.loads((AQUI / "erros30_sap.json").read_text(encoding="utf-8"))
NORMA = {"AISC 360-16": "AISC 360-16", "AISC-ASD89": "AISC ASD 1989"}
ITEM = {"AISC 360-16": {37: "Pnc", 38: "Pnt", 39: "Mn3", 40: "Mn2"}, "AISC-ASD89": {25: "Fa", 26: "Ft", 27: "Fb3",
                                                                                   28: "Fb2"}}


def _razoes(tmp_path, nome: str, cod: str, ow: dict) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros28 import modelo
    m = modelo(nome)
    m.sobrescritas_aco = {cod: ow} if ow else {}
    tmp_path.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "p")
    res = pj.verificar_aisc("1a", motor="interno", norma=NORMA[cod], metodo="ASD", combos=["C1"])
    return {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("caso", ["cap_360", "cap_asd89"])
def test_pnc_pnt_mn3_mn2_fa_fb_iguais_ao_sap(tmp_path, caso):
    d = S29[caso]
    res = _razoes(tmp_path, "portico", d["codigo"], {int(f): ow for f, ow in d["ow"].items() if ow})
    for f, s in d["pmm"].items():
        assert float(res[f]["razao"]) == pytest.approx(s["TotalRatio"], abs=2e-5), f
    if caso == "cap_360":                                     # Pnt 600 kN ÷ 2,00 = 300 kN (PcTension do SAP2000)
        assert d["pmm"]["7"]["PcTension"] == pytest.approx(300000.0)
        assert float(res["7"]["razao"]) == pytest.approx(0.646667, abs=2e-6)


@pytest.mark.parametrize("chave", ["cap2|AISC 360-16", "cap2|AISC-ASD89", "capv|AISC 360-16"])
def test_mn3_sem_h12_h13_e_ft_iguais_ao_sap(tmp_path, chave):
    """Mn3 numa viga tracionada (H1.2) e nas vigas biapoiadas sem força (H1.3): Mc = Mn3/1,67 direto; Ft 100/120
    nas vigas tracionadas da ASD 89 (0,776255 com Ft 100 × 0,775518 sem)."""
    nome, cod = chave.split("|")
    d = S30[chave]
    res = _razoes(tmp_path, "vigas" if nome == "capv" else "portico", cod,
                  {f: {ITEM[cod][it]: v} for f, it, v in d["ow"]})
    for f, s in d["razoes"].items():
        assert float(res[f]["razao"]) == pytest.approx(s, abs=2e-5), f
    if nome == "capv":
        assert float(res["1"]["razao"]) == pytest.approx(22.5e6 / (30e6 / 1.67), abs=1e-6)     # sem a H1.3b
        assert d["pmm"]["3"]["Equation"].startswith("(H1.3b")                                 # sem sobrescrita: H1.3
    if cod == "AISC-ASD89":
        assert float(res["7"]["razao"]) == pytest.approx(0.776255, abs=2e-6)


def test_sem_sobrescrita_volta_ao_programa(tmp_path):
    """Sem as capacidades a razão volta à do programa (= SAP2000 sem sobrescrita: pilar 2 0,387798 e pilar 4
    0,127978, que no cap_360 têm Pnc e Mn3 sobrescritos: 0,408512 e 0,162111)."""
    sem = _razoes(tmp_path / "a", "portico", "AISC 360-16", {})
    for f in ("2", "4"):
        assert float(sem[f]["razao"]) == pytest.approx(S30["cap2|AISC 360-16"]["razoes"][f], abs=2e-6)
        assert float(sem[f]["razao"]) != pytest.approx(S29["cap_360"]["pmm"][f]["TotalRatio"], abs=1e-3)


def test_aviso_nao_lista_mais_as_capacidades(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros28 import modelo
    m = modelo("portico")
    m.sobrescritas_aco = {"AISC 360-16": {2: {"Pnc": 4e5}, 7: {"Pnt": 6e5}}, "AISC-ASD89": {4: {"Fb3": 120.0},
                                                                                         7: {"Ft": 100.0}}}
    av = " | ".join(ler_sap(escrever_s2k(m, tmp_path / "m.$2k")).avisos)
    assert "não aplicadas" not in av and "Pnc" in av and "Ft" in av      # só o aviso de aplicadas


def test_detalhe_da_tracao_com_ft():
    """Memorial/detalhes: o termo da força normal da H2-1 usa o Ft sobrescrito (não 0,60·Fy)."""
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.normas.asd89 import verificar_barra
    sec = Secao(nome="V", forma="I/Wide Flange", d=200, bf=100, tf=8, tw=6, A=2500, Ix=1.8e7, Iy=1.3e6, J=5e4,
                Cw=1.2e10, Sx=1.8e5, Sy=2.6e4, Zx=2.0e5, Zy=4e4, cap_fixo=(0.0, 100.0, 0.0, 0.0))
    est = {"C1": [{"x": x, "P": 50e3, "V2": 0, "V3": 0, "T": 0, "M2": 0, "M3": 1e6} for x in (0.0, 1500.0, 3000.0)]}
    r = verificar_barra(sec, 200000.0, 0.3, 250.0, 3000.0, est)
    assert r.detalhes["Ft"] == 100.0 and r.tipo == "H2-1"
    assert r.razao == pytest.approx(50e3 / 2500 / 100.0 + 1e6 / 1.8e5 / max(r.detalhes["Fbx"], 150.0), rel=1e-9)


def test_forma_sem_capacidade_avisa(tmp_path):
    """Dupla cantoneira (capacidades em aisc_dupla_cantoneira, fora da sobrescrita): razão do programa e aviso na barra
    (en/es em nucleo/idioma/*_nucleo_erros30.json)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.normas.lote import AVISO_CAP
    from nucleo.projeto import Projeto
    from testes import bateria_sap_erros11 as B
    m = B.CASOS["trelica_2l"]()
    f13 = next(f for f in m.barras if m.nome_barra(f) == "13")
    m.sobrescritas_aco = {"AISC 360-16": {f13: {"Pnc": 1e5}}}
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "p")
    res = {pj.sap.nome_barra(f): r for f, r in pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16",
                                                                   metodo="ASD", combos=["C1"]).items()}
    assert res["13"].get("aviso") == AVISO_CAP and "aviso" not in res["12"]
    assert float(res["13"]["razao"]) == pytest.approx(0.245261, abs=2e-6)
