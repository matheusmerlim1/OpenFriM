"""Pau de carga (pedido 15/dez): linha com N tubos vira treliça espacial; contorno em planta (quadrado) + altura vira
torre com pilares, horizontais e contraventamentos; cabos (estais) trabalham só à tração."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import cabos as CB
from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo import trelica_geo as TG
from nucleo.projeto import Projeto


def _conta(segs):
    out = {}
    for _, _, p in segs:
        out[p] = out.get(p, 0) + 1
    return out


def test_linha_com_1_2_3_4_tubos():
    """6 m com painel de 1 m: 6 painéis, 7 estações. X = duas diagonais por painel e face; Warren sem montantes
    internos; seção afunilada chega com a largura da ponta."""
    a, b = (0, 0, 0), (6000, 0, 0)
    assert _conta(TG.trelica_linha(a, b, 1, 500, 500)) == {"banzo": 6}
    assert _conta(TG.trelica_linha(a, b, 2, 500, 500)) == {"banzo": 12, "montante": 7, "diagonal": 12}
    assert _conta(TG.trelica_linha(a, b, 3, 500, 500)) == {"banzo": 18, "montante": 21, "diagonal": 36}
    assert _conta(TG.trelica_linha(a, b, 4, 500, 500)) == {"banzo": 24, "montante": 28, "diagonal": 48}
    assert _conta(TG.trelica_linha(a, b, 3, 500, 500, padrao="warren")) == {"banzo": 18, "montante": 6,
                                                                              "diagonal": 18}
    segs = TG.trelica_linha(a, b, 4, 800, 600, 400, 300)              # afunilada
    fim = {tuple(np.round(q, 6)) for _, q, p in segs if p == "banzo" and q[0] == pytest.approx(6000)}
    ys, zs = sorted({q[1] for q in fim}), sorted({q[2] for q in fim})
    assert ys == pytest.approx([-200, 200]) and zs == pytest.approx([-150, 150])
    tri = TG.trelica_linha(a, b, 3, 600, 520)                         # triângulo: centroide no eixo da linha
    ini = np.array([p for p, _, t in tri if t == "banzo" and p[0] == 0])
    assert np.allclose(ini.mean(axis=0), (0, 0, 0), atol=1e-9)


def test_torre_pela_planta():
    """Quadrado 2 m × 2 m, 6 m de altura, painel 2 m: 3 níveis → 12 trechos de pilar, 16 horizontais, 24 diagonais
    (X nas 4 faces) e X em planta na base e no topo (4)."""
    q = [(0, 0, 0), (2000, 0, 0), (2000, 2000, 0), (0, 2000, 0)]
    c = _conta(TG.torre(q, 6000, 2000, "x", "extremos"))
    assert c == {"banzo": 12, "montante": 16, "diagonal": 24, "planta": 4}
    topo = [b for _, b, p in TG.torre(q, 6000, 2000) if p == "banzo"]
    assert max(p[2] for p in topo) == pytest.approx(6000)
    assert min(p[2] for _, p, _ in TG.torre(q, 6000, 2000, inverter=True)) == pytest.approx(-6000)


def _retangulo(m, L=2000.0):
    e = S.esboco_do_modelo(m)
    pts = [(0, 0, 0), (L, 0, 0), (L, L, 0), (0, L, 0)]
    return [S.nova_linha(e, pts[k], pts[(k + 1) % 4], plano="Plano XY")["id"] for k in range(4)]


def test_torre_no_modelo_editar_e_gravar(tmp_path):
    m = M.novo_modelo()
    ids = _retangulo(m)
    t = T3.nova(m, "torre", [ids[2]], altura=6000.0, painel=2000.0, planta="extremos", apoio="engaste")
    assert t["nome"] == "Torre-1" and len(t["barras"]) == 12 + 16 + 24 + 4
    assert sorted(m.restricoes.values()) == [(True,) * 6] * 4                 # 4 pés engastados
    assert all(m.barras[f]["rel_i"] for f in t["barras"] if m.barras[f]["secao"] != t["p_banzo"])
    T3.editar(m, "Torre-1", altura=4000.0, planta="nenhum")                 # editar refaz as barras
    assert len(t["barras"]) == 8 + 12 + 16 and len(m.barras) == 36
    assert max(c[2] for c in m.juntas.values()) == pytest.approx(4000)
    S.esboco_do_modelo(m)["linhas"][1]["b"] = np.array([2000.0, 2500, 0])   # contorno abre: erro, nada muda
    with pytest.raises(ValueError, match="FECHADO"):
        T3.editar(m, "Torre-1", altura=8000.0)
    assert len(m.barras) == 36 and t["altura"] == 4000.0
    S.esboco_do_modelo(m)["linhas"][1]["b"] = np.array([2000.0, 2000, 0])
    arq = tmp_path / "torre.$2k"
    M.escrever_s2k(m, arq)
    m2 = Projeto.abrir(arq).sap
    t2 = S.esboco_do_modelo(m2)["trelicas"][0]
    assert {k: t2[k] for k in ("nome", "tipo", "altura", "painel", "padrao", "planta", "apoio", "linhas")} == \
           {k: t[k] for k in ("nome", "tipo", "altura", "painel", "padrao", "planta", "apoio", "linhas")}
    assert sorted(t2["barras"]) == sorted(t["barras"])
    T3.apagar(m2, "Torre-1")
    assert not m2.barras and not m2.juntas


def test_lanca_de_3_tubos_no_modelo():
    m = M.novo_modelo()
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (12000, 0, 3000))
    t = T3.nova(m, "linha", [ln["id"]], tubos=3, b0=800.0, h0=700.0, b1=300.0, h1=260.0, painel=1500.0)
    n = round(np.hypot(12000, 3000) / 1500)
    assert len(t["barras"]) == 3 * n + 3 * (n + 1) + 6 * n + 6              # + pé e cabeça fechados no eixo
    pe = [jj for jj, c in m.juntas.items() if np.allclose(c, (0, 0, 0))]
    assert len(pe) == 1 and sum(1 for b in m.barras.values() if pe[0] in (b["i"], b["j"])) == 3   # 3 banzos no pino
    assert {m.barras[f]["secao"] for f in t["barras"]} == {"Pipe100STD", "Pipe50STD"}


def _mastro(tmp_path, cabos=True, P=10000.0):
    """Mastro de 4 m rotulado na base, estaiado por dois cabos até âncoras em x = ±3 m (cabo de 5 m); força P em +X
    no topo."""
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("Pipe100STD", "A36"), SectionName="T")
    base, topo = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 4000)
    M.adicionar_barra(m, base, topo, "T")
    M.definir_apoio(m, base, (True, True, True, True, False, True))
    sc = CB.secao_cabo(m, 20.0, 100000.0)
    fs = []
    for x in (-3000.0, 3000.0):
        anc = M.adicionar_no(m, x, 0, 0)
        M.definir_apoio(m, anc, M.APOIOS["Rótula (fixo)"])
        f = M.adicionar_barra(m, topo, anc, sc)
        if cabos:
            CB.definir(m, f)
        else:
            M.definir_rotulas(m, f, ("M2I", "M3I"), ("M2J", "M3J"))
        fs.append(f)
    m.padroes["DEAD"].peso_proprio = 0.0
    M.carga_nodal(m, "DEAD", topo, (P, 0, 0, 0, 0, 0))
    m.arquivo = str(tmp_path / "mastro.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m), fs


def _N(p, rod, f) -> float:
    mod, mapa = p.malha(rod.combo)
    E = rod.passos[-1].esforcos
    return float(np.mean([(E[e - 1, 6] - E[e - 1, 0]) / 2 for e in mapa["barras"][f]["elementos"]]))


def test_cabo_so_tracao_no_mastro_estaiado(tmp_path):
    """Força P = 10 kN em +X: o estai do lado −X estica e leva tudo — T·3/5 = P → T = 16,67 kN; o do lado +X fica
    frouxo (esforço zero). Sem a opção de cabo, os dois dividem (±8,33 kN) — o comprimido é o erro que o cabo evita."""
    p, (esq, dir_) = _mastro(tmp_path)
    r = p.rodar(p.combos[0], "1a", "interno")
    assert _N(p, r, esq) == pytest.approx(10000 * 5 / 3, rel=1e-3)
    assert _N(p, r, dir_) == pytest.approx(0.0, abs=1e-6)
    assert any("frouxo(s): " + str(dir_) in a for a in r.avisos)
    p2, (e2, d2) = _mastro(tmp_path, cabos=False)
    r2 = p2.rodar(p2.combos[0], "1a", "interno")
    assert _N(p2, r2, e2) == pytest.approx(10000 * 5 / 6, rel=2e-2)
    assert _N(p2, r2, d2) == pytest.approx(-10000 * 5 / 6, rel=2e-2)


def test_cabo_gravado_e_partido_continua_cabo(tmp_path):
    p, (esq, dir_) = _mastro(tmp_path)
    M.escrever_s2k(p.sap, tmp_path / "m.$2k")
    m2 = Projeto.abrir(tmp_path / "m.$2k").sap
    assert sorted(CB.cabos(m2)) == sorted([esq, dir_])
    novas = M.dividir_barra(m2, esq, 2)
    assert all(m2.barras[f].get("cabo") for f in novas)


def test_cabo_e_um_elemento_so_sem_flecha_de_viga(tmp_path):
    """Bug (15/dez): a malha dividia o estai em trechos de 500 mm e, com o peso próprio, o cabo Ø20 de 5 m fletia
    como viga (metros de flecha na análise linear). Cabo = um elemento de ponta a ponta; o peso vai para as pontas."""
    p, (esq, dir_) = _mastro(tmp_path)
    p.sap.padroes["DEAD"].peso_proprio = 1.0
    mod, mapa = p.malha(p.combos[0])
    assert len(mapa["barras"][esq]["elementos"]) == 1 and len(mapa["barras"][dir_]["elementos"]) == 1
    r = p.rodar(p.combos[0], "1a", "interno")
    assert np.abs(r.passos[-1].desloc[:, :3]).max() < 50.0
