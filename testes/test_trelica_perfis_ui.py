"""Treliça com perfis por função na interface (17/dez): perfil de cada função (lista filtrável + paramétrico em
polegadas), orientação/ponto no nó só para perfil aberto, planta/faces conforme nº de banzos, prévia com os sólidos
dos perfis e que muda com CADA campo, Recarregar, os dois casos do pedido (A: 4 cantoneiras nos cantos; B: plana
com banzos em U 3" × 1/8" e cantoneiras 1 1/2" × 1/8") e nenhum texto cortado nos temas claro e escuro (prints em
OPENFRIM_FOTO_DIR, se definido)."""
import os

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import trelica3d as T3
from nucleo import trelica_orientar as TO
from testes.test_chapas import app, j  # noqa: F401

L1 = 'L 1.1/2"x1/8"'
U3 = 'U 3"x1.1/2"x1/8"'
CASO_A = dict(tubos=4, b0=300.0, h0=300.0, painel=500.0, padrao="warren_m", pontas="nenhuma", planta="passo",
              planta_n=2.0, p_banzo=L1, p_montante=L1, p_diagonal=L1, p_planta=L1, i_banzo="vertice")
CASO_B = dict(tubos=2, h0=300.0, painel=500.0, padrao="warren_m", pontas="nenhuma", p_banzo=U3, p_montante=L1,
              p_diagonal=L1)


def _abrir(j, monkeypatch, **valores):
    e = S.esboco_do_modelo(j.proj.sap)
    if not e.get("linhas"):
        S.nova_linha(e, (0, 0, 0), (3000, 0, 0))
    j.ac_trelica.trigger()
    monkeypatch.setattr(j.esb, "linha_na_tela", lambda x, y, tol_px=10.0: 0)
    assert j.esb.clique_trelica(0, 0)
    for k, v in valores.items():
        j.esb.pfs.definir(k, v)
    return j.esb


def _assinatura(esb):
    """Prévia (linhas + sólidos dos perfis) resumida: o conjunto das barras e os contornos dos sólidos."""
    segs = esb.segmentos_previa()
    t = {**T3.PADRAO, **esb._valores()}
    sol = TO.previa(esb.m, t, segs)
    linhas = frozenset(frozenset((tuple(np.round(a, 2)), tuple(np.round(b, 2)))) for a, b, _ in segs)
    pts = np.vstack([np.vstack(r) for rs, _ in sol for r in rs]) if sol else np.zeros((1, 3))
    return linhas, len(sol), round(float((pts ** 2).sum()), 1), round(float(pts.sum()), 3)


def test_campos_habilitam_conforme_perfil_e_banzos(j, monkeypatch):
    esb = _abrir(j, monkeypatch, tubos=2)
    cs = esb.pfs.campos
    assert cs["p_banzo"].isEditable() and cs["p_banzo"].findText(L1) >= 0       # exemplos paramétricos na lista
    esb.campos_trelica()
    assert not cs["g_banzo"].isEnabled() and not cs["i_banzo"].isEnabled()      # tubo: giro não faz diferença
    assert not cs["planta"].isEnabled() and not cs["p_planta"].isEnabled() and not cs["b0"].isEnabled()
    esb.pfs.definir("p_banzo", U3)
    assert cs["g_banzo"].isEnabled() and cs["i_banzo"].isEnabled()
    esb.pfs.definir("p_banzo", "SHS 50x3")
    assert cs["g_banzo"].isEnabled() and not cs["i_banzo"].isEnabled()          # caixão: gira, sem vértice
    esb.pfs.definir("tubos", 4)
    assert cs["planta"].isEnabled() and not cs["p_planta"].isEnabled() and not cs["planta_n"].isEnabled()
    esb.pfs.definir("planta", "passo")
    assert cs["p_planta"].isEnabled() and cs["planta_n"].isEnabled() and cs["b0"].isEnabled()


def test_cada_campo_muda_a_previa(j, monkeypatch):
    """Partindo do caso A, cada campo da Treliça sozinho muda a prévia (linhas ou sólidos dos perfis)."""
    esb = _abrir(j, monkeypatch)
    cs = esb.pfs.campos
    base = {**{k: T3.PADRAO[k] for k in cs if k in T3.PADRAO}, **CASO_A}
    trocas = [("tubos", 3), ("b0", 400.0), ("h0", 350.0), ("b1", 200.0), ("h1", 200.0), ("painel", 750.0),
              ("padrao", "pratt"), ("rot", 30.0), ("faces_d", "laterais"), ("planta", "todos"), ("planta_n", 3.0),
              ("pontas", "ambas"), ("recuo0", 200.0), ("recuo1", -200.0), ("mont_pontas", False)]
    for p in TO.PAPEIS:
        trocas += [(f"p_{p}", "L 50x5" if p != "banzo" else U3), (f"g_{p}", 90.0), (f"e_{p}", 10.0),
                   (f"i_{p}", "vertice" if p != "banzo" else "eixo"), (f"l2_{p}", 15.0), (f"l3_{p}", -15.0)]
    # ref_h só vale com 2 banzos (o caso A tem 4): test_trelica_canto_sentido.test_ref_h_baixo_* confere
    assert {k for k, _ in trocas} >= {k for k in cs if k not in ("rotuladas", "ref_h")}   # campos geométricos
    for k, v in trocas:
        for kk, vv in base.items():
            esb.pfs.definir(kk, vv)
        antes = _assinatura(esb)
        esb.pfs.definir(k, v)
        assert _assinatura(esb) != antes, k


@pytest.mark.parametrize("caso", ["A", "B"])
def test_os_dois_casos_pelo_painel_com_recarregar(j, monkeypatch, caso):
    m = j.proj.sap
    esb = _abrir(j, monkeypatch, **(CASO_A if caso == "A" else CASO_B))
    j.desenhar()
    assert "trelica_previa" in j.vista.actors and "trelica_perfis" in j.vista.actors   # sólidos na prévia
    assert esb.recarregar()                                                     # aplica e continua editando
    (t,) = S.esboco_do_modelo(m)["trelicas"]
    n = len(t["barras"])
    secs = {m.barras[f]["secao"] for f in t["barras"]}
    assert secs == ({"L 38.1x38.1x3.175"} if caso == "A" else {"U 76.2x38.1x3.175", "L 38.1x38.1x3.175"})
    esb.pfs.definir("g_banzo", 180.0)
    assert esb.recarregar() and len(S.esboco_do_modelo(m)["trelicas"]) == 1 and len(t["barras"]) == n
    assert {m.barras[f]["ang"] for f in t["barras"] if m.barras[f]["secao"].startswith(("U", "L"))} - {0.0}
    j.canto._ok()
    assert esb.ferr_solda is None and not any("ABRAC" in s for s in m.secoes)
    j.ac_trelica.trigger()                                                      # reabre com os valores dela
    assert esb.clique_trelica(0, 0) and esb.pfs.valores()["p_banzo"] == t["p_banzo"]
    assert esb.pfs.valores()["g_banzo"] == 180.0


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_nenhum_texto_cortado(j, monkeypatch, tema):
    antes = j.tema
    j.definir_tema(tema)
    try:
        _sem_corte(j, monkeypatch, tema)
    finally:
        j.definir_tema(antes)                                   # o tema fica salvo na configuração: volta


def _sem_corte(j, monkeypatch, tema):
    from PySide6.QtWidgets import QApplication, QLabel
    j.resize(1366, 768)
    j.show()
    esb = _abrir(j, monkeypatch, **CASO_A)
    QApplication.processEvents()
    pfs = esb.pfs
    for lb in pfs.findChildren(QLabel):
        if lb.isVisible() and lb.text():
            assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
            if lb.wordWrap() and lb.parent() is pfs.grupo:               # 2ª linha do rótulo não sai cortada
                assert lb.height() >= lb.heightForWidth(lb.width()) - 1, lb.text()
    for w in pfs.campos.values():
        assert w.width() >= min(w.minimumSizeHint().width(), 60) - 1
    pasta = os.environ.get("OPENFRIM_FOTO_DIR")
    if pasta:
        j.desenhar()
        QApplication.processEvents()
        j.grab().save(os.path.join(pasta, f"trelica_painel_{tema}.png"))
