"""Erros-14 (25/dez): perfil I fora da biblioteca do SAP2000 (paramétrico, VS/CS, catálogo fora da AISC16M) dimensionado
como o SAP2000 26 — perfil SOLDADO, como o U da erros-12. Antes o programa usava as regras do laminado, sem reduzir
as mesas esbeltas e sem a F4: razões até 19 % (AISC 360) e 38 % (ASD 89/API) ABAIXO das do SAP2000 (contra a
segurança).
- AISC 360-16/360-22: λr da mesa com kc (Tab. B4.1b caso 11) na F3 e na F6; mesas esbeltas na compressão (E7.1,
  λr = 0,64·√(kc·E/Fy), b = bf/2, c1 = 0,22, c2 = 1,49); alma não compacta pela F4 (Rpc, rt; F5 se esbelta).
- AISC ASD 1989 / API RP 2A (o SAP2000 dá à API o mesmo que à ASD 89): Fbx = F1-4 (Fy·(0,79 − 0,002·(bf/2tf)·
  √(Fy/kc))) ≤ 0,60·Fy·Qs com a mesa esbelta; Fb da FLT ≤ 0,60·Fy·Qs; Fby = F2-3 (também além de 95/√Fy) ≤
  0,60·Fy·Qs; Fa com Q = Qs (A-B5-11, sem o Qa da alma).
Valores do SAP2000 26 em erro_i_soldado_sap.json (pilares em balanço de 10 I paramétricos, curtos e longos).
Pc da AISC 360 (antes 0,05–0,2 % acima): c2 exato da Tab. E7.1 (erros-18, test_erro_aisc_c2_e7).
Fa do I10 (bf > d, antes 0,2 % acima): KL/r da torção (erros-18, test_erro_asd89_torcao_i)."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import secao_parametrica
from testes.bateria_sap_modelos import FIXO, _base, _combo

SAP = json.loads(Path(__file__).with_name("erro_i_soldado_sap.json").read_text(encoding="utf-8"))
SECS = [(300, 150, 8, 6), (300, 200, 6, 5), (400, 250, 5, 4), (250, 120, 10, 8), (500, 200, 8, 4),
        (200, 180, 4, 4), (350, 300, 6, 6), (300, 160, 6.3, 4.75), (450, 220, 7, 3.5), (250, 260, 6, 5)]
NORMA = {"AISC 360-16": ("AISC 360-16", "ASD"), "AISC 360-22": ("AISC 360-22", "ASD"),
         "AISC-ASD89": ("AISC ASD 1989", None), "API RP2A-WSD2014": ("API RP 2A-WSD", None)}


def modelo(H=1500.0, F=60.0, LAT=4.0):
    """Um pilar em balanço (base engastada) por I paramétrico, carga no topo (300·LAT, 200·LAT, −1000·F) N + PP."""
    m = _base()
    p = Padrao("P", 0.0)
    for k, (d, b, tf, tw) in enumerate(SECS):
        nm = f"I{k + 1}"
        m.secoes[nm] = secao_parametrica(nm, "I", "A36", d, b, tf, tw)
        a, c = NB.adicionar_no(m, k * 2000.0, 0, 0), NB.adicionar_no(m, k * 2000.0, 0, H)
        NB.adicionar_barra(m, a, c, nm)
        m.restricoes[a] = FIXO
        p.nos.append((c, np.array([300.0 * LAT, 200.0 * LAT, -1000.0 * F, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


@pytest.fixture(scope="module")
def of(tmp_path_factory):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    out = {}
    for caso in ("i_curtos", "i_longos"):
        s = SAP[caso]
        pasta = tmp_path_factory.mktemp(caso)
        pj = Projeto.abrir(escrever_s2k(modelo(s["H"], s["F"], s["LAT"]), pasta / "m.$2k"), pasta / "t")
        for cod, (norma, metodo) in NORMA.items():
            res = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo=metodo, combos=["C1"])
            out[caso, cod] = {pj.sap.nome_barra(f): r for f, r in res.items()}
    return out


@pytest.mark.parametrize("cod", ["AISC 360-16", "AISC 360-22"])
@pytest.mark.parametrize("caso", ["i_curtos", "i_longos"])
def test_aisc360_capacidades_e_razoes(of, caso, cod):
    for b, s in SAP[caso][cod].items():
        r = of[caso, cod][b]
        d = r["detalhes"]
        assert d["Mcx"] == pytest.approx(s["Mcx"], rel=1e-4), (b, "Mcx")
        assert d["Mcy"] == pytest.approx(s["Mcy"], rel=1e-4), (b, "Mcy")
        assert abs(d["Pc"]) == pytest.approx(s["Pc"], rel=1e-5), (b, "Pc")         # erros-18: c2 exato
        assert r["razao"] == pytest.approx(s["razao"], rel=1.5e-3), (b, "razão")   # antes até −19 %


@pytest.mark.parametrize("cod", ["AISC-ASD89", "API RP2A-WSD2014"])
@pytest.mark.parametrize("caso", ["i_curtos", "i_longos"])
def test_asd89_e_api_tensoes_e_razoes(of, caso, cod):
    for b, s in SAP[caso][cod].items():
        r = of[caso, cod][b]
        d = r["detalhes"]
        assert d["Fbx"] == pytest.approx(s["Fbx"], rel=2e-4), (b, "Fbx")
        assert d["Fby"] == pytest.approx(s["Fby"], rel=2e-4), (b, "Fby")
        tol = 2e-4                                                                  # I10: erros-18
        assert d["Fa"] == pytest.approx(s["Fa"], rel=tol), (b, "Fa")
        assert r["razao"] == pytest.approx(s["razao"], rel=max(tol, 5e-4)), (b, "razão")   # antes até −38 %


def test_i_da_biblioteca_continua_laminado():
    """W da biblioteca AISC16M do SAP2000 (FromFile): laminado, como antes."""
    from nucleo import modelador as M
    from nucleo.normas.aisc360_16 import Secao
    s = dict(M.secao_catalogo("W310X52", "A36"), SectionName="W310X52")
    assert not Secao.do_sap(s).soldado
    s = secao_parametrica("I3", "I", "A36", 400, 250, 5, 4)
    s["SectionName"] = "I3"
    assert Secao.do_sap(s).soldado


def test_passo_a_passo_com_as_contas_novas():
    """Passo a passo da AISC (F4 e mesas comprimidas) e da ASD 89 (Qs, F1-4) dá o que a verificação dá."""
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.passo.aisc import flambagem_aisc
    from nucleo.passo.nbr_asd import flambagem_asd

    class Doc:
        def __init__(self):
            self.t = []

        def par(self, txt, **_):
            self.t.append(txt)

        def eq(self, *a, **_):
            self.t.append(a)

    for k in (3, 5):
        d, bf, tf, tw = SECS[k - 1]
        s = secao_parametrica(f"I{k}", "I", "A36", d, bf, tf, tw)
        s["SectionName"] = f"I{k}"
        sec = Secao.do_sap(s)
        doc = Doc()
        out = flambagem_aisc(doc, sec, 199947.98, 0.3, 248.211, 1500.0, 1.0)
        assert out["Mcx"] == pytest.approx(SAP["i_curtos"]["AISC 360-16"][str(k)]["Mcx"], rel=0.02)
        assert any("F4" in str(x) for x in doc.t) == (k == 5)
        out = flambagem_asd(Doc(), sec, 199947.98, 0.3, 248.211, 1500.0, 1.0)
        ref = SAP["i_curtos"]["AISC-ASD89"][str(k)]
        assert out["Fbx"] == pytest.approx(ref["Fbx"], rel=2e-4)
        assert out["Fby"] == pytest.approx(ref["Fby"], rel=2e-4)
