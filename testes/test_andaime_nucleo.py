"""Andaime (pedido 15/dez): retângulo em planta → grade de vãos com níveis (montantes, longarinas, travessas,
diagonais); tubo Ø48,3 × 3,2 ajustável; tubos tirados, incluídos e feixes (N tubos juntos numa linha = uma barra só,
2, 3, 5… tubos) guardados na feature e mantidos ao refazer."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import andaime as A
from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo import trelica_geo as TG
from nucleo.projeto import Projeto

RET = [(0, 0, 0), (7500, 0, 0), (7500, 1200, 0), (0, 1200, 0)]


def _conta(segs):
    out = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def test_grade_do_andaime():
    """7,5 m × 1,2 m, 4 m de altura, vão 2,5 m × 1,2 m, nível 2 m: 3 vãos × 1, 2 níveis → 8 montantes por nível,
    longarinas e travessas no pé e nos 2 níveis, zigue-zague nas 8 faces de vão (2 compridas × 3 + 2 cabeceiras)."""
    c = _conta(A.grade(RET, 4000))
    assert c == {"montante": 16, "longarina": 18, "travessa": 12, "diagonal": 16}
    assert _conta(A.grade(RET, 4000, diagonais="x", faces="longas", planta="extremos", base=False)) == \
           {"montante": 16, "longarina": 12, "travessa": 8, "diagonal": 24, "planta": 6}
    assert len(A.pes(A.grade(RET, 4000))) == 8


def _andaime(m, **par):
    e = S.esboco_do_modelo(m)
    for k in range(4):
        S.nova_linha(e, RET[k], RET[(k + 1) % 4])
    return T3.nova(m, "andaime", [e["linhas"][0]["id"]], altura=4000.0, **{"afastados": False, **par})   # no eixo


def _barra(m, a, b):
    return next(f for f, x in m.barras.items() if {tuple(m.juntas[x["i"]]), tuple(m.juntas[x["j"]])} ==
                {tuple(map(float, a)), tuple(map(float, b))})


def test_andaime_tirar_incluir_e_feixe_sobrevivem_a_refazer(tmp_path):
    m = M.novo_modelo()
    t = _andaime(m)
    assert t["nome"] == "Andaime-1" and len(t["barras"]) == 62 and len(m.restricoes) == 8
    assert {m.barras[f]["secao"] for f in t["barras"]} == {"TUBO 48.3x3.2"}
    d = next(f for f in t["barras"] if T3.chave_da_barra(m, t, f) and
             abs(m.juntas[m.barras[f]["i"]][2] - m.juntas[m.barras[f]["j"]][2]) > 1 and
             abs(m.juntas[m.barras[f]["i"]][0] - m.juntas[m.barras[f]["j"]][0]) > 1)            # uma diagonal
    k_d = T3.chave_da_barra(m, t, d)
    T3.remover_tubos(m, [d])
    assert len(t["barras"]) == 61 and k_d in t["removidos"]
    mont = _barra(m, (0, 0, 0), (0, 0, 2000))
    T3.ajustar_tubos(m, [mont], 3, 48.3, 3.2)                                 # 3 tubos juntos: UMA barra
    assert m.barras[_barra(m, (0, 0, 0), (0, 0, 2000))]["secao"] == "TUBO 48.3x3.2 x3"
    T3.ajustar_tubos(m, [_barra(m, (0, 0, 0), (0, 0, 2000))], 5, 60.3, 4.0)  # trocar para 5 tubos e outro tubo
    assert m.barras[_barra(m, (0, 0, 0), (0, 0, 2000))]["secao"] == "TUBO 60.3x4 x5"
    T3.incluir_tubo(m, (0, 0, 2000), (2500, 1200, 2000), "planta")             # diagonal em planta à mão
    assert len(t["barras"]) == 62 and t["extras"]
    T3.editar(m, "Andaime-1", diametro=42.4, parede=3.0)                       # refazer com outro tubo padrão
    assert len(t["barras"]) == 62
    assert m.barras[_barra(m, (0, 0, 0), (0, 0, 2000))]["secao"] == "TUBO 60.3x4 x5"   # o ajuste ficou
    assert m.barras[_barra(m, (0, 0, 2000), (2500, 1200, 2000))]["secao"] == "TUBO 42.4x3"
    assert not any(T3.chave_da_barra(m, t, f) == k_d for f in t["barras"])    # a removida continua fora
    M.escrever_s2k(m, tmp_path / "and.$2k")
    m2 = Projeto.abrir(tmp_path / "and.$2k").sap
    t2 = S.esboco_do_modelo(m2)["trelicas"][0]
    assert (t2["removidos"], t2["ajustes"], t2["extras"]) == (t["removidos"], t["ajustes"], t["extras"])
    assert (t2["diametro"], t2["parede"], t2["tipo"], t2["base"]) == (42.4, 3.0, "andaime", True)
    T3.editar(m2, "Andaime-1", altura=4000.0)
    assert len(t2["barras"]) == 62
    T3.remover_tubos(m2, [_barra(m2, (0, 0, 2000), (2500, 1200, 2000))])     # tirar o incluído: some de vez
    assert not t2["extras"] and len(t2["barras"]) == 61


def test_tubo_invalido_nao_mexe_no_modelo():
    m = M.novo_modelo()
    t = _andaime(m)
    with pytest.raises(ValueError, match="inválido"):
        T3.editar(m, "Andaime-1", parede=30.0)
    assert len(t["barras"]) == 62 and t["parede"] == A.TUBO_T


def test_feixe_de_3_tubos_e_3_vezes_mais_rigido(tmp_path):
    """Balanço de 2 m com 1 kN na ponta: 3 tubos juntos (feixe) → flecha 1/3 da de um tubo (EI × 3)."""
    flechas = []
    for n in (1, 3):
        m = M.novo_modelo()
        s = A.secao_tubo(m, 48.3, 3.2, n)
        a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 2000, 0, 0)
        M.adicionar_barra(m, a, b, s)
        M.definir_apoio(m, a, (True,) * 6)
        m.padroes["DEAD"].peso_proprio = 0.0
        M.carga_nodal(m, "DEAD", b, (0, 0, -1000, 0, 0, 0))
        m.arquivo = str(tmp_path / f"b{n}.$2k")
        p = Projeto(Path(m.arquivo), tmp_path / f"t{n}", m)
        r = p.rodar(p.combos[0], "1a", "interno")
        flechas.append(np.abs(r.passos[-1].desloc[:, :3]).max())
    assert flechas[1] == pytest.approx(flechas[0] / 3, rel=1e-3)


def test_trelica_com_5_tubos():
    segs = TG.trelica_linha((0, 0, 0), (6000, 0, 0), 5, 800, 800, painel=1000)
    assert _conta(segs) == {"banzo": 30, "montante": 35, "diagonal": 60}


def test_travessa_no_meio_mantem_cargas_e_longarina_continua(tmp_path):
    """Erro da demo de 15/dez: incluir a travessa intermediária (a) apagava as cargas do andaime (vento nos nós, carga
    distribuída e concentrada nas longarinas) e (b) punha rótula na longarina no ponto de corte → mecanismo (matriz
    singular). Agora a carga volta no mesmo lugar, dividida entre os pedaços, e o corte fica contínuo."""
    from nucleo.sap.modelo_sap import CargaPonto, Padrao
    m = M.novo_modelo()
    _andaime(m)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["Q"] = Padrao("Q")
    lg = _barra(m, (0, 0, 4000), (2500, 0, 4000))
    M.carga_distribuida(m, "Q", lg, "Gravity", 1.0, 3.0, 500.0, 2500.0)      # trapézio 1 → 3 kN/m em 0,5–2,5 m
    m.padroes["Q"].pontos.append(CargaPonto(lg, np.array([0, 0, -1.0]), 2000.0, 1000.0))
    topo = next(n for n, c in m.juntas.items() if tuple(c) == (7500.0, 1200.0, 4000.0))
    M.carga_nodal(m, "Q", topo, (0, 500.0, 0, 0, 0, 0))
    M.definir_combinacao(m, "C", [("Q", 1.0)])
    T3.incluir_tubo(m, (1250, 0, 4000), (1250, 1200, 4000), "travessa")
    q = m.padroes["Q"]
    assert len(q.nos) == 1 and len(q.pontos) == 1 and len(q.barras) == 2      # o trapézio foi para os 2 pedaços
    total = sum((b - a) * (qa + qb) / 2 for c in q.barras for a, b, qa, qb in c.trechos)
    assert total == pytest.approx(2000.0 * (1.0 + 3.0) / 2)                     # N: nada se perdeu
    meio = next(n for n, c in m.juntas.items() if tuple(c) == (1250.0, 0.0, 4000.0))
    em_meio = [m.barras[f] for f in m.barras if meio in (m.barras[f]["i"], m.barras[f]["j"])]
    long_ = [b for b in em_meio if m.juntas[b["i"]][1] == m.juntas[b["j"]][1]]
    assert len(long_) == 2 and all(not (b["rel_i"] if b["i"] == meio else b["rel_j"]) for b in long_)
    m.arquivo = str(tmp_path / "t.$2k")
    r = Projeto(Path(m.arquivo), tmp_path / "trab", m).rodar("C", "1a", "interno")    # sem matriz singular
    assert np.isfinite(r.passos[-1].desloc).all()


def test_distancia_entre_pilares_iguais_propria_ou_cada_vao(tmp_path):
    """Pedido de 15/dez: escolher a distância entre os pilares — iguais (simétrico), uma distância própria repetida
    (a sobra fica no último vão) ou a distância de cada vão; vale no .$2k."""
    assert A.posicoes(7500, "iguais", 2000) == [0, 1875, 3750, 5625, 7500]
    assert A.posicoes(7500, "propria", 2000) == [0, 2000, 4000, 6000, 7500]
    assert A.posicoes(7500, "lista", 0, "2000; 2500 3000") == [0, 2000, 4500, 7500]
    assert A.posicoes(7500, "lista", 0, "3000;3000") == [0, 3000, 6000, 7500]          # o que falta vira vão
    with pytest.raises(ValueError, match="passa do lado"):
        A.posicoes(7500, "lista", 0, "4000;4000")
    with pytest.raises(ValueError, match="não é número"):
        A.posicoes(7500, "lista", 0, "2000;x")
    m = M.novo_modelo()
    t = _andaime(m, modo_c="lista", vaos_c="2000 ; 2500;3000", modo_l="propria", vao_l=600.0)
    xs = sorted({float(m.juntas[m.barras[f]["i"]][0]) for f in t["barras"]} |
                {float(m.juntas[m.barras[f]["j"]][0]) for f in t["barras"]})
    ys = sorted({float(c[1]) for c in m.juntas.values()})
    assert xs == [0, 2000, 4500, 7500] and ys == [0, 600, 1200] and t["vaos_c"] == "2000;2500;3000"
    with pytest.raises(ValueError, match="passa do lado"):
        T3.editar(m, "Andaime-1", vaos_c="5000;5000")
    assert t["vaos_c"] == "2000;2500;3000"                                     # erro: nada mudou
    M.escrever_s2k(m, tmp_path / "v.$2k")
    t2 = S.esboco_do_modelo(Projeto.abrir(tmp_path / "v.$2k").sap)["trelicas"][0]
    assert (t2["modo_c"], t2["vaos_c"], t2["modo_l"], t2["vao_l"]) == ("lista", "2000;2500;3000", "propria", 600.0)


def test_contraventamento_entre_dois_pilares():
    """Pedido de 15/dez: duas linhas paralelas (pilares) → horizontais e diagonais entre elas; a 2ª linha desenhada ao
    contrário é virada; refazer mantém o que foi tirado; feixe desenhado com folga entre os tubos."""
    segs = A.contraventamento((0, 0, 0), (0, 0, 6000), (3000, 0, 6000), (3000, 0, 0), 2000.0, "x", "todas")
    assert _conta(segs) == {"travessa": 4, "diagonal": 6}
    assert all(abs(a[2] - b[2]) < 1e-9 for a, b, p in segs if p == "travessa")      # horizontais de verdade
    assert _conta(A.contraventamento((0, 0, 0), (0, 0, 6000), (3000, 0, 0), (3000, 0, 6000), 2000.0, "zigue",
                                     "pontas", True)) == {"montante": 6, "travessa": 2, "diagonal": 3}
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (0, 0, 6000))
    S.nova_linha(e, (3000, 0, 0), (3000, 0, 6000))
    t = T3.nova(m, "contrav", [ln["id"] for ln in e["linhas"]], painel=2000.0, diagonais="x", linhas_tubo=True)
    assert t["nome"] == "Contraventamento-1" and len(t["barras"]) == 6 + 4 + 6
    T3.remover_tubos(m, [_barra(m, (0, 0, 2000), (3000, 0, 2000))])
    T3.editar(m, t["nome"], diametro=60.3, parede=3.9)
    assert len(t["barras"]) == 15 and {m.barras[f]["secao"] for f in t["barras"]} == {"TUBO 60.3x3.9"}
    with pytest.raises(ValueError, match="DUAS linhas"):
        T3.nova(m, "contrav", [e["linhas"][0]["id"]])
    from nucleo import perfil_3d as P3
    r = P3.aneis_3d((0, 0, 0), (1000, 0, 0), m.secoes[A.secao_tubo(m, 48.3, 3.2, 2)])
    centros = sorted(float(np.mean(x[:, 1])) for x in r[::2])
    assert centros[1] - centros[0] > 48.3 * 1.2                                # 2 tubos separados, não uma faixa


def test_andaime_com_montante_interno_e_torre_em_cima_roda(tmp_path):
    """Demo de 15/dez: andaime 3 × 3 m com vãos de 1,5 m tem montante INTERNO; com todas as abraçadeiras rotuladas e
    pé rotulado ele girava solto no próprio eixo (matriz singular). Pé rotulado trava o giro vertical; a torre feita
    no contorno do topo (andaime.contorno_barras) roda junto, sem apoio novo."""
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    P = [(0, 0, 0), (3000, 0, 0), (3000, 3000, 0), (0, 3000, 0)]
    ids = [S.nova_linha(e, P[k], P[(k + 1) % 4])["id"] for k in range(4)]
    t = T3.nova(m, "andaime", ids[:1], altura=4000.0, nivel=2000.0, vao_c=1500.0, vao_l=1500.0, planta="extremos")
    assert all(r == (True, True, True, False, False, True) for r in m.restricoes.values()) and len(m.restricoes) == 9
    topo = next(f for f in t["barras"] if m.juntas[m.barras[f]["i"]][2] == m.juntas[m.barras[f]["j"]][2] == 4000)
    c = A.contorno_barras(m, topo)
    li = [S.nova_linha(e, c[i], c[(i + 1) % 4])["id"] for i in range(4)]
    T3.nova(m, "torre", li[:1], altura=3000.0, painel=1500.0, planta="extremos", apoio="nenhum")
    assert len(m.restricoes) == 9
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    r = Projeto(tmp_path / "a.$2k", tmp_path / "t", m).rodar("D", "1a", "interno")
    assert np.isfinite(r.final.desloc).all() and np.abs(r.final.desloc[:, :3]).max() < 10.0
