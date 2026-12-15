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
    tipo: str                  # "int" | "float" | "perfil" | "escolha" | "multi" (lista marcada) | "bool"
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


# sobrecargas mínimas por norma: rótulo → (código do padrão de área, q em kN/m², código do padrão concentrado, P em kN).
# Todos os casos que as normas do acervo trazem para cada estrutura (pedido de 14/dez), conferidos no texto: o usuário
# marca um ou vários e cada caso vira o seu padrão (SC_<código> área, PC_<código> concentrada) e a sua combinação.
T_DNV = 9.80665                                                 # 1 t (DNV dá q em t/m² e PU em t)
KG = 9.80665 / 1e3                                              # 1 kg em kN


MANUAL = "Manual (valor abaixo)"
_ISO2 = ("ISO 14122-2 (4.2.5) — 2,0 kN/m² + 1,5 kN em 200×200 mm", ("ISO14122-2", 2.0, "ISO14122-2", 1.5))
_DNV = "DNV-OS-C101 (Ch.2 Sec.2 Tab.1 {}) {} — {} t/m² + {} t em 100×100 mm"


def _dnv(letra: str, area: str, q: float, P: float) -> tuple:
    rot = _DNV.format(letra, area, f"{q:g}".replace(".", ","), f"{P:g}".replace(".", ","))
    return rot, (f"DNV-C101-{letra}", q * T_DNV, f"DNV-C101-{letra}", P * T_DNV)


NORMAS_PASSARELA = dict([
    _ISO2,
    ("ABS Ergonomic Notations (Sec.4 2.2.2) passarelas e rampas — 2,0 kN/m² + 1,5 kN em 200×200 mm",
     ("ABS-ERGO-2.2.2", 2.0, "ABS-ERGO-2.2.2", 1.5)),
    _dnv("d", "passarelas, escadas e plataformas", 0.35, 0.35),
    _dnv("f", "passarelas e escadas só de inspeção", 0.25, 0.25),
    (MANUAL, ("", None, "", None))])


NORMAS_PLATAFORMA = dict([
    _ISO2,
    ("ABS Ergonomic Notations (Sec.4 6.2.2) plataformas de trabalho e patamares — 2,0 kN/m² + 1,5 kN em 200×200 mm",
     ("ABS-ERGO-6.2.2", 2.0, "ABS-ERGO-6.2.2", 1.5)),
    ("Petrobras N-0279 (3.1.2.2 a) estruturas de plataformas — 2,5 kN/m²", ("N0279-a", 2.5, "", None)),
    ("Petrobras N-0279 (3.1.2.2 NOTA) piso de plataforma (dimensionamento do piso) — 5 kN/m²",
     ("N0279-piso", 5.0, "", None)),
    _dnv("a", "armazenagem e lay down", 1.2, 1.8),
    _dnv("b", "plataformas de baleeira", 0.7, 0.7),
    _dnv("c", "área entre equipamentos", 0.4, 0.4),
    _dnv("d", "passarelas, escadas e plataformas", 0.35, 0.35),
    _dnv("f", "passarelas e escadas só de inspeção", 0.25, 0.25),
    _dnv("g", "plataformas em praça de máquinas", 0.8, 0.8),
    (MANUAL, ("", None, "", None))])


NORMAS_ESCADA = dict([
    ("ISO 14122-3 (4.7.1 e 4.7.2) pouco tráfego, sem carga — 1,5 kN/m² + 1,5 kN no degrau",
     ("ISO14122-3-1,5", 1.5, "ISO14122-3", 1.5)),
    ("ISO 14122-3 (4.7.1 e 4.7.2) com carga ou tráfego intenso — 5,0 kN/m² + 1,5 kN no degrau",
     ("ISO14122-3-5,0", 5.0, "ISO14122-3", 1.5)),
    ("Petrobras N-0279 (3.1.2.2 b) escadas e patamares — 2,5 kN/m²", ("N0279-b", 2.5, "", None)),
    # o texto da F1166 diz "but less than a 544-kg … moving concentrated load" — lido como "não menos que"
    ("ASTM F1166 (11.2.2) escadas — 544 kg (5,33 kN) concentrados móveis", ("", None, "F1166", 544 * KG)),
    _dnv("d", "passarelas, escadas e plataformas", 0.35, 0.35),
    _dnv("f", "passarelas e escadas só de inspeção", 0.25, 0.25),
    (MANUAL, ("", None, "", None))])


NORMAS_MARINHEIRO = {
    "ABS Ergonomic Notations (Sec.4 3.2 ii) escada vertical — 90 kg concentrados": ("", None, "ABS-ERGO", 90 * KG),
    MANUAL: ("", None, "", None)}


NORMAS_TELHADO = {
    "NBR 8800 (Anexo B.5.1) — 0,25 kN/m² em projeção horizontal": ("NBR8800-B5.1", 0.25, "", None),
    MANUAL: ("", None, "", None)}


CATEGORIAS_N2891 = {"I — φmed < 5 pol (pl = 2,0·a)": 2.0, "II — 5 a 7,5 pol (pl = 3,0·a)": 3.0,
                    "III — 7,5 a 9 pol (pl = 3,5·a)": 3.5, "IV — 9 a 12 pol (pl = 4,5·a)": 4.5,
                    "V — 12 a 14 pol (pl = 5,5·a)": 5.5}


def fs_n2891(ntubos: int) -> float:
    """Fator de simultaneidade do atrito (N-2891 Tabela 2): 1 a 3 tubos 1,00; 4 a 7 0,75; mais de 7 0,5."""
    return 1.0 if ntubos <= 3 else 0.75 if ntubos <= 7 else 0.5


def _sobrecarga(m, v, tabela) -> tuple[list, list]:
    """Cria um padrão por caso marcado — SC_<código> (área) e PC_<código> (concentrada na posição desfavorável) — e uma
    combinação DEAD + padrão para cada um (COMB1, COMB2…). v["norma"] = lista de rótulos (ou um só, como antes);
    "Manual" = LIVE com os valores digitados (q, P). Devolve ([(padrão de área, q kN/m²)], [(padrão concentrado, P kN)])."""
    m.padroes["DEAD"].tipo = "Dead"
    marcados = v["norma"] if isinstance(v["norma"], (list, tuple)) else [v["norma"]]
    areas, pontos = {}, {}
    for rot in marcados:
        csc, q, cpc, P = tabela[rot]
        if rot == MANUAL:
            q, P = v.get("q", 0.0), v.get("P", 0.0)
            csc = cpc = "LIVE" if q or P else ""
            nome_sc, nome_pc = "LIVE", ("LIVE" if not q else "PC")
        else:
            nome_sc, nome_pc = f"SC_{csc}", f"PC_{cpc}"
        if csc and q:
            areas[nome_sc] = q
        if cpc and P:
            pontos[nome_pc] = P
    for nome in list(areas) + list(pontos):
        if nome not in m.padroes:
            m.padroes[nome] = Padrao(nome, 0.0, tipo="Live")
    vistos = []
    for nome in list(areas) + [p for p in pontos if p not in areas]:
        if nome not in vistos:
            vistos.append(nome)
            definir_combinacao(m, f"COMB{len(vistos)}", [("DEAD", 1.0), (nome, 1.0)])
    if not m.combos:
        definir_combinacao(m, "COMB1", [("DEAD", 1.0)])
    return list(areas.items()), list(pontos.items())


def _pontual(m, padrao, f, P_kN, frac=0.5, direcao="Gravity"):
    """Carga concentrada (kN) na barra f, a uma fração do comprimento a partir do nó I."""
    b = m.barras[f]
    L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
    from nucleo.linha_tempo import carga
    m.padroes[padrao].pontos.append(CargaPonto(f, DIRECOES[direcao], frac * L, P_kN * 1e3))
    carga(m, padrao)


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
