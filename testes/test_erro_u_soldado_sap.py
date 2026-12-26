"""Erros-12 (25/dez): U fora da biblioteca do SAP2000 dimensionado como o SAP2000 26 — perfil SOLDADO.

O SAP2000 trata todo U que não vem da biblioteca AISC16M (paramétrico, catálogo fora dela, Ue do SOLIDWORKS…) como
perfil soldado nas esbeltezes das mesas; o programa usava as do laminado e não reduzia as mesas na compressão:
- AISC 360-16/360-22: λr da mesa na flexão 0,95·√(kc·E/0,7Fy) (Tab. B4.1b caso 11) no eixo forte (F3) e no fraco
  (F6) — Ue 300 × 85: 23,1 × 28,4; razões do Ue 10–15 % abaixo das do SAP2000; mesas esbeltas na compressão (E7.1,
  λr = 0,64·√(kc·E/Fy), c1 = 0,22, c2 = 1,49): Pc até 50 % ACIMA do SAP2000 (contra a segurança);
- AISC ASD 1989 / API RP 2A: Qs do Apêndice B5 (soldado: 1,293 − 0,00309·(b/t)·√(Fy/kc)…) nas tensões de flexão e no
  Fa (A-B5-11), e a flambagem por flexo-torção do U no K·L/r (Fa até 100 % acima; U paramétrico da treliça da
  erros-11: KL/r 63,8 × 65,0 — era a flexo-torção).
U da biblioteca continua laminado (como no SAP2000); NBR 8800/14762 (galpão do usuário) não mudam.
Valores do SAP2000 26 em erro_u_soldado_sap.json (pilares em balanço de 12 U paramétricos, curtos e longos)."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import secao_parametrica
from testes.bateria_sap_modelos import FIXO, _base, _combo

SAP = json.loads(Path(__file__).with_name("erro_u_soldado_sap.json").read_text(encoding="utf-8"))
SECS = [(300, 85, 4.76, 4.76), (150, 60, 2.65, 2.65), (200, 75, 3, 3), (200, 75, 5, 3), (200, 75, 3, 5),
        (250, 100, 4, 2), (120, 50, 6, 6), (300, 100, 3.5, 3.5), (400, 80, 3, 2.5), (100, 40, 2, 2),
        (200, 90, 6, 4), (250, 70, 2.5, 3)]
NORMA = {"AISC 360-16": ("AISC 360-16", "ASD"), "AISC 360-22": ("AISC 360-22", "ASD"),
         "AISC-ASD89": ("AISC ASD 1989", None), "API RP2A-WSD2014": ("API RP 2A-WSD", None)}


def modelo(H=3000.0, F=1.0, LAT=1.0):
    """Um pilar em balanço (base engastada) por U paramétrico, carga no topo (300·LAT, 200·LAT, −1000·F) N + PP."""
    m = _base()
    p = Padrao("P", 0.0)
    for k, (d, b, tf, tw) in enumerate(SECS):
        nm = f"U{k + 1}"
        m.secoes[nm] = secao_parametrica(nm, "C", "A36", d, b, tf, tw)
        a, c = NB.adicionar_no(m, k * 2000.0, 0, 0), NB.adicionar_no(m, k * 2000.0, 0, H)
        NB.adicionar_barra(m, a, c, nm)
        m.restricoes[a] = FIXO
        p.nos.append((c, np.array([300.0 * LAT, 200.0 * LAT, -1000.0 * F, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def _verificar(m, pasta, codigo):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, pasta / "m.$2k"), pasta / "t")
    norma, metodo = NORMA[codigo]
    res = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo=metodo, combos=["C1"])
    return {pj.sap.nome_barra(f): r for f, r in res.items() if r.get("razao") is not None}


@pytest.fixture(scope="module")
def of(tmp_path_factory):
    """{(caso, código): {barra: resultado}} — uma verificação por modelo e código."""
    out = {}
    for caso in ("longos", "curtos"):
        s = SAP[caso]
        for cod in NORMA:
            if cod in s:
                out[caso, cod] = _verificar(modelo(s["H"], s["F"], s["LAT"]), tmp_path_factory.mktemp(caso), cod)
    return out


@pytest.mark.parametrize("caso", ["longos", "curtos"])
def test_capacidades_aisc360_iguais_ao_sap2000(of, caso):
    for b, s in SAP[caso]["AISC 360-16"].items():
        d = of[caso, "AISC 360-16"][b]["detalhes"]
        assert abs(d["Pc"]) == pytest.approx(s["Pc"], rel=0.003), (b, "Pc")     # mesas e alma: ≤ 0,25 %
        assert d["Mcx"] == pytest.approx(s["Mcx"], rel=1e-4) and d["Mcy"] == pytest.approx(s["Mcy"], rel=1e-4), b


@pytest.mark.parametrize("caso", ["longos", "curtos"])
def test_tensoes_asd89_iguais_ao_sap2000(of, caso):
    for b, s in SAP[caso]["AISC-ASD89"].items():
        d = of[caso, "AISC-ASD89"][b]["detalhes"]
        for k in ("Fa", "Fbx", "Fby"):
            assert d[k] == pytest.approx(s[k], rel=1e-3), (b, k, d[k], s[k])


@pytest.mark.parametrize("caso,codigo", [("longos", "AISC 360-16"), ("longos", "AISC-ASD89"), ("curtos", "AISC 360-16"),
                                         ("curtos", "AISC 360-22"), ("curtos", "AISC-ASD89"),
                                         ("curtos", "API RP2A-WSD2014")])
def test_razoes_iguais_ao_sap2000(of, caso, codigo):
    sap = {b: v["razao"] for b, v in SAP[caso][codigo].items() if v.get("razao") is not None}
    esc = max(sap.values())
    for b, r in sap.items():
        assert abs(float(of[caso, codigo][b]["razao"]) - r) / esc < 0.002, (b, of[caso, codigo][b]["razao"], r)


def test_u_da_biblioteca_continua_laminado():
    from nucleo.edicao.secoes import secao_catalogo
    from nucleo.normas.aisc360_16 import Secao, lr_mesa
    from nucleo.sap.props_sap import de_projeto
    lam = Secao.do_sap(de_projeto(secao_catalogo("C150X12.2", "A36"), "C150X12.2"))
    sol = Secao.do_sap(de_projeto(secao_catalogo("UPN200", "A36"), "UPN200"))
    par = Secao.do_sap(secao_parametrica("U 4 x 1/8", "C", "A36", 101.6, 38.1, 3.175, 3.175))
    assert not lam.soldado and sol.soldado and par.soldado
    assert lr_mesa(lam, 200000.0, 250.0) == pytest.approx((200000.0 / 250.0) ** 0.5)


def test_galpao_nbr_nao_muda(tmp_path, monkeypatch):
    """Não regressão: U de seção própria (como os do galpão: U 4 x 1/8 e U 3 x 1/8) verificado pela NBR 8800 +
    NBR 14762 — as mesmas razões com o U soldado e com o laminado de antes."""
    from testes.bateria_sap_modelos import trelica_u
    from nucleo.normas import aisc_esbeltez as AE
    from nucleo.normas import aisc360_16 as A

    def galpao():
        m = trelica_u(10, 10)
        for k, (d, b, t) in {"BS": (101.6, 50.8, 3.175), "AL": (76.2, 38.1, 3.175)}.items():
            m.secoes[k] = secao_parametrica("U 4 x 1/8" if k == "BS" else "U 3 x 1/8", "C", "A36", d, b, t, t)
            m.secoes[k]["SectionName"] = k
        return m
    NORMA["NBR"] = ("NBR 8800 + NBR 14762", None)
    try:
        depois = _verificar(galpao(), tmp_path / "d", "NBR")
        monkeypatch.setattr(A, "_laminado", lambda s: True)
        monkeypatch.setattr(AE, "_laminado", lambda s: True)
        antes = _verificar(galpao(), tmp_path / "a", "NBR")
        aisc = _verificar(galpao(), tmp_path / "x", "AISC 360-16")
    finally:
        NORMA.pop("NBR")
    assert depois and {b: r["razao"] for b, r in depois.items()} == {b: r["razao"] for b, r in antes.items()}
    assert aisc                                                   # a AISC lê o mesmo modelo sem erro


def test_lote_igual_a_norma_inteira(tmp_path):
    """O lote (preparar_lote) e a verificar_barra dão a mesma razão no U soldado (ASD 89 e AISC 360-16)."""
    from nucleo.normas import NORMAS
    s = SAP["curtos"]
    for cod in ("AISC-ASD89", "AISC 360-16"):
        norma = NORMA[cod][0]
        com = _verificar(modelo(s["H"], s["F"], s["LAT"]), tmp_path / f"c{cod[:4]}", cod)
        orig = NORMAS[norma]["lote"]
        try:
            NORMAS[norma]["lote"] = (None, None)
            sem = _verificar(modelo(s["H"], s["F"], s["LAT"]), tmp_path / f"s{cod[:4]}", cod)
        finally:
            NORMAS[norma]["lote"] = orig
        for b in com:
            assert com[b]["razao"] == pytest.approx(sem[b]["razao"], rel=1e-12), (cod, b)


def test_passo_a_passo_mostra_o_soldado(tmp_path):
    """O passo a passo usa as mesmas contas (mesas esbeltas na compressão, λr do soldado, Qs e flexo-torção)."""
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.normas import asd89
    from nucleo.passo.aisc import flambagem_aisc
    from nucleo.passo.nbr_asd import flambagem_asd

    class Doc:
        def __init__(self):
            self.t = []

        def par(self, s, **_):
            self.t.append(s)

        def __getattr__(self, _):
            return lambda *a, **k: self.t.append(" ".join(map(str, a)))
    sec = Secao.do_sap(secao_parametrica("U3", "C", "A36", 200, 75, 3, 3))
    d = Doc()
    flambagem_aisc(d, sec, 200000.0, 0.3, 248.2113, 1000.0, 1.0)
    assert any("0.95*sqrt(k.c*E/(0.7*F.y))" in x for x in d.t) and any("0.64*sqrt(k.c*E/F.y)" in x for x in d.t)
    d = Doc()
    out = flambagem_asd(d, sec, 200000.0, 0.3, 248.2113, 1000.0, 1.0)
    klr = asd89.klr_u(sec, 200000.0, 0.3, 1000.0)
    assert out["Fa"] == pytest.approx(asd89.fa_aisc(200000.0, 248.2113, klr, asd89.qs_u(sec, 248.2113))[0])
    assert out["Fby"] == pytest.approx(0.6 * 248.2113 * asd89.qs_u(sec, 248.2113)) and asd89.qs_u(sec, 248.2113) < 1
