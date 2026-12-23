"""Pacote de içamento "DNV-ST-N001 + AISC 360-16 LRFD (completo)" (21/dez): contas do Anexo P, 16.4/16.5, B1 do
Apêndice 8 e soldas J2/AWS conferidas à mão; verificações sozinhas × em conjunto; IcCriterios no .$2k; memória e
Referência."""
import math
import zipfile

import pytest

from nucleo import icamento as I
from nucleo import icamento_criterios as C
from nucleo import icamento_olhal as OL
from nucleo import icamento_rigging as RG
from nucleo import icamento_soldas as SD
from nucleo.conversor_sap import ler_sap
from nucleo.projeto import Projeto
from testes.test_fadiga_icamento import _estrado

G = dict(C.padrao_olhal(), tpl=30.0, Rpl=80.0, DH=56.0, Dpin=53.0, h=40.0, fy=345.0, Lb=300.0, hb=150.0)


# ---- contas à mão ------------------------------------------------------------------------------------------------
def test_olhal_anexo_p_a_mao():
    c = OL.cargas(100e3, G, 1.30)
    assert c["Fd"] == pytest.approx(100e3 * 1.3 * 1.3) and c["Fdl"] == pytest.approx(0.03 * 169e3)   # 16.9.3.1
    assert c["delta"] == pytest.approx(4 * 0.03 * 40 / 30 + 1)
    lim = 345 / 1.15
    m = OL.mancal(c["Fd"], G, c["delta"])                         # 53/56 = 0,946 < 0,96 → P.2.7.2
    assert m["eq"] == "P.2.7.2"
    assert m["exigida"] == pytest.approx(0.18 * math.sqrt(169e3 * (1 / 53 - 1 / 56) * 200000 / 30))
    assert m["uf"] == pytest.approx(m["exigida"] / lim)
    a = OL.arrancamento(c["Fd"], G)                               # 1,7·Fd/((2·80 − 56)·30) = 92,08 MPa
    assert a["exigida"] == pytest.approx(1.7 * 169e3 / (104 * 30)) and a["uf"] == pytest.approx(92.083 / lim, 1e-4)
    g2 = dict(G, Dpin=55.0, tch=10.0, Rch=60.0, wch=8.0, nu=10.0)
    c2 = OL.cargas(100e3, g2, 1.30)
    assert c2["Fdl"] == pytest.approx(169e3 * math.sin(math.radians(10)))
    t = 50.0
    d2 = 4 * math.tan(math.radians(10)) * 40 / t + 1
    assert c2["delta"] == pytest.approx(d2)
    m2 = OL.mancal(c2["Fd"], g2, d2)                              # 55/56 ≥ 0,96 → P.2.7.3, β' = δ − 0,3 se δ > 1,3
    assert m2["eq"] == "P.2.7.3" and m2["beta"] == pytest.approx(max(1.0, d2 - 0.3))
    assert OL.rpad(g2) == pytest.approx((80 * 30 + 2 * 60 * 10) / t)
    r = OL.solda_reforco(c2["Fd"], g2, d2)
    assert r["exigida"] == pytest.approx(c2["Fd"] * 10 / (1.5 * t * 120 * 8 / math.sqrt(2)) * d2)
    req = dict(OL.requisitos(dict(G, manilha_b=48.0)))
    assert req["Raio externo ≥ Ø do furo (P.2.4.2)"] == pytest.approx(56 / 80)
    assert any(u == pytest.approx(0.75 * 48 / 30) for u in req.values())


def test_base_do_olhal_h1_1_e_solda_a_mao():
    b = OL.base(169e3, 5070.0, 60.0, G)
    P, V = 169e3 * math.sin(math.radians(60)), 169e3 * math.cos(math.radians(60))
    assert b["P"] == pytest.approx(P) and b["Mx"] == pytest.approx(V * 150) and b["My"] == pytest.approx(5070 * 190)
    # F11.2(b): Lb·d/t² = 150·300/30² = 50 > 0,08·E/Fy = 46,4 → Mn = (1,52 − 0,274·50·Fy/E)·My < Mp
    My = 345 * 30 * 300 ** 2 / 6
    assert b["eq_f"] == "F11.2(b)"
    Pc, Mcx, Mcy = 0.9 * 345 * 9000, 0.9 * (1.52 - 0.274 * 50 * 345 / 200000) * My, 0.9 * 345 * 300 * 30 ** 2 / 4
    a = P / Pc
    h1 = a + 8 / 9 * (V * 150 / Mcx + 5070 * 190 / Mcy) if a >= 0.2 else a / 2 + V * 150 / Mcx + 5070 * 190 / Mcy
    assert b["h1"] == pytest.approx(h1) and b["uf_v"] == pytest.approx(math.hypot(V, 5070) / (0.6 * 345 * 9000))
    s = SD.solda_base(b, dict(G, solda_base="filete", wb=10.0, fexx=482.0))
    fn = P / 600 + V * 150 / (300 ** 2 / 3) + 5070 * 190 / (300 * 30)
    f = math.hypot(fn, math.hypot(V, 5070) / 600)
    assert s["f"] == pytest.approx(f) and s["cap"] == pytest.approx(0.75 * 0.6 * 482 * 10 / math.sqrt(2))
    assert s["min"] == 8.0                                                  # AWS Tab. 7.7: > 20 mm → 8 mm
    assert SD.solda_base(b, dict(G, solda_base="penetracao"))["uf"] == b["uf"]   # metal-base governa
    assert [SD.filete_minimo(t) for t in (5, 10, 16, 25)] == [3.0, 5.0, 6.0, 8.0]
    assert SD.filete_maximo_borda(5) == 5 and SD.filete_maximo_borda(12) == 10


def test_linga_e_manilha_16_4_16_5_a_mao():
    assert RG.gama_b(80, 20) == pytest.approx(4 / 3) and RG.gama_b(20, 20) == pytest.approx(2.0)   # Tab. 16-4
    assert math.isinf(RG.gama_b(10, 20))                                    # 16.4.8.5
    g = {"linga_d": 20, "linga_D": 80, "gama_s": 1.25, "linga_mbl": 300, "manilha_wll": 8.5, "manilha_mbl": 400}
    r = RG.verificar(50e3, 1.2, 1.1, 60, g)
    gsf = max(1.3 * 1.3 * (4 / 3) * 1.0 * 1.5, 2.3 * 4 / 3)
    assert r["gama_sf"] == pytest.approx(gsf) and r["FSD"] == pytest.approx(66e3)
    assert r["uf_linga"] == pytest.approx(66e3 * gsf / 300e3)
    assert r["uf_manilha_est"] == pytest.approx(55e3 / (8.5 * 9806.65))
    assert r["uf_manilha_din"] == pytest.approx(66e3 / min(8.5 * 9806.65 * 1.2, 400e3 / 3))
    assert RG.verificar(50e3, 1.2, 1.1, 60, {})["uf_linga"] is None        # MBL não informada


def test_b1_apendice_8_a_mao():
    from nucleo.icamento_barras import b1
    from nucleo.normas.aisc360_16 import Secao
    sec = Secao("X", "I/Wide Flange", 300, A=5000.0, Ix=8e7, Iy=1e7)
    pts = [{"x": 0, "P": -200e3, "V2": 0.0, "V3": 0.0, "M3": 10e6, "M2": 0.0},
           {"x": 3000, "P": -200e3, "V2": 0.0, "V3": 0.0, "M3": 10e6, "M2": 0.0}]   # curvatura simples, sem carga
    r = b1(sec, 200000, 345, 3000, pts)
    Pe1 = math.pi ** 2 * 0.8 * 200000 * 8e7 / 3000 ** 2                    # τb = 1 (200/1725 < 0,5)
    assert r["Cmx"] == pytest.approx(1.0) and r["B1x"] == pytest.approx(1 / (1 - 200e3 / Pe1))
    pts[1]["M3"] = -10e6                                                   # curvatura reversa M1/M2 = +1 → Cm 0,2
    assert b1(sec, 200000, 345, 3000, pts)["Cmx"] == pytest.approx(0.2)
    assert b1(sec, 200000, 345, 3000, pts)["B1x"] == 1.0
    pts = [dict(p, P=10e3) for p in pts]
    assert b1(sec, 200000, 345, 3000, pts)["B1x"] == 1.0                   # tração: B1 = 1


def test_corrosao_da_parede_do_tubo():
    from nucleo.edicao.secoes import secao_parametrica
    from nucleo.icamento_barras import secao_corroida
    s = secao_parametrica("T", "Pipe", "A36", 168.3, tw=7.1)
    r = secao_corroida(s, 1.0, "internas")
    assert r["Area"] == pytest.approx(math.pi / 4 * (168.3 ** 2 - (168.3 - 2 * 6.1) ** 2), rel=1e-6)
    assert secao_corroida(s, 1.0, "todas")["t3"] == pytest.approx(166.3)
    assert secao_corroida(s, 1.0, "nenhuma") is s


# ---- opções, critérios, verificação ------------------------------------------------------------------------------
def _modelo(tmp_path, op=None):
    m, P = _estrado()
    ol = [P[(0, 0)], P[(6000, 0)], P[(0, 4000)], P[(6000, 4000)]]
    n, r = I.montar(m, ol, ["DEAD"], I.PACOTE, skl=1.25)
    geo = dict(C.padrao_olhal(), manilha_wll=8.5, linga_mbl=300.0, linga_d=20.0)
    C.definir_opcoes(n, dict({"olhais_geo": {"*": geo}}, **(op or {})))
    return Projeto(tmp_path / "ic.$2k", tmp_path / "t", n), r


def test_pacote_nas_normas_e_fatores():
    assert I.PACOTE in I.NORMAS and I.NORMAS[2] == "DNV-ST-N001 Sec. 16" and C.PACOTE == I.PACOTE
    f = I.fatores(I.PACOTE, 500 * I.G, "Offshore", 1.25)
    assert f["geral"] == pytest.approx(1.3 * 1.2 * 1.25) and f["ponto"] == pytest.approx(1.3 * 1.2 * 1.25 * 1.3)
    t = dict(C.criterios_tabela({"corrosao_mm": 1.5, "distancia_gc": 750}))
    assert "1,5 mm por face interna" in t["Corrosão"] and "0,75 m" in t["Fator de consequência γc"]
    assert "UF ≤ 1,00" in t["Aceitação"] and "Tab. 16-5" in t["Fator de consequência γc"]
    assert "16.4" in C.PACOTE + repr(C.criterios_tabela(None)) and set(C.ESCOLHAS_OLHAL) == {"solda_base"}


def test_separado_e_em_conjunto(tmp_path):
    p, r = _modelo(tmp_path)
    tudo = C.verificar(p)
    assert set(tudo["verificacoes"]) == set(C.VERIFICACOES)
    assert tudo["daf"] == pytest.approx(r["fatores"]["daf"]) and tudo["skl"] == pytest.approx(1.25)
    for k in C.VERIFICACOES:                                              # cada uma sozinha = a mesma do conjunto
        so = C.verificar(p, {"verificacoes": [k], "olhais_geo": C.opcoes(p.sap)["olhais_geo"]})
        assert list(so["verificacoes"]) == [k]
        assert so["verificacoes"][k]["razao_max"] == pytest.approx(tudo["verificacoes"][k]["razao_max"])
    v = tudo["verificacoes"]
    assert v["tracao"]["atende"] and v["tracao"]["razao_max"] == 0.0
    assert set(tudo["barras"]) == set(range(1, 8)) and tudo["barras"][1]["norma"] == "AISC 360-16"
    assert tudo["barras"][1]["detalhes"]["gama_c"] == 1.15                 # barra que chega ao olhal
    assert tudo["barras"][6]["detalhes"]["gama_c"] == 1.0                  # transversal do meio, a 3 m dos olhais
    # olhal sem dados de acessório: lingas não atendem (MBL/WLL ausentes não passam em silêncio)
    p2, _ = _modelo(tmp_path / "b", {"olhais_geo": {}})
    v2 = C.verificar(p2, {"verificacoes": ["olhais", "lingas"]})
    assert not v2["atende"] and any("sem dados" in a for a in v2["avisos"])
    # 21/dez: sem dados ≠ ∞ / NÃO ATENDE — fica "SEM DADOS", fora do UF máximo
    for k in ("olhais", "lingas"):
        x = v2["verificacoes"][k]
        assert x["sem_dados"] and C.situacao(x) == "SEM DADOS" and not math.isinf(x["razao_max"])
    assert v2["sem_dados"] and C.situacao(v2) == "SEM DADOS" and not math.isinf(v2["razao_max"])


def test_gama_c_pela_distancia(tmp_path):
    p, _ = _modelo(tmp_path)
    perto = C.verificar(p, dict(C.opcoes(p.sap), verificacoes=["barras"], distancia_gc=1e6))
    assert {b["detalhes"]["gama_c"] for b in perto["barras"].values()} == {1.15}
    longe = C.verificar(p, dict(C.opcoes(p.sap), verificacoes=["barras"], distancia_gc=0.0))
    assert longe["barras"][6]["razao"] < perto["barras"][6]["razao"]


def test_opcoes_no_2k_com_aspas_e_espacos(tmp_path):
    p, _ = _modelo(tmp_path)
    op = dict(C.opcoes(p.sap), verificacoes=["olhais", "tracao"], corrosao_mm=2.0, corrosao_faces="todas")
    op["olhais_geo"]["nó \"A\" 1"] = dict(C.padrao_olhal(), solda_base="filete")
    C.definir_opcoes(p.sap, op)
    assert '"' not in p.sap.verificacao["IcCriterios"] and " " not in p.sap.verificacao["IcCriterios"]
    p.salvar(tmp_path / "ic.$2k")
    lido = C.opcoes(ler_sap(tmp_path / "ic.$2k"))
    assert lido == C.completar(op) and I.config(ler_sap(tmp_path / "ic.$2k")) is not None


# ---- memória e Referência ----------------------------------------------------------------------------------------
def test_secao_da_memoria_e_caminho_antigo(tmp_path):
    from nucleo.memoria_calculo.documento import _Doc, _Numero
    from nucleo.memoria_calculo.secao_verificacao import complementares
    p, _ = _modelo(tmp_path)
    res = C.verificar(p)
    doc, num = _Doc("t", "MC-1"), _Numero()
    resumo = complementares(doc, num, p, {}, {"icamento_res": res, "verificacoes_off": ["chumbadores"]})
    assert [x[0] for x in resumo][:2] == ["Içamento — Barras", "Içamento — Olhais"]
    doc.d.save(tmp_path / "m.docx")
    xml = zipfile.ZipFile(tmp_path / "m.docx").read("word/document.xml").decode("utf-8")
    for txt in ("códigos e critérios adotados", "Tab. 16-5", "UF máximo", "ATENDE", "P.2.8", "16.4.2.1"):
        assert txt in xml, txt
    velho = I.verificar(p, "interno")                                     # formato antigo continua
    doc2, num2 = _Doc("t", "MC-1"), _Numero()
    complementares(doc2, num2, p, {}, {"icamento_res": velho, "verificacoes_off": ["chumbadores"]})
    doc2.d.save(tmp_path / "v.docx")
    assert "lingas e pontos de içamento" in zipfile.ZipFile(tmp_path / "v.docx").read("word/document.xml").decode()


def test_topico_da_referencia(tmp_path):
    from nucleo.referencia import html_topico, topicos
    assert C.TOPICO in topicos()
    h = html_topico(C.TOPICO)
    for txt in ("Códigos e critérios adotados", "P.2.8.1", "16.4.3.1", "A-8-3", "Tab. 7.7", "1,15"):
        assert txt in h, txt
    p, _ = _modelo(tmp_path, {"corrosao_mm": 2.5})
    assert "2,5 mm por face interna" in html_topico(C.TOPICO, p)


def test_relatorio_sem_dados_nao_vira_infinito():
    """Regressão (21/dez, basket): olhal sem geometria saía "UF máximo = ∞ — NÃO ATENDE" no relatório e no resumo."""
    from nucleo.memoria_calculo import secao_icamento as SI
    from nucleo.memoria_calculo.documento import _Doc
    from nucleo.icamento_tabelas import SEM
    ver = {"olhais": C._entrada("olhais", ["Olhal", "UF"], [["1", SEM], ["2", SEM]], ""),
           "tracao": C._entrada("tracao", ["Linga", "UF"], [["9", 0.0]], ""),
           "lingas": C._entrada("lingas", ["Linga", "MBL", "UF"], [["9", SEM, 0.4], ["8", 10.0, 0.5]], "")}
    d = _Doc("x", "MC")
    resumo = SI.escrever(d, None, None, {"verificacoes": ver, "criterios": [["Item", "x"]]})
    txt = "\n".join(p.text for p in d.d.paragraphs)
    assert "∞" not in txt and "SEM DADOS — geometria/acessórios não informados: 1, 2." in txt
    assert "UF máximo = 0,500 — SEM DADOS" in txt and "(não verificados): 9." in txt
    assert [r[-1] for r in resumo] == ["SEM DADOS", "ATENDE", "SEM DADOS"]
    assert [r[1] for r in resumo] == ["–", "0,000", "0,500"]


def test_daf_antigo_gravado_no_modelo_gera_aviso(tmp_path):
    """22/dez: modelo de içamento montado com o DAF antigo (1,30 fixo até 100 t) avisa para gerar de novo."""
    p, r = _modelo(tmp_path)
    assert not any("DAF gravado" in a for a in C.verificar(p, {"verificacoes": ["tracao"]})["avisos"])
    p.sap.verificacao["IcDAF"] = "1.3"
    v = C.verificar(p, {"verificacoes": ["tracao"]})
    assert v["daf"] == pytest.approx(1.3)
    assert any("DAF gravado" in a and "gere o modelo de içamento de novo" in a for a in v["avisos"])

