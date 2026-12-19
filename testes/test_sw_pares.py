"""Duas cantoneiras do SOLIDWORKS na mesma linha (pedido de 19/dez: montantes/diagonais de treliça feitos de 2 L
1 1/2" × 1/8" soldadas pelas pontas formando um U — só uma barra L aparecia no modelo): viram UMA barra 2LU (pontas
encostadas) ou 2L (costas com costas, afastamento medido), com a área das duas e a orientação do corte; par que não
forma perfil fica com as duas barras e aviso; nenhuma barra sobreposta some calada. Números sintéticos."""
import numpy as np
import pytest

from nucleo import leitor_sw as L
from nucleo import sw_pares as SP
from nucleo import trelica_perfis as TP
from nucleo.perfil_3d import centroide_secao, eixos_barra

T = 3.175
B = 38.1


def _poli(pts):
    pts = np.asarray(pts, float).tolist()
    return [["L", *pts[k], *pts[(k + 1) % len(pts)]] for k in range(len(pts))]


def _par(nome):
    """Os 2 anéis (uma cantoneira cada) do perfil paramétrico, no sistema do programa."""
    return [np.asarray(a, float) for a in TP.secao_parametrica(nome, "A36")["Contorno"]]


def _corte(anel, a, b, ang, linha):
    """Corte do sólido no meio da linha a–b: o anel (sistema do perfil) girado de ang, com a linha em `linha`."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    _, e2, e3 = eixos_barra(a, b, ang)
    pts = L._reamostrar([anel], 1.0) - np.asarray(linha, float)
    return ((a + b) / 2 + pts[:, :1] * e3 + pts[:, 1:] * e2).tolist()


def _dados(aneis, linhas, cortes, perfis=("L1", "L2")):
    return {"arquivo": "t.sldprt", "material": "", "membros": [
        {"recurso": f"Membro{k + 1}", "perfil": p, "segs": _poli(r), "material": "",
         "barras": [{"a": list(ab[0]), "b": list(ab[1]), "corte": c}]}
        for k, (p, r, ab, c) in enumerate(zip(perfis, aneis, linhas, cortes))]}


def _uma_barra(m, r):
    assert len(m.barras) == 1, r["avisos"]
    f = next(iter(m.barras))
    return f, m.barras[f], m.secoes[m.barras[f]["secao"]]


@pytest.mark.parametrize("ang", [0.0, 90.0, 180.0, 37.0])
def test_pontas_encostadas_na_mesma_linha_viram_2LU(ang):
    """Caminho do SOLIDWORKS: as 2 linhas são a MESMA (meio da alma, no dorso) — antes só 1 L ficava."""
    aneis = _par("2LU 38.1x38.1x3.175")
    a, b = [100.0, 0.0, 700.0], [100.0, 0.0, 1000.0]
    linha = np.array([-B / 2, 0.0])                              # dorso, meio da alma (ponto cardinal 4)
    cortes = [_corte(r, a, b, ang, linha) for r in aneis]
    m, r = L.modelo_de_sw(_dados(aneis, [(a, b), (a, b)], cortes))
    f, bb, s = _uma_barra(m, r)
    assert bb["secao"] == "2LU 38.1x38.1x3.175" and s["Shape"] == "Channel"
    a_l = (2 * B - T) * T
    assert s["Area"] == pytest.approx(2 * a_l)                   # as duas cantoneiras (antes: metade)
    assert (bb["ang"] - ang) % 360 == pytest.approx(0, abs=0.3) or (bb["ang"] - ang) % 360 == pytest.approx(360, abs=0.3)
    assert L.erro_barra(m, f, cortes[0] + cortes[1]) < 0.5      # a vista 3D bate com o sólido
    assert any("perfil composto" in t for t in r["avisos"])
    assert not [t for t in r["avisos"] if "sobrepostos" in t or "encaixou" in t]


def test_leitura_sem_solidworks_linhas_no_centroide_de_cada_cantoneira():
    """nucleo.sldprt: cada corpo tem a linha no próprio centroide (paralelas, lado a lado) → 2LU no centroide do par."""
    aneis = _par("2LU 38.1x38.1x3.175")
    z0, z1, ang = 0.0, 2500.0, 90.0
    linhas, cortes = [], []
    for r in aneis:
        c = centroide_secao([r])
        _, e2, e3 = eixos_barra([0, 0, z0], [0, 0, z1], ang)
        p = c[0] * e3 + c[1] * e2
        a, b = p + [0, 0, z0], p + [0, 0, z1]
        linhas.append((a.tolist(), b.tolist()))
        cortes.append(_corte(r, a, b, ang, c))
    m, r = L.modelo_de_sw(_dados(aneis, linhas, cortes, perfis=("L1", "L1")))
    f, bb, s = _uma_barra(m, r)
    assert bb["secao"] == "2LU 38.1x38.1x3.175" and bb["cardinal"] == 10 and "jt_off" not in bb
    assert L.erro_barra(m, f, cortes[0] + cortes[1]) < 0.5


def test_costas_com_costas_vira_2L_com_o_afastamento_medido():
    aneis = _par("2L 38.1x38.1x3.175+8")
    a, b = [0.0, 0.0, 0.0], [0.0, 3000.0, 0.0]
    cortes = [_corte(r, a, b, 0.0, np.zeros(2)) for r in aneis]   # linha no centro da caixa (ponto 5)
    m, r = L.modelo_de_sw(_dados(aneis, [(a, b), (a, b)], cortes))
    f, bb, s = _uma_barra(m, r)
    assert bb["secao"] == "2L 38.1x38.1x3.175+8" and s["Shape"] == "Double Angle" and s["dis"] == pytest.approx(8)
    assert s["Area"] == pytest.approx(2 * (2 * B - T) * T)
    assert L.erro_barra(m, f, cortes[0] + cortes[1]) < 0.5


def test_cantoneiras_diferentes_na_mesma_linha_ficam_as_duas_com_aviso():
    pequena = _par("2LU 38.1x38.1x3.175")[0]
    grande = _par("2LU 50.8x50.8x4.762")[0]
    a, b = [0.0, 0.0, 0.0], [2000.0, 0.0, 0.0]
    cortes = [_corte(r, a, b, 0.0, np.zeros(2)) for r in (pequena, grande)]
    m, r = L.modelo_de_sw(_dados([pequena, grande], [(a, b), (a, b)], cortes))
    assert len(m.barras) == 2
    f1, f2 = sorted(m.barras)
    assert {m.barras[f1]["i"], m.barras[f1]["j"]} == {m.barras[f2]["i"], m.barras[f2]["j"]}
    assert m.barras[f1]["secao"] != m.barras[f2]["secao"]
    assert any("cantoneiras diferentes" in t and "ficaram as duas" in t for t in r["avisos"])


def test_mesma_cantoneira_repetida_fica_e_avisa():
    """Mesmo perfil e o mesmo corte duas vezes (membro duplicado): não forma U nem 2L — ficam as duas, com aviso."""
    anel = _par("2LU 38.1x38.1x3.175")[0]
    a, b = [0.0, 0.0, 0.0], [2000.0, 0.0, 0.0]
    c = _corte(anel, a, b, 0.0, np.zeros(2))
    m, r = L.modelo_de_sw(_dados([anel, anel], [(a, b), (a, b)], [c, c]))
    assert len(m.barras) == 2 and any("ficaram as duas" in t for t in r["avisos"])


def test_perfis_iguais_nao_cantoneira_na_mesma_linha_avisam():
    """A 2ª barra de MESMA seção na mesma linha sumia sem aviso (o aviso excluía a própria seção)."""
    I = _poli([(-50, -100), (50, -100), (50, -90), (4, -90), (4, 90), (50, 90), (50, 100), (-50, 100),
               (-50, 90), (-4, 90), (-4, -90), (-50, -90)])
    a, b = [0, 0, 0], [3000, 0, 0]
    dados = {"membros": [{"recurso": f"M{k}", "perfil": "I200", "segs": I, "barras": [{"a": a, "b": b}]}
                         for k in (1, 2)]}
    m, r = L.modelo_de_sw(dados)
    assert len(m.barras) == 1 and any("M2" in t and "sobrepostos" in t for t in r["avisos"])


def test_classificar_e_candidatos():
    assert SP.candidatos((38.1, 38.1, 3.175), 0.0) == ["2LU 38.1x38.1x3.175", "2L 38.1x38.1x3.175"]
    assert SP.candidatos((50.8, 38.1, 3.175), 6.0) == ["2L 50.8x38.1x3.175+6", "2L 38.1x50.8x3.175+6"]
    aneis = _par("2LU 50.8x38.1x3.175")
    S1, S2 = (L._reamostrar([r], 1.0) for r in aneis)
    nome, e = SP.classificar((50.8, 38.1, 3.175), S1, S2 + [0.3, 0.0])   # malha do SOLIDWORKS: ~0,3 mm
    assert nome == "2LU 50.8x38.1x3.175" and e < 0.5
    assert SP.classificar((50.8, 38.1, 3.175), S1, S2 + [0.0, 200.0])[0] is None   # longe: não encosta


def test_cantoneiras_com_raio_como_vem_do_solidworks():
    """Como na leitura pelo COM (números sintéticos): linha vertical, cada membro com o esboço de L 38,1 × 3,175 COM
    raio de concordância; corte do 1º de y 0 a 38,1 e do 2º de −38,1 a 0, ambos com x de −38,1 a 0 (a alma de 76,2
    na face x = 0) → 2LU com a linha no meio do dorso (ponto 6) e o sólido batendo com o corte."""
    from nucleo import perfis_sw as P
    r = 4.8
    segs = [["L", 0, 0, B, 0], ["L", B, 0, B, T], ["L", B, T, T + r, T], ["A", T + r, T, T, T + r, T + r, T + r, -1],
            ["L", T, T + r, T, B], ["L", T, B, 0, B], ["L", 0, B, 0, 0]]
    anel = np.asarray(P.aneis_de_segmentos(segs)[0], float)
    c1 = np.c_[-anel[:, 0], B - anel[:, 1]]                         # talão em (0, 38,1): abas para −x e −y
    c2 = np.c_[c1[:, 0], -c1[:, 1]]
    x0, z0, z1 = 500.0, 2000.0, 2300.0

    def corte(c):
        return [[x0 + p[0], p[1], (z0 + z1) / 2] for p in L._reamostrar([c], 0.7)]
    dados = {"membros": [{"recurso": f"M{k}", "perfil": "L 1 1/2 x 1/8", "segs": segs, "material": "",
                          "barras": [{"a": [x0, 0, z1], "b": [x0, 0, z0], "corte": corte(c)}]}
                         for k, c in ((1, c1), (2, c2))]}
    m, res = L.modelo_de_sw(dados)
    f, bb, s = _uma_barra(m, res)
    assert bb["secao"] == "2LU 38.1x38.1x3.175" and bb["cardinal"] == 6 and "jt_off" not in bb
    assert L.erro_barra(m, f, corte(c1) + corte(c2)) < 0.5
