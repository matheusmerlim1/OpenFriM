"""Modelos prontos para o "Novo" (como o New Model do SAP2000): o usuário escolhe o tipo de estrutura, as dimensões, os
perfis e os apoios, e o programa gera nós, barras, seções, apoios, padrões de carga (DEAD com peso próprio e a
sobrecarga) e as combinações — pronto para rodar.

Sobrecarga pela norma: escada, escada marinheiro, passarela, plataforma, galpão e pipe rack trazem a carga mínima da
norma escolhida, e o padrão de carga leva o nome da norma (ex.: SC_ISO14122-2, SC_NBR8800-B5.1, PO_N-2891). Valores e
itens conferidos no texto das normas (Projeto Uva: ISO 14122-2 4.2.5, ISO 14122-3 4.7.1/4.7.2, ABS Ergonomic
Notations Sec. 4 2.2.2/3.2, DNV-OS-C101 Ch.2 Sec.2 Tab. 1, NBR 8800 B.5.1, Petrobras N-2891 6.1).

Unidades: as dimensões entram em metros (como se digita) e as cargas em kN/m ou kN; o modelo fica em N e mm.
Eixo Z para cima; estruturas planas ficam no plano XZ.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .conversor_sap import DIRECOES, CargaPonto, Padrao
from .modelador import (APOIOS, adicionar_barra, adicionar_no, carga_distribuida, carga_nodal, catalogo,
                        definir_apoio, definir_combinacao, definir_rotulas, novo_modelo, secao_para)

ROTULA_I, ROTULA_J = ("M2I", "M3I"), ("M2J", "M3J")
TIPOS_APOIO = ["Engaste", "Rótula (fixo)"]
TIPOS_TRELICA = ["Pratt", "Howe", "Warren"]


@dataclass
class Param:
    chave: str
    rotulo: str
    tipo: str                  # "int" | "float" | "perfil" | "escolha" | "bool"
    padrao: object
    minimo: float = 0.0
    maximo: float = 1e6
    opcoes: list = field(default_factory=list)
    unidade: str = ""


@dataclass
class Modelo:
    chave: str
    nome: str
    descricao: str
    params: list
    gerar: object = None

    def padroes(self) -> dict:
        return {p.chave: p.padrao for p in self.params}


# ---- auxiliares -----------------------------------------------------------------------------------------------------
def _sec(m, perfil: str) -> str:
    if perfil not in catalogo() and perfil not in m.secoes:
        raise ValueError(f"perfil '{perfil}' não está no catálogo")
    return secao_para(m, perfil)


def _barra(m, a, b, secao) -> int:
    return adicionar_barra(m, adicionar_no(m, *a), adicionar_no(m, *b), secao)


def _carregamento(m, live: bool) -> None:
    """LIVE (sobrecarga) e a combinação COMB1 = DEAD + LIVE (ou só DEAD)."""
    m.padroes["DEAD"].tipo = "Dead"
    if live:
        m.padroes["LIVE"] = Padrao("LIVE", 0.0, tipo="Live")
        definir_combinacao(m, "COMB1", [("DEAD", 1.0), ("LIVE", 1.0)])
    else:
        definir_combinacao(m, "COMB1", [("DEAD", 1.0)])


# sobrecargas mínimas por norma: rótulo → (código para o nome do padrão, q em kN/m², carga concentrada em kN | None)
T_DNV = 9.80665                                                 # 1 t (DNV dá q em t/m² e PU em t)
MANUAL = "Manual (valor abaixo)"
NORMAS_PASSARELA = {
    "ISO 14122-2 (4.2.5) — 2,0 kN/m² + 1,5 kN": ("ISO14122-2", 2.0, 1.5),
    "ABS Ergonomic Notations (Sec.4 2.2.2) — 2,0 kN/m² + 1,5 kN": ("ABS-ERGO", 2.0, 1.5),
    "DNV-OS-C101 (Tab.1 d) passarelas — 0,35 t/m² + 0,35 t": ("DNV-C101-d", 0.35 * T_DNV, 0.35 * T_DNV),
    "DNV-OS-C101 (Tab.1 f) só inspeção — 0,25 t/m² + 0,25 t": ("DNV-C101-f", 0.25 * T_DNV, 0.25 * T_DNV),
    MANUAL: ("", None, None)}
NORMAS_PLATAFORMA = dict(list(NORMAS_PASSARELA.items())[:-1] + [
    ("DNV-OS-C101 (Tab.1 g) praça de máquinas — 0,8 t/m² + 0,8 t", ("DNV-C101-g", 0.8 * T_DNV, 0.8 * T_DNV)),
    ("DNV-OS-C101 (Tab.1 a) armazenagem/lay down — 1,2 t/m² + 1,8 t", ("DNV-C101-a", 1.2 * T_DNV, 1.8 * T_DNV)),
    (MANUAL, ("", None, None))])
NORMAS_ESCADA = {
    "ISO 14122-3 (4.7.1) — 1,5 kN/m² (pouco tráfego) + 1,5 kN no degrau": ("ISO14122-3", 1.5, 1.5),
    "ISO 14122-3 (4.7.1) — 5,0 kN/m² (com carga/tráfego intenso) + 1,5 kN": ("ISO14122-3", 5.0, 1.5),
    "DNV-OS-C101 (Tab.1 d) escadas — 0,35 t/m² + 0,35 t": ("DNV-C101-d", 0.35 * T_DNV, 0.35 * T_DNV),
    "DNV-OS-C101 (Tab.1 f) só inspeção — 0,25 t/m² + 0,25 t": ("DNV-C101-f", 0.25 * T_DNV, 0.25 * T_DNV),
    MANUAL: ("", None, None)}
NORMAS_MARINHEIRO = {
    "ABS Ergonomic Notations (Sec.4 3.2) — 90 kg concentrados": ("ABS-ERGO", None, 90 * 9.80665 / 1e3),
    MANUAL: ("", None, None)}
NORMAS_TELHADO = {
    "NBR 8800 (Anexo B.5.1) — 0,25 kN/m² em projeção horizontal": ("NBR8800-B5.1", 0.25, None),
    MANUAL: ("", None, None)}
CATEGORIAS_N2891 = {"I — φmed < 5 pol (pl = 2,0·a)": 2.0, "II — 5 a 7,5 pol (pl = 3,0·a)": 3.0,
                    "III — 7,5 a 9 pol (pl = 3,5·a)": 3.5, "IV — 9 a 12 pol (pl = 4,5·a)": 4.5,
                    "V — 12 a 14 pol (pl = 5,5·a)": 5.5}


def fs_n2891(ntubos: int) -> float:
    """Fator de simultaneidade do atrito (N-2891 Tabela 2): 1 a 3 tubos 1,00; 4 a 7 0,75; mais de 7 0,5."""
    return 1.0 if ntubos <= 3 else 0.75 if ntubos <= 7 else 0.5


def _sobrecarga(m, v, tabela) -> tuple:
    """Cria os padrões da sobrecarga escolhida e as combinações. Norma: SC_<norma> (área) e PC_<norma> (carga
    concentrada na posição desfavorável), COMB1 = DEAD + SC e COMB2 = DEAD + PC. Manual: LIVE com o valor digitado.
    Devolve (padrão de área | None, q kN/m², padrão concentrado | None, P kN)."""
    m.padroes["DEAD"].tipo = "Dead"
    cod, q, P = tabela[v["norma"]]
    if not cod:                                                  # manual
        q, P = v.get("q", 0.0), v.get("P", 0.0)
        sc, pc = ("LIVE" if q else None), ("LIVE" if P and not q else ("PC" if P else None))
    else:
        sc, pc = (f"SC_{cod}" if q else None), (f"PC_{cod}" if P else None)
    for nome in {sc, pc} - {None}:
        m.padroes[nome] = Padrao(nome, 0.0, tipo="Live")
    if sc:
        definir_combinacao(m, "COMB1", [("DEAD", 1.0), (sc, 1.0)])
    if pc and pc != sc:
        definir_combinacao(m, "COMB2" if sc else "COMB1", [("DEAD", 1.0), (pc, 1.0)])
    if not m.combos:
        definir_combinacao(m, "COMB1", [("DEAD", 1.0)])
    return sc, q or 0.0, pc, P or 0.0


def _pontual(m, padrao, f, P_kN, frac=0.5, direcao="Gravity"):
    """Carga concentrada (kN) na barra f, a uma fração do comprimento a partir do nó I."""
    b = m.barras[f]
    L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
    m.padroes[padrao].pontos.append(CargaPonto(f, DIRECOES[direcao], frac * L, P_kN * 1e3))


def _secao_chapa(m, nome, b, t):
    """Barra chata b × t (mm) — montante de escada marinheiro (eixo 3 na largura b)."""
    from .modelador import material_padrao
    if nome not in m.secoes:
        A = b * t
        J = b * t ** 3 / 3 * (1 - 0.63 * t / b)
        m.secoes[nome] = {"SectionName": nome, "Material": material_padrao(m), "Shape": "Rectangular", "t3": b,
                          "t2": t, "Area": A, "I33": t * b ** 3 / 12, "I22": b * t ** 3 / 12, "TorsConst": J,
                          "AS2": 5 / 6 * A, "AS3": 5 / 6 * A, "S33": t * b ** 2 / 6, "S22": b * t ** 2 / 6,
                          "Z33": t * b ** 2 / 4, "Z22": b * t ** 2 / 4}
    return nome


def _secao_redonda(m, nome, d):
    """Barra redonda maciça Ø d (mm) — degrau de escada marinheiro."""
    from .modelador import material_padrao, secao_parametrica
    if nome not in m.secoes:
        m.secoes[nome] = secao_parametrica(nome, "Pipe", material_padrao(m), d, tw=d / 2)
    return nome


def _apoio(m, pontos, tipo: str):
    for p in pontos:
        definir_apoio(m, adicionar_no(m, *p), APOIOS[tipo])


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
    ligados por terças no topo dos pilares e na cumeeira."""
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
    _apoio(m, [(x, k * e, 0) for k in range(n) for x in (0, B)], v["apoio"])
    sc, q, _, _ = _sobrecarga(m, v, NORMAS_TELHADO)
    if sc and q > 0:
        cos = (B / 2) / np.hypot(B / 2, hc)                     # carga em projeção horizontal → por metro de viga
        for f in vigas:
            y = _meio(m, f)[1]
            trib = e / 2 if (abs(y) < 1e-6 or abs(y - (n - 1) * e) < 1e-6) else e
            carga_distribuida(m, sc, f, "Gravity", q * trib / 1000 * cos)
    return m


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
    sc, q, pc, P = _sobrecarga(m, v, NORMAS_ESCADA)
    trib = {f: piso for f in degraus}
    trib[degraus[-1]] = piso / 2 + Lp / 2                       # último degrau = borda do patamar
    for f in vigas_patamar:
        trib[f] = Lp / 2
    for f, t in trib.items():
        if t <= 0:
            continue
        if sc and q > 0:
            carga_distribuida(m, sc, f, "Gravity", q * t / 1000)
        if v["piso"] > 0:
            carga_distribuida(m, "DEAD", f, "Gravity", v["piso"] * t / 1000)
    if pc and P > 0:                                            # no meio do degrau do meio do lance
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
    sc, q, pc, P = _sobrecarga(m, v, NORMAS_PLATAFORMA)
    for f, x in vy.items():
        k = xs.index(next(c for c in xs if abs(c - x) < 1e-6))
        t = ((xs[k] - xs[k - 1]) / 2 if k > 0 else 0) + ((xs[k + 1] - xs[k]) / 2 if k < len(xs) - 1 else 0)
        if sc and q > 0:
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
    if pc and P > 0:                                            # meio da viga em Y mais perto do centro
        f = min(vy, key=lambda f: abs(vy[f] - Cx / 2) + abs(_meio(m, f)[1] - Cy / 2) / 10)
        _pontual(m, pc, f, P)
    return m


def _meio(m, f):
    b = m.barras[f]
    return (m.juntas[b["i"]] + m.juntas[b["j"]]) / 2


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
    sc, q, pc, P = _sobrecarga(m, v, NORMAS_MARINHEIRO)
    if pc and P > 0:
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
    sc, q, pc, P = _sobrecarga(m, v, NORMAS_PASSARELA)
    passo = L / k
    for f, x in trans.items():
        t = passo / 2 if (x < 1e-6 or abs(x - xs[-1]) < 1e-6) else passo
        if sc and q > 0:
            carga_distribuida(m, sc, f, "Gravity", q * t / 1000)
        if v["piso"] > 0:
            carga_distribuida(m, "DEAD", f, "Gravity", v["piso"] * t / 1000)
    if v["guarda_corpo"] > 0:
        for f in longs:
            carga_distribuida(m, "DEAD", f, "Gravity", v["guarda_corpo"])
    if pc and P > 0:                                            # meio da viga longitudinal no meio do 1º vão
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


def _perfil(chave, rotulo, padrao):
    return Param(chave, rotulo, "perfil", padrao)


MODELOS = [
    Modelo("branco", "Em branco", "Começar do zero: desenhe as barras no esboço ou digite os nós.", [], None),
    Modelo("viga", "Viga contínua", "Viga com n vãos iguais, apoiada nas pontas e nos apoios intermediários.",
           [Param("vaos", "Nº de vãos", "int", 3, 1, 50), Param("vao", "Vão", "float", 6.0, 0.1, 200, unidade="m"),
            _perfil("perfil", "Perfil", "W310X38.7"),
            Param("q", "Sobrecarga (LIVE)", "float", 10.0, 0, 1e4, unidade="kN/m")], viga_continua),
    Modelo("trelica", "Treliça plana", "Treliça Pratt, Howe ou Warren com banzos paralelos, diagonais e montantes "
           "rotulados, fixa numa ponta e com rolete na outra; carga nos nós do banzo superior.",
           [Param("tipo", "Tipo", "escolha", "Pratt", opcoes=TIPOS_TRELICA),
            Param("paineis", "Nº de painéis", "int", 6, 2, 100),
            Param("painel", "Largura do painel", "float", 2.0, 0.1, 50, unidade="m"),
            Param("altura", "Altura", "float", 2.0, 0.1, 50, unidade="m"),
            _perfil("banzo", "Perfil dos banzos", "W150X22.5"), _perfil("diagonal", "Perfil de diagonais/montantes",
                                                                         "W150X13.5"),
            Param("P", "Carga por nó (LIVE)", "float", 20.0, 0, 1e5, unidade="kN")], trelica_plana),
    Modelo("portico", "Pórtico plano", "Pórtico de vários vãos e pavimentos no plano XZ (travado fora do plano).",
           [Param("vaos", "Nº de vãos", "int", 2, 1, 50), Param("vao", "Vão", "float", 6.0, 0.1, 100, unidade="m"),
            Param("pavimentos", "Nº de pavimentos", "int", 2, 1, 100),
            Param("pe_direito", "Pé-direito", "float", 3.5, 0.1, 50, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W250X32.7"), _perfil("viga", "Perfil das vigas", "W310X38.7"),
            Param("apoio", "Base dos pilares", "escolha", "Engaste", opcoes=TIPOS_APOIO),
            Param("q", "Sobrecarga nas vigas (LIVE)", "float", 10.0, 0, 1e4, unidade="kN/m")], portico_plano),
    Modelo("predio", "Prédio (pórtico 3D)", "Grade de pilares com vigas nas duas direções em cada piso; "
           "contraventamento em X opcional nas fachadas.",
           [Param("vaos_x", "Nº de vãos em X", "int", 2, 1, 30),
            Param("vao_x", "Vão em X", "float", 6.0, 0.1, 100, unidade="m"),
            Param("vaos_y", "Nº de vãos em Y", "int", 2, 1, 30),
            Param("vao_y", "Vão em Y", "float", 5.0, 0.1, 100, unidade="m"),
            Param("pavimentos", "Nº de pavimentos", "int", 3, 1, 100),
            Param("pe_direito", "Pé-direito", "float", 3.0, 0.1, 50, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W250X32.7"), _perfil("viga", "Perfil das vigas", "W310X38.7"),
            Param("apoio", "Base dos pilares", "escolha", "Engaste", opcoes=TIPOS_APOIO),
            Param("contraventamento", "Contraventamento em X", "bool", False),
            _perfil("diagonal", "Perfil do contraventamento", "HSS101.6X6.4"),
            Param("q", "Sobrecarga nas vigas (LIVE)", "float", 8.0, 0, 1e4, unidade="kN/m")], predio),
    Modelo("galpao", "Galpão (duas águas)", "Pórticos de alma cheia com cobertura em duas águas, ligados por terças.",
           [Param("vao", "Vão", "float", 15.0, 1, 200, unidade="m"),
            Param("altura", "Altura dos pilares", "float", 6.0, 0.5, 50, unidade="m"),
            Param("flecha_cobertura", "Altura da cumeeira acima dos pilares", "float", 1.5, 0, 20, unidade="m"),
            Param("porticos", "Nº de pórticos", "int", 5, 2, 100),
            Param("espacamento", "Espaçamento entre pórticos", "float", 6.0, 0.5, 50, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W310X38.7"), _perfil("viga", "Perfil das vigas", "W310X32.7"),
            _perfil("terca", "Perfil das terças", "C150X12.2"),
            Param("apoio", "Base dos pilares", "escolha", "Rótula (fixo)", opcoes=TIPOS_APOIO),
            Param("norma", "Norma da sobrecarga", "escolha", 'NBR 8800 (Anexo B.5.1) — 0,25 kN/m² em projeção horizontal', opcoes=list(NORMAS_TELHADO)),
            Param("q", "Sobrecarga manual (LIVE)", "float", 0.25, 0, 100, unidade="kN/m²")], galpao),
    Modelo("escada", "Escada", "Escada de um lance: longarinas inclinadas e degraus; nº de degraus pelo espelho "
           "máximo; topo apoiado na estrutura existente ou num patamar com pilares. Guarda-corpo e piso entram só como "
           "peso (DEAD).",
           [Param("altura", "Altura a vencer", "float", 3.0, 0.3, 30, unidade="m"),
            Param("projecao", "Projeção horizontal", "float", 4.2, 0.3, 50, unidade="m"),
            Param("largura", "Largura", "float", 0.9, 0.3, 5, unidade="m"),
            Param("espelho_max", "Espelho máximo", "float", 0.19, 0.10, 0.30, unidade="m"),
            _perfil("longarina", "Perfil das longarinas", "C200X17.1"),
            _perfil("degrau", "Perfil dos degraus", "C100X6.7"),
            Param("patamar", "Patamar no topo (0 = apoia na estrutura)", "float", 1.2, 0, 10, unidade="m"),
            _perfil("pilar", "Perfil dos pilares do patamar", "W150X22.5"),
            Param("apoio", "Base dos pilares do patamar", "escolha", "Rótula (fixo)", opcoes=TIPOS_APOIO),
            Param("norma", "Norma da sobrecarga", "escolha", 'ISO 14122-3 (4.7.1) — 5,0 kN/m² (com carga/tráfego intenso) + 1,5 kN', opcoes=list(NORMAS_ESCADA)),
            Param("q", "Sobrecarga manual (LIVE)", "float", 3.0, 0, 100, unidade="kN/m²"),
            Param("piso", "Peso dos degraus/grade (DEAD)", "float", 0.4, 0, 20, unidade="kN/m²"),
            Param("guarda_corpo", "Peso do guarda-corpo (DEAD)", "float", 0.3, 0, 10, unidade="kN/m")], escada),
    Modelo("plataforma", "Plataforma elevada", "Plataforma sobre pilares com vigas principais e secundárias; carga de "
           "área distribuída nas vigas pela largura de influência; guarda-corpo e piso só como peso (DEAD).",
           [Param("comprimento", "Comprimento (X)", "float", 6.0, 0.5, 200, unidade="m"),
            Param("largura", "Largura (Y)", "float", 4.0, 0.5, 200, unidade="m"),
            Param("vaos_x", "Nº de vãos de pilares em X", "int", 2, 1, 50),
            Param("vaos_y", "Nº de vãos de pilares em Y", "int", 1, 1, 50),
            Param("altura", "Altura do piso", "float", 3.0, 0.3, 50, unidade="m"),
            Param("espacamento", "Espaçamento máx. das secundárias", "float", 1.0, 0.2, 20, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W200X35.9"), _perfil("viga", "Perfil das vigas principais",
                                                                          "W250X32.7"),
            _perfil("secundaria", "Perfil das vigas secundárias", "W150X13"),
            Param("apoio", "Base dos pilares", "escolha", "Rótula (fixo)", opcoes=TIPOS_APOIO),
            Param("contraventamento", "Contraventamento em X (cantos)", "bool", True),
            _perfil("diagonal", "Perfil do contraventamento", "HSS73X4.8"),
            Param("norma", "Norma da sobrecarga", "escolha", 'ISO 14122-2 (4.2.5) — 2,0 kN/m² + 1,5 kN', opcoes=list(NORMAS_PLATAFORMA)),
            Param("q", "Sobrecarga manual (LIVE)", "float", 5.0, 0, 200, unidade="kN/m²"),
            Param("piso", "Peso do piso/grade (DEAD)", "float", 0.4, 0, 20, unidade="kN/m²"),
            Param("guarda_corpo", "Peso do guarda-corpo (DEAD)", "float", 0.3, 0, 10, unidade="kN/m")], plataforma),
    Modelo("marinheiro", "Escada marinheiro", "Escada vertical: montantes de barra chata, degraus de barra redonda, "
           "suportes até a parede; carga concentrada da norma no degrau a meia altura; gaiola só como peso (DEAD).",
           [Param("altura", "Altura", "float", 6.0, 0.5, 30, unidade="m"),
            Param("largura", "Distância entre montantes", "float", 0.45, 0.3, 1.0, unidade="m"),
            Param("passo", "Espaçamento dos degraus", "float", 0.30, 0.2, 0.4, unidade="m"),
            Param("afastamento", "Afastamento da parede", "float", 0.20, 0.1, 1.0, unidade="m"),
            Param("suportes", "Espaçamento máx. dos suportes", "float", 2.0, 0.5, 10, unidade="m"),
            Param("chata_b", "Montante: largura da barra chata", "float", 64.0, 20, 200, unidade="mm"),
            Param("chata_t", "Montante: espessura", "float", 12.5, 3, 50, unidade="mm"),
            Param("redondo", "Degrau: Ø da barra redonda", "float", 22.0, 10, 50, unidade="mm"),
            _perfil("suporte", "Perfil dos suportes", "C100X6.7"),
            Param("base_no_piso", "Base apoiada no piso", "bool", True),
            Param("norma", "Norma da sobrecarga", "escolha", 'ABS Ergonomic Notations (Sec.4 3.2) — 90 kg concentrados', opcoes=list(NORMAS_MARINHEIRO)),
            Param("P", "Carga manual (concentrada)", "float", 1.0, 0, 100, unidade="kN"),
            Param("gaiola", "Peso da gaiola (DEAD)", "float", 0.2, 0, 10, unidade="kN/m")], escada_marinheiro),
    Modelo("passarela", "Passarela", "Passarela de n vãos: vigas longitudinais e transversinas; apoiada na estrutura "
           "existente (altura 0) ou em pilares; sobrecarga da norma; guarda-corpo e piso só como peso (DEAD).",
           [Param("vaos", "Nº de vãos", "int", 1, 1, 50), Param("vao", "Vão", "float", 6.0, 0.5, 60, unidade="m"),
            Param("largura", "Largura", "float", 1.2, 0.4, 10, unidade="m"),
            Param("altura", "Altura dos pilares (0 = apoia na estrutura)", "float", 0.0, 0, 50, unidade="m"),
            Param("espacamento", "Espaçamento máx. das transversinas", "float", 1.0, 0.2, 10, unidade="m"),
            _perfil("viga", "Perfil das vigas longitudinais", "C200X17.1"),
            _perfil("transversina", "Perfil das transversinas", "C100X6.7"),
            _perfil("pilar", "Perfil dos pilares", "W150X22.5"),
            Param("apoio", "Base dos pilares", "escolha", "Engaste", opcoes=TIPOS_APOIO),
            Param("norma", "Norma da sobrecarga", "escolha", 'ISO 14122-2 (4.2.5) — 2,0 kN/m² + 1,5 kN', opcoes=list(NORMAS_PASSARELA)),
            Param("q", "Sobrecarga manual (LIVE)", "float", 2.0, 0, 100, unidade="kN/m²"),
            Param("piso", "Peso do piso/grade (DEAD)", "float", 0.4, 0, 20, unidade="kN/m²"),
            Param("guarda_corpo", "Peso do guarda-corpo (DEAD)", "float", 0.3, 0, 10, unidade="kN/m")], passarela),
    Modelo("piperack", "Pipe rack (ponte de tubulação)", "Pórticos transversais com níveis de tubulação e vigas "
           "longitudinais, contraventamento longitudinal no vão do meio; cargas mínimas de pré-dimensionamento da "
           "Petrobras N-2891 (operação PO_N-2891 e atrito PAH_N-2891) e combinações da Tabela 1.",
           [Param("porticos", "Nº de pórticos", "int", 5, 2, 100),
            Param("a", "Distância entre pórticos (a)", "float", 6.0, 1, 30, unidade="m"),
            Param("b", "Largura do pórtico (b)", "float", 6.0, 1, 30, unidade="m"),
            Param("niveis", "Nº de níveis de tubulação", "int", 2, 1, 10),
            Param("h1", "Elevação do 1º nível", "float", 5.0, 1, 50, unidade="m"),
            Param("dh", "Distância entre níveis", "float", 2.0, 0.5, 10, unidade="m"),
            _perfil("pilar", "Perfil dos pilares", "W250X32.7"),
            _perfil("viga", "Perfil das vigas transversais", "W310X38.7"),
            _perfil("longitudinal", "Perfil das vigas longitudinais", "W200X26.6"),
            Param("apoio", "Base dos pilares", "escolha", "Engaste", opcoes=TIPOS_APOIO),
            Param("contraventamento", "Contraventamento longitudinal", "bool", True),
            _perfil("diagonal", "Perfil do contraventamento", "HSS101.6X6.4"),
            Param("categoria", "Categoria (N-2891 6.1.1.1)", "escolha", "II — 5 a 7,5 pol (pl = 3,0·a)",
                  opcoes=list(CATEGORIAS_N2891)),
            Param("ntubos", "Nº de tubos por nível (fs, Tabela 2)", "int", 8, 1, 200)], pipe_rack),
]
POR_CHAVE = {x.chave: x for x in MODELOS}


def gerar(chave: str, valores: dict | None = None):
    """ModeloSAP pronto (None = em branco)."""
    mod = POR_CHAVE[chave]
    if mod.gerar is None:
        return None
    return mod.gerar({**mod.padroes(), **(valores or {})})


def linhas_previa(m) -> list[tuple[np.ndarray, np.ndarray]]:
    """Pontas das barras (para o desenho de prévia do diálogo)."""
    return [(m.juntas[b["i"]], m.juntas[b["j"]]) for b in m.barras.values()]
