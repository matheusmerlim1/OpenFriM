"""Sapata nos balões animados (23/dez): a cena do botão Sapata (aba 4 Concreto) e um desenho por campo do painel
e da janela "Dados da sapata…" — planta (A, B, a0, b0, pedestal, barras) ou corte (h, h0, aterro hs, pedestal hp,
cobrimento), com a cota do campo em foco mudando. Antes os campos mostravam a treliça genérica."""
from __future__ import annotations

from functools import partial

from PySide6.QtCore import QPointF

from interface.dica_campo_pincel import campo, dec, degrau, destacar, fase, mm
from interface.dica_cena import Cena
from interface.dica_cena_util import CONCRETO, cota, etiqueta
from interface.dica_quadro import COR, parte

SOLO, ATERRO, PILAR = "#d7ccc8", "#bcaaa4", "#90a4ae"
LEG = QPointF(130, 130)


# ---- corte ----------------------------------------------------------------------------------------------------------
def _corte(q, A=180.0, h=34.0, h0=34.0, a0=30.0, hs=0.0, hp=0.0, ap=0.0, cob=0.0, molas=False):
    """Corte da sapata (px): base de largura A, altura h na face do pilar e h0 na borda; aterro hs; pedestal."""
    cx, yb = q.W / 2, 112.0
    x0, x1 = cx - A / 2, cx + A / 2
    lp = max(a0, ap) / 2 + 6
    q.poligono([QPointF(4, yb), QPointF(q.W - 4, yb), QPointF(q.W - 4, q.H - 4), QPointF(4, q.H - 4)], SOLO, 255)
    if hs > 0:
        q.poligono([QPointF(x0 - 10, yb - h0), QPointF(x1 + 10, yb - h0), QPointF(x1 + 10, yb - h - hs),
                    QPointF(x0 - 10, yb - h - hs)], ATERRO, 200)
    q.poligono([QPointF(x0, yb), QPointF(x1, yb), QPointF(x1, yb - h0), QPointF(cx + lp, yb - h),
                QPointF(cx - lp, yb - h), QPointF(x0, yb - h0)], CONCRETO, 255, borda="#78909c")
    topo = yb - h
    if hp > 0:
        q.poligono([QPointF(cx - ap / 2, topo), QPointF(cx + ap / 2, topo), QPointF(cx + ap / 2, topo - hp),
                    QPointF(cx - ap / 2, topo - hp)], "#b0bec5", 255, borda="#78909c")
        topo -= hp
    q.poligono([QPointF(cx - a0 / 2, topo), QPointF(cx + a0 / 2, topo), QPointF(cx + a0 / 2, 6),
                QPointF(cx - a0 / 2, 6)], PILAR, 255, borda="#607d8b")
    if cob > 0:
        q.linha(QPointF(x0 + 6, yb - cob), QPointF(x1 - 6, yb - cob), "#212121", 2.0)
    if molas:
        for k in range(6):
            x = x0 + 10 + (A - 20) * k / 5
            pts = [QPointF(x, yb + 2 + 3 * i) + QPointF(4 if i % 2 else -4, 0) for i in range(6)]
            for a, b in zip(pts, pts[1:]):
                q.linha(a, b, "#6d4c41", 1.2)
    return cx, yb, x0, x1, topo


def _planta(q, A=150.0, B=96.0, a0=30.0, b0=24.0, ap=0.0, bp=0.0):
    cx, cy = q.W / 2, 66.0
    q.poligono([QPointF(cx - A / 2, cy - B / 2), QPointF(cx + A / 2, cy - B / 2), QPointF(cx + A / 2, cy + B / 2),
                QPointF(cx - A / 2, cy + B / 2)], CONCRETO, 255, borda="#78909c")
    if ap:
        q.poligono([QPointF(cx - ap / 2, cy - bp / 2), QPointF(cx + ap / 2, cy - bp / 2),
                    QPointF(cx + ap / 2, cy + bp / 2), QPointF(cx - ap / 2, cy + bp / 2)], "#b0bec5", 255,
                   borda="#607d8b")
    q.poligono([QPointF(cx - a0 / 2, cy - b0 / 2), QPointF(cx + a0 / 2, cy - b0 / 2), QPointF(cx + a0 / 2, cy + b0 / 2),
                QPointF(cx - a0 / 2, cy + b0 / 2)], PILAR, 255, borda="#455a64")
    return cx, cy


def _dim_planta(q, t, var):
    """A, B, a0, b0, ap, bp: a dimensão do campo cresce e diminui na planta."""
    s = fase(t)
    g = {"A": dict(A=110 + 80 * s), "B": dict(B=60 + 46 * s), "a0": dict(a0=20 + 30 * s), "b0": dict(b0=16 + 30 * s),
         "ap": dict(ap=40 + 30 * s, bp=34), "bp": dict(ap=46, bp=30 + 30 * s)}[var]
    k = dict(A=150.0, B=96.0, a0=30.0, b0=24.0)
    k.update(g)
    cx, cy = _planta(q, **k)
    mmv = {"A": 1200 + 1000 * s, "B": 800 + 700 * s, "a0": 200 + 400 * s, "b0": 200 + 400 * s, "ap": 500 + 400 * s,
           "bp": 500 + 400 * s}[var]
    if var in ("A", "a0", "ap"):
        w = k[var]
        y = cy + (k["B"] / 2 + 4 if var == "A" else -k.get("bp" if var == "ap" else "b0", 24) / 2)
        destacar(q, QPointF(cx - w / 2, y), QPointF(cx + w / 2, y), mm(mmv), 10 if var == "A" else -10)
    else:
        w = k[var]
        x = cx + (k["A"] / 2 + 4 if var == "B" else k.get("ap" if var == "bp" else "a0", 30) / 2)
        destacar(q, QPointF(x, cy + w / 2), QPointF(x, cy - w / 2), mm(mmv), 12)


def _dim_corte(q, t, var):
    """h, h0, hs, hp, cobrimento: a altura do campo muda no corte."""
    s = fase(t)
    k = dict(h=34.0, h0=34.0)
    if var == "h":
        k.update(h=22 + 30 * s, h0=18)
    elif var == "h0":
        k.update(h=40, h0=10 + 28 * s)
    elif var == "hs":
        k.update(hs=8 + 30 * s)
    elif var == "hp":
        k.update(h=26, h0=26, hp=10 + 34 * s, ap=46)
    elif var == "cob":
        k.update(cob=4 + 10 * s)
    cx, yb, x0, x1, _topo = _corte(q, **k)
    if var == "h":
        destacar(q, QPointF(cx + 21, yb), QPointF(cx + 21, yb - k["h"]), mm(400 + 500 * s), -14)
    elif var == "h0":
        destacar(q, QPointF(x1, yb), QPointF(x1, yb - k["h0"]), mm(200 + 500 * s), -12)
    elif var == "hs":
        destacar(q, QPointF(x0 - 10, yb - k["h"]), QPointF(x0 - 10, yb - k["h"] - k["hs"]), mm(200 + 800 * s), 12)
    elif var == "hp":
        destacar(q, QPointF(cx + 23, yb - 26), QPointF(cx + 23, yb - 26 - k["hp"]), mm(300 + 900 * s), -14)
    else:
        destacar(q, QPointF(x0 + 20, yb), QPointF(x0 + 20, yb - k["cob"]), mm(30 + 50 * s), 12)


def _barras(q, t, var, dirx=True):
    """Barras em planta: espaçamento (s), quantidade (n) ou bitola (Ø) mudando."""
    s = fase(t)
    cx, cy = _planta(q, A=170, B=100)
    n = {"s": 4 + round(6 * (1 - s)), "n": 3 + degrau(t, 6, 0.6), "phi": 7}[var]
    phi = 1.2 + 2.6 * s if var == "phi" else 1.6
    for i in range(n):
        u = (i + 0.5) / n
        if dirx:
            y = cy - 46 + 92 * u
            q.linha(QPointF(cx - 80, y), QPointF(cx + 80, y), "#37474f", phi)
        else:
            x = cx - 80 + 160 * u
            q.linha(QPointF(x, cy - 46), QPointF(x, cy + 46), "#37474f", phi)
    passo = (92 if dirx else 160) / n
    if var == "s":
        a = QPointF(cx + 88, cy - 46 + passo * 0.5) if dirx else QPointF(cx - 80 + passo * 0.5, cy + 52)
        b = a + (QPointF(0, passo) if dirx else QPointF(passo, 0))
        destacar(q, a, b, mm(1500 / n), -10 if dirx else 10)
    elif var == "n":
        q.destaque = f"{n} barras"
        etiqueta(q, QPointF(cx, 10), q.destaque, "#c51162")
    else:
        q.destaque = "Ø " + dec(8 + 12 * s, 0)
        etiqueta(q, QPointF(cx, 10), q.destaque, "#c51162")


def _sigma(q, t):
    """σadm: o diagrama de tensões no solo cresce até o limite."""
    s = fase(t)
    cx, yb, x0, x1, _ = _corte(q, A=150, h=30, h0=30)
    for k in range(7):
        x = x0 + (x1 - x0) * k / 6
        q.seta(QPointF(x, yb + 4 + 18 * s), QPointF(x, yb + 2), COR["carga"], 1.4)
    q.destaque = mm(100 + 300 * s) + " kPa"
    etiqueta(q, QPointF(cx, 120), "σ = " + q.destaque, "#c51162")


def _gama(q, t):
    """γs: o aterro pesa sobre a sapata (setas do peso crescendo)."""
    s = fase(t)
    cx, yb, x0, x1, _ = _corte(q, A=170, hs=30)
    for x in (x0 + 12, x0 + 34, x1 - 34, x1 - 12):
        q.seta(QPointF(x, yb - 66), QPointF(x, yb - 66 + 10 + 16 * s), COR["carga"], 1.6)
    q.destaque = dec(14 + 8 * s, 1) + " kN/m³"
    etiqueta(q, QPointF(cx, 14), "γs = " + q.destaque, "#c51162")


def _mu(q, t):
    """μ: a força horizontal contra o atrito μ·N na base."""
    s = fase(t)
    cx, yb, x0, x1, topo = _corte(q, A=150, h=30, h0=30)
    q.seta(QPointF(cx - 60, 30), QPointF(cx - 16, 30), COR["carga"], 2.0)
    q.seta(QPointF(x1, yb - 4), QPointF(x1 - 30 - 50 * s, yb - 4), "#2e7d32", 2.4)
    q.destaque = "μ = " + dec(0.3 + 0.4 * s)
    etiqueta(q, QPointF(cx, 120), q.destaque + " · N", "#2e7d32")


def _molas(q, t):
    """kv / Apoio elástico: o apoio vira molas sob a base."""
    s = fase(t)
    ligado = degrau(t, 2, 1.5) == 1
    cx, yb, *_ = _corte(q, A=160, molas=ligado)
    q.destaque = "kv = " + mm(10000 + 40000 * s) if ligado else "apoio rígido"
    etiqueta(q, QPointF(cx, 14), q.destaque, "#c51162")


def _toggle(q, t, oque):
    """Opções da sapata (pedestal, malha superior, ganchos, dimensionar): com e sem."""
    lig = degrau(t, 2, 1.5) == 1
    if oque == "pedestal":
        _corte(q, h=26, h0=26, hp=40 if lig else 0, ap=46)
    elif oque == "malha_sup":
        cx, yb, x0, x1, _ = _corte(q, h=40, h0=40, cob=6)
        if lig:
            q.linha(QPointF(x0 + 6, yb - 34), QPointF(x1 - 6, yb - 34), "#d81b60", 2.0)
    elif oque == "ganchos":
        cx, yb, x0, x1, _ = _corte(q, h=40, h0=40, cob=6)
        if lig:
            for x, d in ((x0 + 6, 0), (x1 - 6, 0)):
                q.linha(QPointF(x, yb - 6), QPointF(x + d, yb - 26), "#d81b60", 2.0)
    elif oque == "auto":
        k = degrau(t, 4, 0.8)
        cx, cy = _planta(q, A=90 + 30 * k, B=60 + 16 * k)
        ok = k == 3
        etiqueta(q, QPointF(cx, 124), ("σ ≤ σadm ✓" if ok else "σ > σadm"), "#2e7d32" if ok else "#c62828")
        lig = k
    else:                                                               # armadura automática
        k = degrau(t, 3, 1.0)
        _planta(q, A=170, B=100)
        n = (5, 7, 9)[k]
        for i in range(n):
            y = 66 - 46 + 92 * (i + 0.5) / n
            q.linha(QPointF(50, y), QPointF(210, y), "#37474f", (2.6, 2.0, 1.6)[k])
        etiqueta(q, QPointF(130, 10), ("Ø16 c/ 300", "Ø12,5 c/ 200", "Ø10 c/ 150")[k], "#c51162")
        lig = k
    q.destaque = str(lig)


def _arranques(q, t, var):
    s = fase(t)
    cx, yb, x0, x1, topo = _corte(q, h=40, h0=30, a0=34)
    n = 2 + degrau(t, 3, 1.0) if var == "n" else 3
    phi = 1.4 + 2.2 * s if var == "phi" else 1.8
    for i in range(n):
        x = cx - 12 + 24 * i / (n - 1)
        q.linha(QPointF(x, 10), QPointF(x, yb - 8), "#d81b60", phi)
        q.linha(QPointF(x, yb - 8), QPointF(x + (10 if i >= n / 2 else -10), yb - 8), "#d81b60", phi)
    q.destaque = f"{n} arranques" if var == "n" else "Ø " + dec(10 + 15 * s, 0)
    etiqueta(q, QPointF(cx + 70, 30), q.destaque, "#c51162")


TIPOS = {"sap_" + k: campo(partial(_dim_planta, var=k)) for k in ("A", "B", "a0", "b0", "ap", "bp")}
TIPOS.update({"sap_" + k: campo(partial(_dim_corte, var=k)) for k in ("h", "h0", "hs", "hp", "cob")})
TIPOS.update({f"sap_{v}_{d}": campo(partial(_barras, var=v, dirx=d == "A")) for v in ("s", "n", "phi")
              for d in ("A", "B")})
TIPOS.update({"sap_sigma": campo(_sigma), "sap_gama": campo(_gama), "sap_mu": campo(_mu), "sap_molas": campo(_molas),
              "sap_arr_n": campo(partial(_arranques, var="n")), "sap_arr_phi": campo(partial(_arranques, var="phi"))})
TIPOS.update({"sap_" + k: campo(partial(_toggle, oque=k)) for k in ("pedestal", "malha_sup", "ganchos", "auto",
                                                                      "arm_auto")})


# ---- botão Sapata (aba 4) --------------------------------------------------------------------------------------------
SAPATA = Cena((("espera", 0.2), ("ir", 0.5, 0.1), ("clique",), ("mostra", "sapata", 0.6), ("mostra", "solo", 0.8),
               ("mostra", "ok", 0.4)))


def sapata(q):
    """Quadro do botão Sapata: clica no apoio do pilar, a sapata aparece e o solo responde."""
    e = q.e
    s = e.s("sapata")
    cx, yb, x0, x1, _ = _corte(q, A=40 + 140 * s, h=8 + 26 * s, h0=8 + 18 * s)
    for k in range(7):
        if parte(e.s("solo"), k, 7) > 0:
            x = x0 + (x1 - x0) * k / 6
            q.seta(QPointF(x, yb + 20), QPointF(x, yb + 2), COR["carga"], 1.4)
    if e.tem("sapata"):
        cota(q, QPointF(x0, yb - 40), QPointF(x1, yb - 40), "A = " + mm(600 + 1400 * s), -6)
    if e.tem("ok"):
        etiqueta(q, QPointF(cx + 80, 22), "σ ≤ σadm ✓", "#2e7d32")
    q.rotulo([("sapata", LEG, "sapata no apoio do pilar"), ("solo", LEG, "tensão no solo, tombamento")])


CENAS = {"sapata": (SAPATA, sapata)}
