"""Chapa / Área unificadas (16/dez, como os Contornos selecionados do SOLIDWORKS): a chapa sai de um esboço OU de
barras clicadas; as linhas do esboço no plano das barras partem as regiões (quadro + retângulo → anel e miolo); na
análise o tipo vai de "só carga" (a área antiga) a casca; carga de área opcional; arquivo antigo abre igual."""
import numpy as np
import pytest

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo.chapa_barras import regiao_no_ponto
from nucleo.geo_esboco.entidades import retangulo_canto

XY = "Plano XY (Z = 0)"


def _quadro_com_retangulo():
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    n = [MD.adicionar_no(m, *p) for p in ((0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (0, 2000, 0))]
    fs = [MD.adicionar_barra(m, n[k], n[(k + 1) % 4], sec) for k in range(4)]
    pl = next(p for p in S.planos_do_modelo(m) if p.nome == XY)
    retangulo_canto(m, pl, (1000.0, 500.0), (3000.0, 1500.0))        # 2 × 1 m no meio
    return m, fs


def _area_liquida(m, ks):
    from nucleo import areas as AR
    tot = 0.0
    for k in ks:
        a = m.areas[k]
        tot += AR.area_poligono(np.array([m.juntas[j] for j in a["nos"]]))
        tot -= sum(AR.area_poligono(np.asarray(f, float)) for f in a.get("furos", []))
    return tot / 1e6


def test_barras_com_retangulo_anel_ou_miolo():
    m, fs = _quadro_com_retangulo()
    c = CH.nova(m.esboco, None, 10.0, "A36", barras=fs)
    p, rs = CH.regioes_da(m, c, todas=True)
    assert len(rs) == 2
    anel = regiao_no_ponto(rs, p.para_2d(np.array([500.0, 1000.0, 0.0])))   # entre o quadro e o retângulo
    miolo = regiao_no_ponto(rs, p.para_2d(np.array([2000.0, 1000.0, 0.0])))
    assert anel != miolo and rs[anel]["furos"]
    c["regioes"] = [anel]
    ks = CH.reconstruir(m)[c["nome"]]
    assert _area_liquida(m, ks) == pytest.approx(8.0 - 2.0, rel=1e-6)    # 8 m² − o retângulo
    assert len(m.areas[ks[0]]["furos"]) == 1
    c["regioes"] = [miolo]
    ks = CH.reconstruir(m)[c["nome"]]
    assert _area_liquida(m, ks) == pytest.approx(2.0, rel=1e-6)


def test_so_carga_e_carga_de_area_e_gravar_abrir(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, fs = _quadro_com_retangulo()
    c = CH.nova(m.esboco, None, 1.0, "A36", tipo="carga", barras=fs, regioes_sel=None,
                carga={"padrao": "SC", "dir": "Gravidade (−Z)", "q": 0.002})
    p, rs = CH.regioes_da(m, c, todas=True)
    c["regioes"] = [regiao_no_ponto(rs, p.para_2d(np.array([500.0, 1000.0, 0.0])))]
    ks = CH.reconstruir(m)[c["nome"]]
    assert m.secoes_area[m.areas[ks[0]]["secao"]]["tipo"] == "carga"     # como a área antiga (None)
    assert [x.area for x in m.padroes["SC"].areas] == ks and m.padroes["SC"].areas[0].q == 0.002
    CH.reconstruir(m)                                                    # refazer não duplica a carga
    assert len(m.padroes["SC"].areas) == len(ks)
    arq = tmp_path / "ca.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    c2 = CH.lista(m2.esboco)[0]
    assert c2["barras"] == fs and c2["esboco"] is None and c2["carga"]["padrao"] == "SC" and c2["tipo"] == "carga"


def test_area_antiga_de_barras_abre_igual(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m, fs = _quadro_com_retangulo()
    MD.definir_secao_area(m, "NONE1", "carga")
    k = MD.adicionar_area(m, [m.barras[f]["i"] for f in fs], "NONE1")
    arq = tmp_path / "old.$2k"
    escrever_s2k(m, arq)
    m2 = ler_sap(arq)
    assert m2.areas[k]["nos"] == m.areas[k]["nos"] and m2.secoes_area["NONE1"]["tipo"] == "carga"
    assert not CH.lista(m2.esboco or {})
