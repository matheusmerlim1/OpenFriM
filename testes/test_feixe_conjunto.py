"""Feixe de tubos em ação conjunta (decisão de projeto de 16/dez): tubos paralelos encostados presos por PA a cada
250 mm são UMA peça — inércia do conjunto com Steiner, W e Z correspondentes, PA verificada ao escorregamento pelo
fluxo V·Q/I × 250 mm (tipo "PA (feixe)"), equação (9) e AISC com as propriedades do conjunto; o feixe só somado fica
como opção (m.verificacao["FeixeConjunto"] = "Não")."""
import math

import pytest

from nucleo import abracadeiras as AB
from nucleo import andaime as A
from nucleo import feixe_conjunto as FC
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo import tubos_en12811 as TE
from nucleo.normas import aisc360_16 as AISC
from nucleo.projeto import Projeto

D, T = 48.3, 3.2
P = 1000.0                                          # N, na ponta do balanço


def _base():
    s = A.dados_tubo(D, T, 1)
    return s["Area"], s["I33"], s["Z33"]


def test_propriedades_tres_empilhados():
    """3 tubos em coluna (d2 = −50, 0, +50): I33 = 3·I0 + 2·A0·50², I22 = 3·I0, W33 = I33/(50 + D/2),
    Z33 = 3·Z0 + 2·A0·50, Q2 = A0·50 (corte entre o do meio e um da ponta)."""
    A0, I0, Z0 = _base()
    s = FC.propriedades(D, T, [(-50.0, 0.0), (0.0, 0.0), (50.0, 0.0)])
    assert s["Area"] == pytest.approx(3 * A0) and s["Tubos"] == 3 and FC.eh_conjunto(s)
    assert s["I33"] == pytest.approx(3 * I0 + 2 * A0 * 2500) and s["I22"] == pytest.approx(3 * I0)
    assert s["S33"] == pytest.approx(s["I33"] / (50 + D / 2)) and s["S22"] == pytest.approx(3 * I0 / (D / 2))
    assert s["Z33"] == pytest.approx(3 * Z0 + 100 * A0) and s["Q2"] == pytest.approx(50 * A0) and s["Q3"] == 0
    assert FC.offsets(s) == [(-50.0, 0.0), (0.0, 0.0), (50.0, 0.0)]
    s2 = FC.propriedades(D, T, [(10.0, 5.0), (60.0, 5.0)])            # fora do centroide: recentra
    assert FC.offsets(s2) == [(-25.0, 0.0), (25.0, 0.0)]


def _balanco(tmp_path, conjunto=True):
    """3 tubos empilhados na vertical (z = 0/50/100), 3 m em x, engastados em x = 0; P para baixo na ponta da linha."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", D, tw=T)
    for z in (0.0, 50.0, 100.0):
        a = M.adicionar_no(m, 0, 0, z)
        M.adicionar_barra(m, a, M.adicionar_no(m, 3000, 0, z), "T48")
        M.definir_apoio(m, a, M.APOIOS["Engaste"])
    if not conjunto:
        FC.definir(m, False)
    r = LT.ligar(m)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    ponta = next(n for n, c in m.juntas.items() if abs(c[0] - 3000) < 1)
    M.carga_nodal(m, "LIVE", ponta, (0, 0, -P, 0, 0, 0))
    M.definir_combinacao(m, "L", [("LIVE", 1.0)])
    return m, Projeto(tmp_path / "f.$2k", tmp_path / "t", m), r


def test_ligar_feixe_vertical_ganha_inercia_grande(tmp_path):
    A0, I0, _ = _base()
    m, _, r = _balanco(tmp_path)
    assert len(r["feixes"]) == 1 and r["feixes"][0][1] == 3
    s = m.secoes[m.barras[r["feixes"][0][0][0]]["secao"]]
    assert FC.eh_conjunto(s) and s["I33"] == pytest.approx(3 * I0 + 2 * A0 * 2500) and s["I22"] == pytest.approx(3 * I0)
    m2, _, r2 = _balanco(tmp_path, conjunto=False)                     # opção de comparação: só somado
    s2 = m2.secoes[m2.barras[r2["feixes"][0][0][0]]["secao"]]
    assert s2["SectionName"] == "TUBO 48.3x3.2 x3-A36" and not FC.eh_conjunto(s2) and s2["I33"] == pytest.approx(3 * I0)


def test_pa_do_feixe_conta_a_mao(tmp_path):
    """V2 = P em todo o balanço → força numa PA = γF·P·Q2/I33·250 mm; razão = isso / (15/1,1)."""
    m, p, r = _balanco(tmp_path)
    s = m.secoes[m.barras[r["feixes"][0][0][0]]["secao"]]
    res = AB.verificar(p, ["L"])
    pa = [x for x in res["abracadeiras"] if x["tipo"] == FC.TIPO]
    assert pa and AB.TIPOS[FC.TIPO] == "PA (feixe)"
    esperado = 1.5 * (P / 1e3) * s["Q2"] / s["I33"] * 250.0
    x = max(pa, key=lambda x: x["razao"])
    assert x["Ed"]["Fs1"] == pytest.approx(esperado, rel=1e-3) and x["razao"] == pytest.approx(esperado / (15 / 1.1), rel=1e-3)
    nome, cols, lin = AB.tabela(res)
    assert any(ln[1] == "PA (feixe)" for ln in lin)
    _, p2, _ = _balanco(tmp_path / "s", conjunto=False)
    with pytest.raises(ValueError, match="nenhuma abraçadeira"):        # só somado: o feixe não tem PA verificada
        AB.verificar(p2, ["L"])


def test_equacao_9_usa_o_tubo_mais_solicitado_do_conjunto():
    A0, I0, _ = _base()
    s = FC.propriedades(D, T, [(-50.0, 0.0), (0.0, 0.0), (50.0, 0.0)])
    sec = {"D": D, "t": T, "fy": 235.0, "n": 3, "secao": "x", "conjunto": s}
    r = {"P": 0.0, "M2": 0.0, "M3": 1.0, "V2": 0.0, "V3": 0.0}                  # 1 kN·m no eixo forte
    v = TE.avaliar_linha(r, sec)
    N = 1.5 * A0 * 1e6 * 50 / s["I33"]
    Mk = 1.5 * 1e6 * I0 / s["I33"]
    assert v["N"] == pytest.approx(-N) and v["M"] == pytest.approx(Mk)
    sem = TE.avaliar_linha(r, {**sec, "conjunto": None})                        # só somado: M/3, N = 0
    assert sem["M"] == pytest.approx(1.5e6 / 3) and sem["N"] == 0 and v["razao"] < sem["razao"]


def test_aisc_usa_cada_eixo_do_conjunto():
    s = FC.propriedades(D, T, [(-50.0, 0.0), (0.0, 0.0), (50.0, 0.0)])
    s["SectionName"] = "F"
    sec = AISC.Secao.do_sap(s)
    assert sec.conjunto and sec.Zx == pytest.approx(s["Z33"]) and sec.Zy == pytest.approx(s["Z22"])
    Mny, _ = AISC.flexao_fraca(sec, 200000.0, 250.0)
    Mnx, _ = AISC.flexao_forte(sec, 200000.0, 77000.0, 250.0, 1000.0, 1.0)
    assert Mny == pytest.approx(250 * s["Z22"]) and Mnx == pytest.approx(250 * s["Z33"])
    est = {"c": [{"x": 0.0, "P": 0.0, "V2": 0.0, "V3": 0.0, "T": 0.0, "M2": 1e6, "M3": 0.0}]}
    r = AISC.verificar_barra(sec, 200000.0, 0.3, 250.0, 1000.0, est)
    assert r.razao == pytest.approx(1e6 / (Mny / 1.67))                         # M2 contra o eixo fraco
    tubo = AISC.Secao.do_sap({**A.dados_tubo(D, T, 1), "SectionName": "T"})
    assert not tubo.conjunto


def test_secao_do_conjunto_volta_igual_do_arquivo(tmp_path):
    m, p, r = _balanco(tmp_path)
    nome = m.barras[r["feixes"][0][0][0]]["secao"]
    p.salvar(tmp_path / "g.$2k")
    m2 = Projeto.abrir(tmp_path / "g.$2k", tmp_path / "t2").sap
    s, s2 = m.secoes[nome], m2.secoes[nome]
    assert FC.eh_conjunto(s2) and FC.offsets(s2) == FC.offsets(s)
    for k in ("I33", "I22", "S33", "Z33", "Q2"):
        assert float(s2[k]) == pytest.approx(s[k], rel=1e-6)
    FC.definir(m2, False)
    m2.arquivo = str(tmp_path / "h.$2k")
    Projeto(tmp_path / "h.$2k", tmp_path / "t3", m2).salvar(tmp_path / "h.$2k")
    assert not FC.ativo(Projeto.abrir(tmp_path / "h.$2k", tmp_path / "t4").sap)


def test_hipotese_na_referencia_e_memoria():
    assert "250 mm" in FC.HIPOTESE and "uma peça única" in FC.HIPOTESE
    from nucleo import referencia_en12811 as R

    class Doc:
        def __init__(self):
            self.txt = []

        def __getattr__(self, nome):
            return lambda *a, **k: self.txt.append(" ".join(str(x) for x in a))
    d = Doc()
    R.conteudo(d)
    assert any(FC.HIPOTESE in t for t in d.txt)
    assert math.isfinite(FC.forca_pa(FC.propriedades(D, T, [(0.0, 0.0), (0.0, 50.0)]), 0.0, 1.0))


def test_vista_3d_desenha_cada_tubo_no_lugar():
    from nucleo import perfil_3d as P3
    s = FC.propriedades(D, T, [(-50.0, 0.0), (0.0, 0.0), (50.0, 0.0)])
    aneis = P3.aneis_3d((0, 0, 0), (1000, 0, 0), s)
    centros = sorted({round(float(a[:, 2].mean()), 1) for a in aneis})
    assert centros == [-50.0, 0.0, 50.0] and all(abs(float(a[:, 1].mean())) < 1e-6 for a in aneis)
