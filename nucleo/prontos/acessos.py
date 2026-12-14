"""Modelos prontos de acessos e racks: escada, plataforma, escada marinheiro, passarela e pipe rack."""
from __future__ import annotations
import numpy as np
from nucleo.conversor_sap import Padrao
from nucleo.modelador import (APOIOS, adicionar_no, carga_distribuida, carga_nodal, definir_apoio,
    definir_combinacao, definir_rotulas, novo_modelo)
from nucleo.prontos.base import CATEGORIAS_N2891, NORMAS_ESCADA, NORMAS_MARINHEIRO, NORMAS_PASSARELA, NORMAS_PLATAFORMA, ROTULA_I, ROTULA_J, _apoio, _barra, _meio, _pontual, _sec, _secao_chapa, _secao_redonda, _sobrecarga, fs_n2891


def escada(v: dict):
    """Escada de 1 lance: duas longarinas inclinadas (plano XZ, em y = 0 e y = largura) ligadas pelos degraus
    (barras transversais rígidas). Nº de degraus = altura ÷ espelho máximo, arredondado para cima. Base rotulada;
    topo apoiado na estrutura existente (rótula) ou num patamar com 2 pilares. Sobrecarga de área (kN/m²) sobre os
    degraus pela largura de influência (piso); guarda-corpo como peso nas longarinas (DEAD), sem rigidez."""
    m = novo_modelo()
    sl, sd = _sec(m, v["longarina"]), _sec(m, v["degrau"])
    H, L, W = v["altura"] * 1000, v["projecao"] * 1000, v["largura"] * 1000
    n = max(2, int(np.ceil(H / (v["espelho_max"] * 1000) - 1e-9)))
    piso = L / n
    pts = [(k * piso, k * H / n) for k in range(n + 1)]
    longs = []
    for y in (0.0, W):
        longs += [_barra(m, (pts[k][0], y, pts[k][1]), (pts[k + 1][0], y, pts[k + 1][1]), sl) for k in range(n)]
    degraus = [_barra(m, (x, 0, z), (x, W, z), sd) for x, z in pts[1:]]
    for y in (0.0, W):
        definir_apoio(m, adicionar_no(m, 0, y, 0), APOIOS["Rótula (fixo)"])
    Lp = v["patamar"] * 1000
    vigas_patamar = []
    if Lp > 0:                                                  # patamar no topo com 2 pilares
        sp = _sec(m, v["pilar"])
        for y in (0.0, W):
            longs.append(_barra(m, (L, y, H), (L + Lp, y, H), sl))
            _barra(m, (L + Lp, y, 0), (L + Lp, y, H), sp)
            definir_apoio(m, adicionar_no(m, L + Lp, y, 0), APOIOS[v["apoio"]])
        vigas_patamar = [_barra(m, (L + Lp, 0, H), (L + Lp, W, H), sd)]
    else:
        for y in (0.0, W):
            definir_apoio(m, adicionar_no(m, L, y, H), APOIOS["Rótula (fixo)"])
    areas, pontos = _sobrecarga(m, v, NORMAS_ESCADA)
    trib = {f: piso for f in degraus}
    trib[degraus[-1]] = piso / 2 + Lp / 2                       # último degrau = borda do patamar
    for f in vigas_patamar:
        trib[f] = Lp / 2
    for f, t in trib.items():
        if t <= 0:
            continue
        for sc, q in areas:
            carga_distribuida(m, sc, f, "Gravity", q * t / 1000)
        if v["piso"] > 0:
            carga_distribuida(m, "DEAD", f, "Gravity", v["piso"] * t / 1000)
    for pc, P in pontos:                                        # no meio do degrau do meio do lance
        _pontual(m, pc, degraus[len(degraus) // 2], P)
    if v["guarda_corpo"] > 0:
        for f in longs:
            carga_distribuida(m, "DEAD", f, "Gravity", v["guarda_corpo"])
    return m


def plataforma(v: dict):
    """Plataforma elevada: pilares numa grade nx × ny, vigas principais nas duas direções no topo e vigas
    secundárias (rotuladas) em Y espaçadas de no máximo `espacamento`. Carga de área (LIVE) e peso do piso (DEAD)
    distribuídos nas vigas em Y pela largura de influência; guarda-corpo como peso no perímetro (DEAD), sem rigidez.
    Contraventamento em X opcional entre os pilares de canto."""
    m = novo_modelo()
    sp, sv, ss = _sec(m, v["pilar"]), _sec(m, v["viga"]), _sec(m, v["secundaria"])
    nx, ny = int(v["vaos_x"]), int(v["vaos_y"])
    Cx, Cy, H = v["comprimento"] * 1000, v["largura"] * 1000, v["altura"] * 1000
    e = v["espacamento"] * 1000
    xc = [Cx * i / nx for i in range(nx + 1)]
    yc = [Cy * j / ny for j in range(ny + 1)]
    xs = []                                                     # posições das vigas em Y (principais + secundárias)
    for i in range(nx):
        k = max(1, int(np.ceil((xc[i + 1] - xc[i]) / e - 1e-9)))
        xs += [xc[i] + (xc[i + 1] - xc[i]) * t / k for t in range(k)]
    xs.append(xc[-1])
    for x in xc:
        for y in yc:
            _barra(m, (x, y, 0), (x, y, H), sp)
    vx = {}
    for y in yc:
        for a, b in zip(xs[:-1], xs[1:]):
            vx[_barra(m, (a, y, H), (b, y, H), sv)] = y
    vy = {}
    for x in xs:
        princ = any(abs(x - c) < 1e-6 for c in xc)
        for a, b in zip(yc[:-1], yc[1:]):
            f = _barra(m, (x, a, H), (x, b, H), sv if princ else ss)
            if not princ:
                definir_rotulas(m, f, ROTULA_I, ROTULA_J)
            vy[f] = x
    if v["contraventamento"]:
        sc = _sec(m, v["diagonal"])
        for y in (yc[0], yc[-1]):
            for f in (_barra(m, (xc[0], y, 0), (xc[1], y, H), sc), _barra(m, (xc[1], y, 0), (xc[0], y, H), sc)):
                definir_rotulas(m, f, ROTULA_I, ROTULA_J)
        for x in (xc[0], xc[-1]):
            for f in (_barra(m, (x, yc[0], 0), (x, yc[1], H), sc), _barra(m, (x, yc[1], 0), (x, yc[0], H), sc)):
                definir_rotulas(m, f, ROTULA_I, ROTULA_J)
    _apoio(m, [(x, y, 0) for x in xc for y in yc], v["apoio"])
    areas, pontos = _sobrecarga(m, v, NORMAS_PLATAFORMA)
    for f, x in vy.items():
        k = xs.index(next(c for c in xs if abs(c - x) < 1e-6))
        t = ((xs[k] - xs[k - 1]) / 2 if k > 0 else 0) + ((xs[k + 1] - xs[k]) / 2 if k < len(xs) - 1 else 0)
        for sc, q in areas:
            carga_distribuida(m, sc, f, "Gravity", q * t / 1000)
        if v["piso"] > 0:
            carga_distribuida(m, "DEAD", f, "Gravity", v["piso"] * t / 1000)
    if v["guarda_corpo"] > 0:
        for f, y in vx.items():
            if y in (yc[0], yc[-1]):
                carga_distribuida(m, "DEAD", f, "Gravity", v["guarda_corpo"])
        for f, x in vy.items():
            if abs(x - xs[0]) < 1e-6 or abs(x - xs[-1]) < 1e-6:
                carga_distribuida(m, "DEAD", f, "Gravity", v["guarda_corpo"])
    f = min(vy, key=lambda f: abs(vy[f] - Cx / 2) + abs(_meio(m, f)[1] - Cy / 2) / 10)
    for pc, P in pontos:                                        # meio da viga em Y mais perto do centro
        _pontual(m, pc, f, P)
    return m


def escada_marinheiro(v: dict):
    """Escada marinheiro (vertical) no plano YZ: dois montantes de barra chata, degraus de barra redonda a cada
    `passo`, suportes horizontais até a parede (engastados nela) a cada `suportes` m; base apoiada no piso (opcional).
    Gaiola só como peso nos montantes (DEAD). Carga concentrada da norma no meio do degrau a meia altura."""
    m = novo_modelo()
    w, H, p = v["largura"] * 1000, v["altura"] * 1000, v["passo"] * 1000
    d, s_sup = v["afastamento"] * 1000, v["suportes"] * 1000
    sm = _secao_chapa(m, f"BC{v['chata_b']:g}X{v['chata_t']:g}", v["chata_b"], v["chata_t"])
    sd = _secao_redonda(m, f"RD{v['redondo']:g}", v["redondo"])
    zs = sorted({round(k * p, 3) for k in range(1, int(H // p) + 1)})
    nsup = max(1, int(np.ceil(H / s_sup - 1e-9)))
    zsup = sorted({round(H * k / nsup, 3) for k in range(1 if v["base_no_piso"] else 0, nsup + 1)} - {0.0}
                  | ({0.0} if not v["base_no_piso"] else set()))
    niveis = sorted(set(zs) | set(zsup) | {0.0, H})
    mont = []
    for y in (0.0, w):
        mont += [_barra(m, (0, y, a), (0, y, b), sm) for a, b in zip(niveis[:-1], niveis[1:])]
    degraus = [_barra(m, (0, 0, z), (0, w, z), sd) for z in zs]
    sup = _sec(m, v["suporte"])
    for z in zsup:
        for y in (0.0, w):
            _barra(m, (0, y, z), (-d, y, z), sup)
            definir_apoio(m, adicionar_no(m, -d, y, z), APOIOS["Engaste"])
    if v["base_no_piso"]:
        for y in (0.0, w):
            definir_apoio(m, adicionar_no(m, 0, y, 0), APOIOS["Rótula (fixo)"])
    _, pontos = _sobrecarga(m, v, NORMAS_MARINHEIRO)
    for pc, P in pontos:
        _pontual(m, pc, min(degraus, key=lambda f: abs(_meio(m, f)[2] - H / 2)), P)
    if v["gaiola"] > 0:
        for f in mont:
            carga_distribuida(m, "DEAD", f, "Gravity", v["gaiola"] / 2)        # metade em cada montante
    return m


def passarela(v: dict):
    """Passarela: duas vigas longitudinais (em X) com transversinas a cada `espacamento`, n vãos; apoiada na
    estrutura existente (altura 0: rótulas nas pontas de cada vão) ou em pórticos de 2 pilares. Sobrecarga de área
    nas transversinas pela largura de influência; guarda-corpo e piso só como peso (DEAD)."""
    m = novo_modelo()
    sv, st = _sec(m, v["viga"]), _sec(m, v["transversina"])
    n, L, W, H = int(v["vaos"]), v["vao"] * 1000, v["largura"] * 1000, v["altura"] * 1000
    k = max(1, int(np.ceil(L / (v["espacamento"] * 1000) - 1e-9)))
    xs = [L * i / k for i in range(n * k + 1)]
    longs = []
    for y in (0.0, W):
        longs += [_barra(m, (a, y, H), (b, y, H), sv) for a, b in zip(xs[:-1], xs[1:])]
    trans = {_barra(m, (x, 0, H), (x, W, H), st): x for x in xs}
    apoios_x = [L * i for i in range(n + 1)]
    if H > 0:
        sp = _sec(m, v["pilar"])
        for x in apoios_x:
            for y in (0.0, W):
                _barra(m, (x, y, 0), (x, y, H), sp)
        _apoio(m, [(x, y, 0) for x in apoios_x for y in (0.0, W)], v["apoio"])
    else:
        for i, x in enumerate(apoios_x):
            for y in (0.0, W):                                  # um apoio fixo, os outros deslizam em X
                definir_apoio(m, adicionar_no(m, x, y, 0), (i == 0, True, True, False, False, False))
    areas, pontos = _sobrecarga(m, v, NORMAS_PASSARELA)
    passo = L / k
    for f, x in trans.items():
        t = passo / 2 if (x < 1e-6 or abs(x - xs[-1]) < 1e-6) else passo
        for sc, q in areas:
            carga_distribuida(m, sc, f, "Gravity", q * t / 1000)
        if v["piso"] > 0:
            carga_distribuida(m, "DEAD", f, "Gravity", v["piso"] * t / 1000)
    if v["guarda_corpo"] > 0:
        for f in longs:
            carga_distribuida(m, "DEAD", f, "Gravity", v["guarda_corpo"])
    for pc, P in pontos:                                        # meio da viga longitudinal no meio do 1º vão
        for f in longs[:n * k]:
            x0, x1 = sorted((m.juntas[m.barras[f]["i"]][0], m.juntas[m.barras[f]["j"]][0]))
            if x0 <= L / 2 <= x1:
                _pontual(m, pc, f, P, frac=(L / 2 - x0) / (x1 - x0))
                break
    return m


def pipe_rack(v: dict):
    """Ponte de tubulação (pipe rack) ao longo de X: pórticos transversais no plano YZ a cada `a`, largura `b`,
    n níveis de vigas; vigas longitudinais nas linhas de pilares (rotuladas quando há contraventamento longitudinal
    em X no vão do meio). Cargas mínimas de pré-dimensionamento da Petrobras N-2891 (6.1): PO_N-2891 (operação:
    pl = k·a nas vigas transversais + Pc = 0,20·pl·b no meio; Rv = 0,2·pl·b no meio das longitudinais) e
    PAH_N-2891 (atrito: ph = fs·0,3·pl e Ph = 0,3·Pc longitudinais; Fh = fs·0,3·pl·b + 0,3·Pc transversal;
    Rh = 0,3·Rv). Combinações da Tabela 1 sem vento/ancoragem/teste: 1,4(Pp+Po+Pah) e 1,4(Pp+Po)."""
    m = novo_modelo()
    sp, stv, slg = _sec(m, v["pilar"]), _sec(m, v["viga"]), _sec(m, v["longitudinal"])
    n, a, b = int(v["porticos"]), v["a"] * 1000, v["b"] * 1000
    zs = [v["h1"] * 1000 + k * v["dh"] * 1000 for k in range(int(v["niveis"]))]
    xs = [k * a for k in range(n)]
    for x in xs:
        for y in (0.0, b):
            cotas = [0.0] + zs
            for z0, z1 in zip(cotas[:-1], cotas[1:]):
                _barra(m, (x, y, z0), (x, y, z1), sp)
    transv = [_barra(m, (x, 0, z), (x, b, z), stv) for x in xs for z in zs]
    cv = v["contraventamento"] and n >= 2
    longit = []
    for y in (0.0, b):
        for z in zs:
            for x0, x1 in zip(xs[:-1], xs[1:]):
                f = _barra(m, (x0, y, z), (x1, y, z), slg)
                if cv:
                    definir_rotulas(m, f, ROTULA_I, ROTULA_J)
                longit.append(f)
    if cv:
        sd = _sec(m, v["diagonal"])
        k = (n - 1) // 2
        cotas = [0.0] + zs
        for y in (0.0, b):
            for z0, z1 in zip(cotas[:-1], cotas[1:]):
                for f in (_barra(m, (xs[k], y, z0), (xs[k + 1], y, z1), sd),
                          _barra(m, (xs[k + 1], y, z0), (xs[k], y, z1), sd)):
                    definir_rotulas(m, f, ROTULA_I, ROTULA_J)
    _apoio(m, [(x, y, 0) for x in xs for y in (0.0, b)], v["apoio"])
    m.padroes["DEAD"].tipo = "Dead"
    pl = CATEGORIAS_N2891[v["categoria"]] * v["a"]              # kN/m
    Pc = 0.20 * pl * v["b"]                                     # kN
    Rv = 0.2 * pl * v["b"]
    fs = fs_n2891(int(v["ntubos"]))
    m.padroes["PO_N-2891"] = Padrao("PO_N-2891", 0.0, tipo="Live")
    m.padroes["PAH_N-2891"] = Padrao("PAH_N-2891", 0.0, tipo="Other")
    for f in transv:
        carga_distribuida(m, "PO_N-2891", f, "Gravity", pl)
        _pontual(m, "PO_N-2891", f, Pc)
        carga_distribuida(m, "PAH_N-2891", f, "X", fs * 0.30 * pl)
        _pontual(m, "PAH_N-2891", f, 0.30 * Pc, direcao="X")
        carga_nodal(m, "PAH_N-2891", m.barras[f]["i"], [0, (fs * 0.3 * pl * v["b"] + 0.3 * Pc) * 1e3, 0, 0, 0, 0])
    for f in longit:
        _pontual(m, "PO_N-2891", f, Rv)
        _pontual(m, "PAH_N-2891", f, 0.30 * Rv, direcao="X")
    definir_combinacao(m, "N2891_1", [("DEAD", 1.4), ("PO_N-2891", 1.4), ("PAH_N-2891", 1.4)])
    definir_combinacao(m, "N2891_2", [("DEAD", 1.4), ("PO_N-2891", 1.4)])
    return m
