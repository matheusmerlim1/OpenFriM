"""Modelos prontos para o "Novo" (como o New Model do SAP2000): o usuário escolhe o tipo de estrutura, as dimensões, os
perfis e os apoios, e o programa gera nós, barras, seções, apoios, padrões de carga (DEAD com peso próprio e LIVE com
a carga pedida) e uma combinação — pronto para rodar.

Unidades: as dimensões entram em metros (como se digita) e as cargas em kN/m ou kN; o modelo fica em N e mm.
Eixo Z para cima; estruturas planas ficam no plano XZ.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .conversor_sap import Padrao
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
    _carregamento(m, v["q"] > 0)
    if v["q"] > 0:
        for f in vigas:
            carga_distribuida(m, "LIVE", f, "Gravity", v["q"])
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
            _perfil("diagonal", "Perfil do contraventamento", "L_ANGLE_100x75x10"),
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
            Param("q", "Carga na cobertura (LIVE)", "float", 3.0, 0, 1e4, unidade="kN/m")], galpao),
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
