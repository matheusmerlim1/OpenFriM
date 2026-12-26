"""Erros-21: HP, S, MC e C da biblioteca AISC16M na AISC 360-16 ASD e LRFD (e 360-22 ASD) × SAP2000 26
(pilares em balanço com flexão biaxial e vigas biapoiadas de 6 m com flambagem lateral).

Erro: a FLT elástica (F2-3) do perfil S saía 5,2 % (S310X52) e 5,6 % (S200X27.4) ABAIXO do SAP2000 — razão até
+5,5 %. O r_ts (F2-7) usava o Cw tabelado; o SAP2000 26 usa Cw = tf·bf³·h0²/24 (mesas retangulares) com o Iy da
tabela — SÓ no perfil S (mesas inclinadas: Cw tabelado 21–24 % maior que o das mesas retangulares); no W/HP ele usa
o Cw tabelado (test_razoes_sap: W200X26.6 com o das mesas daria razão 0,4 % acima). HP, MC e C (e os pilares S) já
batiam. Modelos em testes/bateria_sap_erros21.
Fica para decisão: Sx/Sy do catálogo (tabela AISC, arredondada) × S33/S22 da AISC16M (I/c): até ±1 % nos W/S/HP;
aqui 0,05 % no Mcy do S310X52 (1,6·Fy·Sy)."""
import json
import tempfile
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros21_sap.json").read_text(encoding="utf-8"))


def _of(m, metodo, norma="AISC 360-16"):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(m, Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        res = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo=metodo, combos=["C1"])
        return {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("metodo, norma, chave", [("ASD", "AISC 360-16", "perfis|ASD"),
                                                  ("LRFD", "AISC 360-16", "perfis|LRFD"),
                                                  ("ASD", "AISC 360-22", "perfis|ASD|360-22")])
def test_hp_s_mc_c_iguais_ao_sap(metodo, norma, chave):
    from testes.bateria_sap_erros21 import perfis
    of = _of(perfis(), metodo, norma)
    for fr, s in SAP["projeto"][chave].items():
        d = of[fr]["detalhes"]
        assert d["Mcx"] == pytest.approx(s["McMajor"], rel=2e-4), (fr, s["DesignSect"], d["Mcx"], s["McMajor"])
        # Sy do catálogo (tabela AISC, 63 600) × S22 da AISC16M (I22/(bf/2) = 63 566): 1,6·Fy·Sy 0,05 % acima
        assert d["Mcy"] == pytest.approx(s["McMinor"], rel=6e-4), fr
        assert abs(d["Pc"]) == pytest.approx(s["PcComp"], rel=2e-4), fr
        assert d["Cb"] == pytest.approx(s["Cb"], rel=1e-5), fr
        assert d["cortante"]["Vc2"] == pytest.approx(s["Vc2"], rel=2e-4), fr
        assert d["cortante"]["Vc3"] == pytest.approx(s["Vc3"], rel=2e-4), fr
        assert of[fr]["razao"] == pytest.approx(s["TotalRatio"], abs=2e-4), fr      # S: antes +5,5 %


class _Doc:
    """Documento de mentira: guarda o texto de cada chamada (par, eq, …)."""

    def __init__(self):
        self.linhas = []

    def __getattr__(self, nome):
        return lambda *a, **k: self.linhas.append(" ".join(map(str, a)))


S310 = dict(nome="S310X52", cw_mesas=True, forma="I/Wide Flange", d=305.0, bf=129.0, tf=13.8, tw=10.9, A=6580.0, Ix=9.49e7,
            Iy=4.1e6, J=4.37e5, Cw=8.67e10, Sx=622295.1, Sy=63565.89, Zx=7.31e5, Zy=1.11e5)


def test_so_o_perfil_s_da_biblioteca_usa_as_mesas():
    from nucleo.edicao.secoes import secao_catalogo
    from nucleo.normas.aisc_esbeltez import perfil_s
    assert perfil_s(secao_catalogo("S310X52", "A36"))
    assert perfil_s(dict(secao_catalogo("S200X27.4", "A36"), SectionName="V", Perfil="S200X27.4"))
    assert not perfil_s(secao_catalogo("W200X26.6", "A36")) and not perfil_s(secao_catalogo("HP250X85", "A36"))


def test_cw_da_flt_pelas_mesas():
    from nucleo.normas.aisc360_16 import Secao, cw_flt
    assert cw_flt(Secao(**S310), 291.2) == pytest.approx(13.8 * 129.0 ** 3 * 291.2 ** 2 / 24)
    assert cw_flt(Secao(**dict(S310, cw_mesas=False)), 291.2) == 8.67e10                      # W/HP: o tabelado
    u = Secao(nome="C250X30", forma="Channel", d=254.0, bf=69.6, tf=11.1, tw=9.63, Cw=1.53e10)
    assert cw_flt(u, 242.9) == 1.53e10                                            # U: o tabelado, como o SAP


def test_passo_a_passo_mostra_o_cw_usado():
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.passo.aisc import flambagem_aisc
    doc = _Doc()
    flambagem_aisc(doc, Secao(**S310), 200000.0, 0.3, 250.0, 6000.0, 1.136364)
    txt = "\n".join(doc.linhas)
    assert "C.w = t.f*b.f^3*h.0^2/24" in txt and "sqrt(4100000*" in txt.replace(" ", "")
