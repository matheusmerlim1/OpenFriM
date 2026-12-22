"""Linga como elemento próprio (22/dez, nucleo/lingas.py): sem perfil, só tração (iteração de nucleo/cabos), seção
automática com o EA do tipo, gravada no .$2k, arquivo antigo convertido, SAP2000 com limite de compressão 0."""
import math

import pytest

from nucleo import icamento as I
from nucleo import icamento_criterios as IC
from nucleo import lingas as LG
from nucleo import lingas_res as LR
from nucleo import modelador as M
from nucleo import so_tracao as ST
from nucleo.conversor_sap import ler_sap
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from testes.test_fadiga_icamento import _estrado


def _olhais(P):
    return [P[(0, 0)], P[(6000, 0)], P[(0, 4000)], P[(6000, 4000)]]


def test_ea_tipico_e_secao_automatica():
    m = M.novo_modelo()
    cabo = {"tipo": "cabo", "d": 20}
    assert LG.ea_tipico(cabo) == pytest.approx(100000 * 0.5 * math.pi * 400 / 4)
    assert LG.ea_tipico({"tipo": "corrente", "d": 10}) == pytest.approx(54400 * 2 * math.pi * 100 / 4)
    assert LG.ea_tipico({"tipo": "cinta", "d": 60, "wll": 2}) == pytest.approx(2 * 9806.65 / 0.03)
    assert LG.ea_tipico({"tipo": "cinta", "d": 90}) == pytest.approx(3 * 9806.65 / 0.03)   # 1 t a cada 30 mm
    assert LG.ea({**cabo, "EA": 5e6}) == 5e6                                               # EA do fabricante
    nome = LG.secao(m, cabo)
    s = m.secoes[nome]
    assert nome == "LINGA-CA-D20" and s["Shape"] == "Circle"
    assert s["Area"] * m.materiais[s["Material"]]["E"] == pytest.approx(LG.ea_tipico(cabo))
    assert m.materiais[s["Material"]]["gama"] == 0.0
    outro = LG.secao(m, {**cabo, "EA": 9e6})                       # mesmo nome, outro EA: sufixo
    assert outro != nome and m.secoes[outro]["Area"] * m.materiais[outro]["E"] == pytest.approx(9e6)
    com_peso = LG.secao(m, {"tipo": "corrente", "d": 13, "peso": 3.8})
    s = m.secoes[com_peso]
    assert s["Area"] * m.materiais[com_peso]["gama"] * 1000 == pytest.approx(3.8 * 9.80665)   # N/m
    assert "Cabo de aço Ø20 mm" in LG.texto(cabo) and LG.normalizar({"tipo": "x", "d": -1})["tipo"] == "cabo"


def test_converter_barra_e_voltar():
    m, P = _estrado()
    f = 1
    nome = LG.definir(m, f, {"tipo": "corrente", "d": 13, "wll": 5.3})
    b = m.barras[f]
    assert b["secao"] == nome and b["cabo"] and b["linga"]["antes"] == "W" and LG.lingas(m) == [f]
    assert set(b["rel_i"]) >= {"M2I", "M3I"} and set(b["rel_j"]) >= {"M2J", "M3J"}
    assert LG.desfazer(m, f) == "W" and not b.get("cabo") and not b.get("linga") and not b["rel_i"]


def test_icamento_cria_lingas_como_elemento():
    m, P = _estrado()
    n, r = I.montar(m, _olhais(P), ["DEAD"], I.NORMAS[0], linga={"tipo": "cabo", "d": 22, "wll": 4, "mbl": 300})
    for f in r["lingas"]:
        d = n.barras[f]["linga"]
        assert n.barras[f]["cabo"] and d["tipo"] == "cabo" and d["d"] == 22 and d["wll"] == 4
        assert n.barras[f]["secao"] == I.SECAO and "antes" not in d
    assert n.materiais[I.SECAO]["gama"] == 0.0                     # peso da linga tiraria o gancho do CG
    assert ST.barras(n) == sorted(r["lingas"])
    n2, r2 = I.montar(m, _olhais(P), ["DEAD"], I.NORMAS[0], diametro=30)     # sem dados: cabo de aço do Ø
    assert n2.barras[r2["lingas"][0]]["linga"]["d"] == 30


def test_linga_comprimida_fica_frouxa_com_esforco_zero(tmp_path):
    """4 lingas; uma carga para cima num canto comprimiria as lingas daquele lado na análise linear: elas ficam
    frouxas (esforço zero), as outras levam a carga e o equilíbrio vertical fecha."""
    m, P = _estrado()
    W, _ = I.peso_e_cg(m, _olhais(P), ["DEAD"])
    n, r = I.montar(m, _olhais(P), ["DEAD"], I.NORMAS[0])
    M.carga_nodal(n, "DEAD", P[(0, 4000)], (0, 0, 15000.0, 0, 0, 0))
    pj = Projeto(tmp_path / "ic.$2k", tmp_path / "t", n)
    na_1a = None
    for analise in ("1a", "2a"):
        rod = pj.rodar(I.COMBOS["estatico"], analise, "interno")
        esf = pj.esforcos(rod)
        F = {f: [x["P"] for x in esf if x["Frame"] == f] for f in r["lingas"]}
        frouxas = [f for f, ps in F.items() if max(abs(p) for p in ps) < 1e-9]
        assert frouxas and all(min(ps) >= -1e-9 for ps in F.values())           # nenhuma comprimida
        na_1a = na_1a or frouxas
        assert any("frouxo(s)" in a for a in rod.avisos) and not any("comprimido" in a for a in rod.avisos)
        Rz = sum(d["F3"] for d in pj.reacoes(rod)) * 1e3
        assert Rz == pytest.approx(W - 15000.0, rel=1e-6)
    tab = LR.tabela(pj, [pj.rodadas[(I.COMBOS["estatico"], "1a")]])
    assert tab[0].startswith("Slings") and sum(str(x[-1]).startswith("FROUXA") for x in tab[2]) == len(na_1a)


def test_gravar_reabrir_e_sap2000(tmp_path):
    m, P = _estrado()
    n, r = I.montar(m, _olhais(P), ["DEAD"], I.PACOTE, skl=1.25, linga={"tipo": "cinta", "d": 90, "wll": 3})
    arq = tmp_path / "ic.$2k"
    escrever_s2k(n, arq)
    m2 = ler_sap(arq)
    assert LG.lingas(m2) == r["lingas"] and all(m2.barras[f]["cabo"] for f in r["lingas"])
    d = m2.barras[r["lingas"][0]]["linga"]
    assert d["tipo"] == "cinta" and d["d"] == 90 and d["wll"] == 3
    assert LG.ea(d) == pytest.approx(3 * 9806.65 / 0.03)
    sap = tmp_path / "sap.$2k"
    escrever_s2k(n, sap, limpo=True)                       # SAP2000: sem tabelas próprias, com limite e a seção
    txt = sap.read_text(encoding="utf-8")
    assert LG.TABELA not in txt and f"SectionName={I.SECAO}" in txt.replace('"', "")
    bloco = txt.split(f'TABLE:  "{ST.TABELA}"')[1].split("\n\n")[0]
    assert sum("Compression=0" in x for x in bloco.splitlines()) == 4


def test_arquivo_antigo_com_lingas_de_perfil(tmp_path):
    """Antes de 22/dez as lingas eram barras redondas (IcLingas) sem marca: ao abrir viram lingas com o EA da seção
    (mesma rigidez), só tração."""
    m, P = _estrado()
    n, r = I.montar(m, _olhais(P), ["DEAD"], I.NORMAS[0], diametro=40)
    s = n.secoes[I.SECAO]
    n.materiais[I.SECAO]["E"] = 200000.0                         # como era: aço com E do aço
    for f in r["lingas"]:
        n.barras[f].pop("linga")
        n.barras[f].pop("cabo")
    arq = tmp_path / "antigo.$2k"
    escrever_s2k(n, arq)
    txt = arq.read_text(encoding="utf-8")
    assert LG.TABELA not in txt
    m2 = ler_sap(arq)
    assert LG.lingas(m2) == r["lingas"] and all(m2.barras[f]["cabo"] for f in r["lingas"])
    d = m2.barras[r["lingas"][0]]["linga"]
    assert d["d"] == pytest.approx(40) and LG.ea(d) == pytest.approx(s["Area"] * 200000.0)


def test_criterios_usam_a_mbl_da_linga():
    m, P = _estrado()
    n, r = I.montar(m, _olhais(P), ["DEAD"], I.PACOTE, linga={"tipo": "cabo", "d": 24, "mbl": 380})
    g = LG.completar_olhal(n, r["lingas"][0], IC.padrao_olhal())
    assert g["linga_mbl"] == 380 and g["linga_d"] == 24
    g2 = LG.completar_olhal(n, r["lingas"][0], dict(IC.padrao_olhal(), linga_mbl=500.0))
    assert g2["linga_mbl"] == 500.0                                # o dado do olhal prevalece
    assert LG.completar_olhal(n, r["lingas"][0], None) is None     # olhal sem dados continua sem dados


def test_lingas_fora_da_verificacao_de_perfis_e_memoria(tmp_path):
    m, P = _estrado()
    n, r = I.montar(m, _olhais(P), ["DEAD"], I.NORMAS[0])
    res = I.verificar(Projeto(tmp_path / "ic.$2k", tmp_path / "t", n), "interno")
    assert not set(res["barras"]) & set(r["lingas"])
    t = LG.tabela_memoria(n)
    assert t[0] == "Lingas" and t[2][0][1] == "Cabo de aço" and len(t[2]) == 1
    assert LG.tabela_memoria(m) is None
