"""Base dos modelos prontos: parâmetros, seções, barras, apoios, sobrecargas e normas de referência."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
from nucleo.conversor_sap import DIRECOES, CargaPonto, Padrao
from nucleo.modelador import (APOIOS, adicionar_barra, adicionar_no, catalogo, definir_apoio, definir_combinacao,
    secao_para)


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
    from nucleo.modelador import material_padrao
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
    from nucleo.modelador import material_padrao, secao_parametrica
    if nome not in m.secoes:
        m.secoes[nome] = secao_parametrica(nome, "Pipe", material_padrao(m), d, tw=d / 2)
    return nome


def _apoio(m, pontos, tipo: str):
    for p in pontos:
        definir_apoio(m, adicionar_no(m, *p), APOIOS[tipo])


def _meio(m, f):
    b = m.barras[f]
    return (m.juntas[b["i"]] + m.juntas[b["j"]]) / 2
