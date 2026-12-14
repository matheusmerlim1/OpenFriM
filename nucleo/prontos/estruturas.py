"""Modelos prontos de estruturas: viga contínua, treliça, pórtico, prédio e galpão."""
from __future__ import annotations
import numpy as np
from nucleo.modelador import adicionar_no, carga_distribuida, carga_nodal, definir_apoio, definir_rotulas, novo_modelo
from nucleo.prontos.base import NORMAS_TELHADO, ROTULA_I, ROTULA_J, _apoio, _barra, _carregamento, _meio, _sec, _sobrecarga


# ---- geradores ------------------------------------------------------------------------------------------------------
def viga_continua(v: dict):
    m = novo_modelo()
    s = _sec(m, v["perfil"])
    n, L = int(v["vaos"]), v["vao"] * 1000
    fs = [_barra(m, (k * L, 0, 0), ((k + 1) * L, 0, 0), s) for k in range(n)]
    definir_apoio(m, adicionar_no(m, 0, 0, 0), (True, True, True, True, False, False))     # fixo (com torção)
    for k in range(1, n + 1):                                   # roletes nos demais apoios (só vertical + fora do plano)
        definir_apoio(m, adicionar_no(m, k * L, 0, 0), (False, True, True, True, False, False))
    _carregamento(m, v["q"] > 0)
    for f in fs:
        if v["q"] > 0:
            carga_distribuida(m, "LIVE", f, "Gravity", v["q"])
    return m


def trelica_plana(v: dict):
    """Banzos superior e inferior com n painéis; montantes e diagonais conforme o tipo; todas as barras rotuladas
    (exceto banzos, que são contínuos) — apoios: fixo na esquerda, rolete na direita."""
    m = novo_modelo()
    sb, sd = _sec(m, v["banzo"]), _sec(m, v["diagonal"])
    n, p, h = int(v["paineis"]), v["painel"] * 1000, v["altura"] * 1000
    tipo = v["tipo"]
    inf = [(k * p, 0, 0) for k in range(n + 1)]
    sup = [(k * p, 0, h) for k in range(n + 1)]
    for k in range(n):
        _barra(m, inf[k], inf[k + 1], sb)
        _barra(m, sup[k], sup[k + 1], sb)
    alma = []
    if tipo == "Warren":                                        # diagonais alternadas, sem montantes internos
        alma += [_barra(m, inf[0], sup[0], sd), _barra(m, inf[n], sup[n], sd)]
        for k in range(n):
            alma.append(_barra(m, inf[k], sup[k + 1], sd) if k % 2 == 0 else _barra(m, sup[k], inf[k + 1], sd))
    else:
        alma += [_barra(m, inf[k], sup[k], sd) for k in range(n + 1)]
        for k in range(n):
            desce_ao_centro = (k < n / 2)                       # Pratt: diagonais descem para o centro (tracionadas)
            if (tipo == "Pratt") == desce_ao_centro:
                alma.append(_barra(m, sup[k], inf[k + 1], sd))
            else:
                alma.append(_barra(m, inf[k], sup[k + 1], sd))
    for f in alma:
        definir_rotulas(m, f, ROTULA_I, ROTULA_J)
    definir_apoio(m, adicionar_no(m, *inf[0]), (True, True, True, True, False, False))
    definir_apoio(m, adicionar_no(m, *inf[n]), (False, True, True, True, False, False))
    for k in range(1, n):                                       # fora do plano: banzo superior travado
        definir_apoio(m, adicionar_no(m, *sup[k]), (False, True, False, False, False, False))
    _carregamento(m, v["P"] > 0)
    if v["P"] > 0:
        for k in range(n + 1):
            F = v["P"] * 1e3 * (0.5 if k in (0, n) else 1.0)
            carga_nodal(m, "LIVE", adicionar_no(m, *sup[k]), [0, 0, -F, 0, 0, 0])
    return m


def portico_plano(v: dict):
    m = novo_modelo()
    sp, sv = _sec(m, v["pilar"]), _sec(m, v["viga"])
    nv, B = int(v["vaos"]), v["vao"] * 1000
    np_, H = int(v["pavimentos"]), v["pe_direito"] * 1000
    for k in range(nv + 1):
        for a in range(np_):
            _barra(m, (k * B, 0, a * H), (k * B, 0, (a + 1) * H), sp)
    vigas = [_barra(m, (k * B, 0, a * H), ((k + 1) * B, 0, a * H), sv) for a in range(1, np_ + 1) for k in range(nv)]
    _apoio(m, [(k * B, 0, 0) for k in range(nv + 1)], v["apoio"])
    for k in range(nv + 1):                                     # pórtico plano: travado fora do plano em cada nível
        for a in range(1, np_ + 1):
            definir_apoio(m, adicionar_no(m, k * B, 0, a * H), (False, True, False, False, False, False))
    _carregamento(m, v["q"] > 0)
    if v["q"] > 0:
        for f in vigas:
            carga_distribuida(m, "LIVE", f, "Gravity", v["q"])
    return m


def predio(v: dict):
    """Pórtico espacial: grade de pilares nx × ny vãos, n pavimentos, vigas nas duas direções em cada piso;
    contraventamento em X nas fachadas (opcional)."""
    m = novo_modelo()
    sp, sv = _sec(m, v["pilar"]), _sec(m, v["viga"])
    nx, Bx = int(v["vaos_x"]), v["vao_x"] * 1000
    ny, By = int(v["vaos_y"]), v["vao_y"] * 1000
    na, H = int(v["pavimentos"]), v["pe_direito"] * 1000
    for i in range(nx + 1):
        for j in range(ny + 1):
            for a in range(na):
                _barra(m, (i * Bx, j * By, a * H), (i * Bx, j * By, (a + 1) * H), sp)
    vigas = []
    for a in range(1, na + 1):
        z = a * H
        for j in range(ny + 1):
            vigas += [_barra(m, (i * Bx, j * By, z), ((i + 1) * Bx, j * By, z), sv) for i in range(nx)]
        for i in range(nx + 1):
            vigas += [_barra(m, (i * Bx, j * By, z), (i * Bx, (j + 1) * By, z), sv) for j in range(ny)]
    if v["contraventamento"]:
        sc = _sec(m, v["diagonal"])
        for a in range(na):
            z0, z1 = a * H, (a + 1) * H
            for j in (0, ny):                                   # fachadas em X: 1º vão
                for f in (_barra(m, (0, j * By, z0), (Bx, j * By, z1), sc),
                          _barra(m, (Bx, j * By, z0), (0, j * By, z1), sc)):
                    definir_rotulas(m, f, ROTULA_I, ROTULA_J)
            for i in (0, nx):                                   # fachadas em Y: 1º vão
                for f in (_barra(m, (i * Bx, 0, z0), (i * Bx, By, z1), sc),
                          _barra(m, (i * Bx, By, z0), (i * Bx, 0, z1), sc)):
                    definir_rotulas(m, f, ROTULA_I, ROTULA_J)
    _apoio(m, [(i * Bx, j * By, 0) for i in range(nx + 1) for j in range(ny + 1)], v["apoio"])
    _carregamento(m, v["q"] > 0)
    if v["q"] > 0:
        for f in vigas:
            carga_distribuida(m, "LIVE", f, "Gravity", v["q"])
    return m


def galpao(v: dict):
    """Galpão: n pórticos de alma cheia com cobertura em duas águas (pilares + 2 vigas inclinadas até a cumeeira),
    ligados por terças no topo dos pilares e na cumeeira; contraventamento em X (opcional) nas paredes laterais e nas
    duas águas dos vãos das pontas — sem ele, com base rotulada e terças rotuladas, o galpão é um mecanismo na direção
    longitudinal (flambagem com fator 0; achado em 14/dez)."""
    m = novo_modelo()
    sp, sv, st = _sec(m, v["pilar"]), _sec(m, v["viga"]), _sec(m, v["terca"])
    B, H, hc = v["vao"] * 1000, v["altura"] * 1000, v["flecha_cobertura"] * 1000
    n, e = int(v["porticos"]), v["espacamento"] * 1000
    vigas = []
    for k in range(n):
        y = k * e
        _barra(m, (0, y, 0), (0, y, H), sp)
        _barra(m, (B, y, 0), (B, y, H), sp)
        vigas += [_barra(m, (0, y, H), (B / 2, y, H + hc), sv), _barra(m, (B / 2, y, H + hc), (B, y, H), sv)]
    for k in range(n - 1):
        for x, z in ((0, H), (B / 2, H + hc), (B, H)):
            f = _barra(m, (x, k * e, z), (x, (k + 1) * e, z), st)
            definir_rotulas(m, f, ROTULA_I, ROTULA_J)
    if v.get("contraventamento", True):
        sd = _sec(m, v["diagonal"])
        for k in sorted({0, n - 2}):                            # vãos das pontas (um só se houver 2 pórticos)
            y0, y1 = k * e, (k + 1) * e
            for a, b in (((0, 0), (0, H)), ((B, 0), (B, H)),    # paredes laterais
                         ((0, H), (B / 2, H + hc)), ((B, H), (B / 2, H + hc))):   # águas da cobertura
                for p0, p1 in (((a[0], y0, a[1]), (b[0], y1, b[1])), ((a[0], y1, a[1]), (b[0], y0, b[1]))):
                    definir_rotulas(m, _barra(m, p0, p1, sd), ROTULA_I, ROTULA_J)
    _apoio(m, [(x, k * e, 0) for k in range(n) for x in (0, B)], v["apoio"])
    areas, _ = _sobrecarga(m, v, NORMAS_TELHADO)
    cos = (B / 2) / np.hypot(B / 2, hc)                         # carga em projeção horizontal → por metro de viga
    for sc, q in areas:
        for f in vigas:
            y = _meio(m, f)[1]
            trib = e / 2 if (abs(y) < 1e-6 or abs(y - (n - 1) * e) < 1e-6) else e
            carga_distribuida(m, sc, f, "Gravity", q * trib / 1000 * cos)
    return m
