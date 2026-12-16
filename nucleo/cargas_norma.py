"""Cargas prescritas por norma para aplicar numa barra (09/dez: "ao aplicar um carregamento seja pontual ou
distribuído, adicione uma opção de ser algum carregamento segundo a norma. eu escolho uma viga e adiciono um
carregamento dado pela norma tal. e uma explicação de qual carregamento é ele").

Valores tirados do texto das normas no acervo do Projeto Uva (dados/textos), com o item de cada um:
- ABNT NBR 8800:2008, Anexo B (B.5.1 cobertura; B.6 laje em construção);
- Petrobras N-2891 (pontes de tubulação e tubovias: 6.1.1.1, 6.1.2, 6.1.3, 6.1.5.1, Tabela 2);
- ISO 14122-2:2016, 4.2.5 (plataformas de trabalho e passarelas); ISO 14122-3:2001, 4.7.1, 4.7.2 e 7.3;
- DNV-OS-C101, Ch.2 Sec.2 [2.2.2] Tabela 1 (cargas variáveis mínimas em conveses; t e t/m² → kN com g = 9,80665);
- NR-18, 18.9.4.2 a), b), c) (proteção de periferia; kgf → kN com g = 9,80665).
- ABS Guide for Ergonomic Notations, Sec.4 2.2.1/2.2.2 (passarelas), 3.2 (escadas verticais), 6.2.1/6.2.2
  (plataformas de trabalho); Petrobras N-0279 3.1.1.5, 3.1.1.6 b), 3.1.2.2 a), b) e NOTA; ASTM F1166 11.2.2.
As explicações são nossas (paráfrase), não cópia da norma.

Cada carga vira, na barra escolhida, uma distribuída (kN/m) e/ou uma pontual (kN) — conversões:
  carga por área (kN/m²) × largura de influência (m) = kN/m na barra; N-2891 pl = k × a (a = distância entre pórticos);
  Pc = 0,20 × pl × b no meio do vão (b = comprimento da viga escolhida = largura do pórtico).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

G = 9.80665                         # m/s² (t → kN: × 9,80665; kgf → N: × 9,80665)

# N-2891 6.1.1.1: categoria pelo diâmetro médio das linhas < 14" → coeficiente k de pl = k × a (kN/m)
N2891_CATEGORIAS = {
    "I — φmed < 5\"": 2.0,
    "II — 5\" ≤ φmed < 7,5\"": 3.0,
    "III — 7,5\" ≤ φmed < 9\"": 3.5,
    "IV — 9\" ≤ φmed < 12\"": 4.5,
    "V — 12\" ≤ φmed < 14\"": 5.5,
}
N2891_FS = {"1 a 3 tubos": 1.00, "4 a 7 tubos": 0.75, "mais que 7 tubos": 0.5}      # Tabela 2

# DNV-OS-C101 Tabela 1: (q [t/m²], PU [t])
DNV_TAB1 = {
    "a) Armazenagem e lay down": (1.2, 1.8),
    "b) Plataforma de baleeira": (0.7, 0.7),
    "c) Área entre equipamentos": (0.4, 0.4),
    "d) Passarelas, escadas, plataformas, convés do passadiço": (0.35, 0.35),
    "e) Acomodações": (0.35, 0.35),
    "f) Passarelas e escadas só de inspeção": (0.25, 0.25),
    "g) Plataformas em praça de máquinas": (0.8, 0.8),
}


@dataclass
class Parametro:
    chave: str
    rotulo: str
    unidade: str = ""
    padrao: float = 1.0
    opcoes: dict | None = None        # escolha em lista (rótulo → valor)


@dataclass
class CargaNorma:
    id: str
    norma: str
    item: str
    titulo: str
    explicacao: str
    direcao: str = "Gravity"          # padrão sugerido (Gravity, X, Y, Z)
    parametros: list = field(default_factory=list)
    calc: object = None               # (params: dict, L_m: float) → (q kN/m | None, [(P kN, x/L)], memória: str)


def _f(x, c=2) -> str:
    return f"{x:,.{c}f}".replace(",", " ").replace(".", ",")


def _area(q_kn_m2, nome="q"):
    def calc(p, L):
        w = p["largura"]
        q = q_kn_m2 * w
        return q, [], f"{nome} = {_f(q_kn_m2)} kN/m² × {_f(w)} m de largura de influência = {_f(q, 3)} kN/m"
    return calc


def _pontual(P_kn, rotulo="P"):
    def calc(p, L):
        x = p.get("posicao", 0.5)
        return None, [(P_kn, x)], f"{rotulo} = {_f(P_kn, 3)} kN a {_f(x * 100, 0)} % do vão (posição mais desfavorável)"
    return calc


LARGURA = Parametro("largura", "Largura de influência (faixa de piso que a barra recebe)", "m", 1.0)
POSICAO = Parametro("posicao", "Posição da força no vão (0 = nó I, 1 = nó J)", "", 0.5)


def _n2891_principal(p, L):
    k, a, b = p["categoria"], p["a"], L
    pl = k * a
    Pc = 0.20 * pl * b
    return pl, [(Pc, 0.5)], (f"pl = {_f(k, 1)} × a = {_f(k, 1)} × {_f(a)} m = {_f(pl, 3)} kN/m; "
                             f"Pc = 0,20 × pl × b = 0,20 × {_f(pl, 3)} × {_f(b)} m = {_f(Pc, 3)} kN no meio do vão "
                             f"(b = comprimento da viga)")


def _n2891_intermediaria(p, L):
    k, a = p["categoria"], p["a"]
    pl = k * a
    q = max(0.3 * pl, 1.0 * a)
    return q, [], (f"p'l = 0,3 × pl = 0,3 × {_f(pl, 3)} = {_f(0.3 * pl, 3)} kN/m, não menor que 1,0 × a = "
                   f"{_f(a)} kN/m → {_f(q, 3)} kN/m")


def _n2891_longitudinal(p, L):
    k, a, b = p["categoria"], L, p["b"]
    pl = k * a
    Rv = 0.2 * pl * b
    return None, [(Rv, 0.5)], (f"pl = {_f(k, 1)} × a = {_f(k, 1)} × {_f(a)} m (a = comprimento da viga longitudinal) "
                               f"= {_f(pl, 3)} kN/m; Rv = 0,2 × pl × b = 0,2 × {_f(pl, 3)} × {_f(b)} m = "
                               f"{_f(Rv, 3)} kN no meio do vão")


def _n2891_atrito(p, L):
    k, a, b, fs = p["categoria"], p["a"], L, p["fs"]
    pl = k * a
    Pc = 0.20 * pl * b
    ph, Ph = fs * 0.30 * pl, 0.30 * Pc
    return ph, [(Ph, 0.5)], (f"ph = fs × 0,30 × pl = {_f(fs)} × 0,30 × {_f(pl, 3)} = {_f(ph, 3)} kN/m; "
                             f"Ph = 0,30 × Pc = 0,30 × {_f(Pc, 3)} = {_f(Ph, 3)} kN no meio da viga")


def _iso_guarda_corpo(p, L):
    F = 0.300 * L
    return None, [(F, p.get("posicao", 0.5))], (f"F = 300 N/m × {_f(L)} m (distância entre montantes = comprimento "
                                                f"da barra) = {_f(F, 3)} kN, horizontal")


CAT = Parametro("categoria", "Categoria (diâmetro médio φmed das linhas < 14\")", "", 2.0, N2891_CATEGORIAS)
A_PORT = Parametro("a", "a — distância entre pórticos", "m", 6.0)


def _dnv(chave):
    q, PU = DNV_TAB1[chave]

    def calc(p, L):
        if p.get("tipo_dnv", 0.0) >= 0.5:
            x = p.get("posicao", 0.5)
            return None, [(PU * G, x)], f"PU = {_f(PU)} t × 9,80665 = {_f(PU * G, 3)} kN em 100 mm × 100 mm"
        qq = q * G * p["largura"]
        return qq, [], (f"q = {_f(q)} t/m² × 9,80665 = {_f(q * G, 3)} kN/m² × {_f(p['largura'])} m = "
                        f"{_f(qq, 3)} kN/m")
    return calc


TIPO_DNV = Parametro("tipo_dnv", "Aplicar como", "", 0.0, {"Distribuída q (t/m² × largura)": 0.0,
                                                          "Pontual PU": 1.0})

CARGAS: list[CargaNorma] = [
    CargaNorma("nbr8800-cobertura", "ABNT NBR 8800:2008", "Anexo B, B.5.1", "Sobrecarga em cobertura comum (telhado)",
               "Sobrecarga mínima de telhados comuns, em projeção horizontal, quando não houver valor mais rigoroso: "
               "0,25 kN/m². Ela já cobre instalações elétricas e hidráulicas, isolamento e pequenas peças presas na "
               "cobertura até 0,05 kN/m². Na terça/viga: multiplique pela faixa de telhado que ela recebe.",
               parametros=[LARGURA], calc=_area(0.25)),
    CargaNorma("nbr8800-laje-construcao", "ABNT NBR 8800:2008", "Anexo B, B.6", "Sobrecarga em laje na fase de construção",
               "Durante a construção (concretagem, operários, equipamentos leves), a laje deve receber no mínimo "
               "1 kN/m². Na viga de apoio da laje: × largura de influência.",
               parametros=[LARGURA], calc=_area(1.0)),
    CargaNorma("n2891-viga-principal", "Petrobras N-2891", "6.1.1.1", "Ponte de tubulação — viga transversal principal",
               "Pré-dimensionamento de pipe rack (antes da análise de flexibilidade), linhas < 14\": carga vertical "
               "distribuída pl = k × a (k pela categoria do diâmetro médio, a = distância entre pórticos) e uma "
               "concentrada Pc = 0,20 × pl × b no meio da viga, que representa válvulas, flanges e vents "
               "(b = largura do pórtico = comprimento da viga escolhida). Linhas ≥ 14\" entram uma a uma, como "
               "concentradas (6.1.1.2).", parametros=[CAT, A_PORT], calc=_n2891_principal),
    CargaNorma("n2891-viga-intermediaria", "Petrobras N-2891", "6.1.2",
               "Ponte de tubulação — viga transversal intermediária",
               "Vigas entre pórticos que apoiam as linhas que não vencem o vão: p'l = 0,3 × pl, mas não menos que "
               "1,0 × a (kN/m).", parametros=[CAT, A_PORT], calc=_n2891_intermediaria),
    CargaNorma("n2891-viga-longitudinal", "Petrobras N-2891", "6.1.3", "Ponte de tubulação — viga longitudinal",
               "Viga no sentido das linhas (estabiliza os pórticos e recebe atrito/ancoragem): carga vertical "
               "concentrada Rv = 0,2 × pl × b no meio do vão a (a = comprimento da viga escolhida; b = largura do "
               "pórtico). Nas entradas/saídas de área, usar o critério da viga principal.",
               parametros=[CAT, Parametro("b", "b — largura do pórtico", "m", 6.0)], calc=_n2891_longitudinal),
    CargaNorma("n2891-atrito", "Petrobras N-2891", "6.1.5.1 e Tabela 2",
               "Ponte de tubulação — atrito horizontal longitudinal na viga principal",
               "Atrito das linhas apoiadas, no sentido das linhas (perpendicular à viga), no topo da viga: "
               "ph = fs × 0,30 × pl (kN/m) e Ph = 0,30 × Pc no meio da viga; fs = fator de simultaneidade pelo número "
               "de tubos (Tabela 2). Escolha a direção horizontal ao longo do rack.", direcao="Y",
               parametros=[CAT, A_PORT, Parametro("fs", "Número de tubos no suporte (fs)", "", 1.0, N2891_FS)],
               calc=_n2891_atrito),
    CargaNorma("iso14122-2-distribuida", "ISO 14122-2:2016", "4.2.5",
               "Plataforma de trabalho / passarela — carga distribuída mínima",
               "Carga mínima de projeto de plataformas e passarelas de acesso a máquinas: 2 kN/m² uniforme (a "
               "estrutura); a flecha do piso sob a carga de projeto ≤ 1/200 do vão. Na viga: × largura de influência.",
               parametros=[LARGURA], calc=_area(2.0)),
    CargaNorma("iso14122-2-pontual", "ISO 14122-2:2016", "4.2.5",
               "Plataforma de trabalho / passarela — carga concentrada mínima",
               "1,5 kN numa área de 200 mm × 200 mm, na posição mais desfavorável (verificação local do piso e das "
               "vigas). Não se soma à distribuída de 2 kN/m² na mesma verificação, salvo critério do projeto.",
               parametros=[POSICAO], calc=_pontual(1.5)),
    CargaNorma("iso14122-3-escada-leve", "ISO 14122-3:2001", "4.7.1",
               "Escada — estrutura, tráfego leve sem carga",
               "Carga não fatorada da estrutura da escada para baixa densidade de pessoas sem carga: 1,5 kN/m² "
               "(limite inferior da faixa da norma). Na longarina: × largura de influência (metade da largura da "
               "escada, se forem duas longarinas).", parametros=[LARGURA], calc=_area(1.5)),
    CargaNorma("iso14122-3-escada-pesada", "ISO 14122-3:2001", "4.7.1",
               "Escada — estrutura, tráfego com carga ou alta densidade",
               "Limite superior da faixa da norma: 5 kN/m², para pessoas carregando volumes ou tráfego intenso.",
               parametros=[LARGURA], calc=_area(5.0)),
    CargaNorma("iso14122-3-degrau", "ISO 14122-3:2001", "4.7.2", "Escada — degrau",
               "Cada degrau resiste a 1,5 kN numa área de 100 mm × 100 mm junto ao bocel, no meio da largura (largura "
               "≥ 1200 mm: 1,5 kN a cada 600 mm). Flecha ≤ 4/300 do vão ou 6 mm, o menor.",
               parametros=[POSICAO], calc=_pontual(1.5)),
    CargaNorma("iso14122-3-guarda-corpo", "ISO 14122-3:2001", "7.3", "Guarda-corpo — carga de serviço no corrimão",
               "Força horizontal pontual F = 300 N/m × distância entre montantes, no topo do montante e no ponto "
               "mais desfavorável do corrimão; flecha ≤ 30 mm, sem deformação permanente. Escolha o corrimão entre "
               "dois montantes: o vão é o comprimento da barra. Direção: horizontal, para fora da plataforma.",
               direcao="X", parametros=[POSICAO], calc=_iso_guarda_corpo),
    CargaNorma("nr18-travessao-superior", "NR-18", "18.9.4.2 a)", "Proteção de periferia — travessão superior",
               "Travessão a 1,2 m de altura: carga horizontal de 90 kgf/m (≈ 0,883 kN/m) com deflexão ≤ 76 mm.",
               direcao="X", calc=lambda p, L: (0.090 * G, [], "q = 90 kgf/m × 9,80665 = 0,883 kN/m, horizontal")),
    CargaNorma("nr18-travessao-intermediario", "NR-18", "18.9.4.2 b)",
               "Proteção de periferia — travessão intermediário",
               "Travessão a 0,7 m de altura: carga horizontal de 66 kgf/m (≈ 0,647 kN/m).", direcao="X",
               calc=lambda p, L: (0.066 * G, [], "q = 66 kgf/m × 9,80665 = 0,647 kN/m, horizontal")),
    CargaNorma("nr18-rodape", "NR-18", "18.9.4.2 c)", "Proteção de periferia — rodapé",
               "Rodapé de no mínimo 0,15 m: carga horizontal de 22 kgf/m (≈ 0,216 kN/m).", direcao="X",
               calc=lambda p, L: (0.022 * G, [], "q = 22 kgf/m × 9,80665 = 0,216 kN/m, horizontal")),
    # ABS Guide for Ergonomic Notations (2021), Section 4 — acrescentadas em 14/dez ("mostre todos os casos")
    CargaNorma("abs-ergo-passarela-distribuida", "ABS Ergonomic Notations", "Sec.4 2.2.2 i)",
               "Passarela / rampa — carga distribuída mínima",
               "Carga mínima de projeto de passarelas e rampas para a notação ERGO: 2,0 kN/m² uniforme na estrutura; "
               "flecha do piso ≤ 1/200 do vão. Exigência maior de bandeira/autoridade portuária prevalece. Na viga: "
               "× largura de influência.", parametros=[LARGURA], calc=_area(2.0)),
    CargaNorma("abs-ergo-passarela-pontual", "ABS Ergonomic Notations", "Sec.4 2.2.2 ii)",
               "Passarela / rampa — carga concentrada mínima",
               "1,5 kN numa área de 200 mm × 200 mm, na posição mais desfavorável do piso.",
               parametros=[POSICAO], calc=_pontual(1.5)),
    CargaNorma("abs-ergo-passarela-guarda-corpo", "ABS Ergonomic Notations", "Sec.4 2.2.1",
               "Passarela — guarda-corpo",
               "O travessão superior do guarda-corpo resiste a no mínimo 90 kg em qualquer ponto e em qualquer "
               "direção (escolha a direção ao aplicar).", direcao="X",
               parametros=[POSICAO], calc=_pontual(90 * G / 1e3, "F")),
    CargaNorma("abs-ergo-plataforma-distribuida", "ABS Ergonomic Notations", "Sec.4 6.2.2 i)",
               "Plataforma de trabalho / patamar — carga distribuída mínima",
               "2,0 kN/m² uniforme na estrutura de plataformas de trabalho e patamares; flecha do piso ≤ 1/200 do "
               "vão e degrau entre piso carregado e vizinho ≤ 4 mm. Na viga: × largura de influência.",
               parametros=[LARGURA], calc=_area(2.0)),
    CargaNorma("abs-ergo-plataforma-pontual", "ABS Ergonomic Notations", "Sec.4 6.2.2 ii)",
               "Plataforma de trabalho / patamar — carga concentrada mínima",
               "1,5 kN numa área de 200 mm × 200 mm, na posição mais desfavorável do piso.",
               parametros=[POSICAO], calc=_pontual(1.5)),
    CargaNorma("abs-ergo-plataforma-guarda-corpo", "ABS Ergonomic Notations", "Sec.4 6.2.1",
               "Plataforma de trabalho — guarda-corpo",
               "Guarda-corpo resiste a no mínimo 90 kg em qualquer ponto e direção, aplicados no travessão superior.",
               direcao="X", parametros=[POSICAO], calc=_pontual(90 * G / 1e3, "F")),
    CargaNorma("abs-ergo-escada-vertical", "ABS Ergonomic Notations", "Sec.4 3.2 ii)",
               "Escada vertical (marinheiro) — carga concentrada mínima",
               "Pelo uso previsto, mas não menos que uma carga viva concentrada de 90 kg; o peso da escada e dos "
               "acessórios entra junto no projeto dos montantes e fixações.",
               parametros=[POSICAO], calc=_pontual(90 * G / 1e3)),
    CargaNorma("abs-ergo-escada-corrimao", "ABS Ergonomic Notations", "Sec.4 3.2 i)",
               "Escada — corrimão",
               "O corrimão resiste a no mínimo 90 kg em qualquer ponto e em qualquer direção, no topo.",
               direcao="X", parametros=[POSICAO], calc=_pontual(90 * G / 1e3, "F")),
    # Petrobras N-0279 (projeto de escadas, plataformas de acesso, turcos e suportes)
    CargaNorma("n0279-plataforma", "Petrobras N-0279", "3.1.2.2 a)", "Plataforma — sobrecarga da estrutura",
               "Sobrecarga para o cálculo de estruturas de plataformas: 2,5 kN/m². Plataforma que recebe peças pesadas "
               "temporariamente pede estudo próprio (3.1.2.3). Na viga: × largura de influência.",
               parametros=[LARGURA], calc=_area(2.5)),
    CargaNorma("n0279-piso", "Petrobras N-0279", "3.1.2.2 NOTA", "Plataforma — piso (dimensionamento do piso)",
               "Para dimensionar o piso da plataforma (chapa/grade e o que o apoia diretamente) a norma manda adotar "
               "5 kN/m², acima dos 2,5 kN/m² da estrutura.", parametros=[LARGURA], calc=_area(5.0)),
    CargaNorma("n0279-escada", "Petrobras N-0279", "3.1.2.2 b)", "Escada e patamar — sobrecarga",
               "Sobrecarga para o cálculo de escadas e patamares: 2,5 kN/m². Na longarina: × largura de influência.",
               parametros=[LARGURA], calc=_area(2.5)),
    CargaNorma("n0279-peso-piso", "Petrobras N-0279", "3.1.1.5", "Plataforma — peso da estrutura e do piso (permanente)",
               "Carga permanente estimada da estrutura da plataforma e das chapas de piso: 1 kN/m² de área projetada "
               "(salvo vigas mais robustas que as do Anexo A). Use num padrão DEAD.", parametros=[LARGURA],
               calc=_area(1.0)),
    CargaNorma("n0279-tubulacao", "Petrobras N-0279", "3.1.1.6 b)", "Suporte de tubulação — linhas até 12\"",
               "Tubulações de diâmetro até 12\" entram como carga uniforme de no mínimo 0,5 kN/m² na região onde "
               "passam; as maiores que 12\" entram uma a uma, como concentradas nos apoios (3.1.1.6 a).",
               parametros=[LARGURA], calc=_area(0.5)),
    # ASTM F1166 (engenharia humana em sistemas marítimos)
    CargaNorma("f1166-escada", "ASTM F1166", "11.2.2", "Escada — carga concentrada móvel",
               "Escadas construídas para cinco vezes a carga viva normal prevista e, no mínimo, uma carga concentrada "
               "móvel de 544 kg (1000 lb). O texto da norma diz \"but less than\"; lido como \"não menos que\". "
               "Aplique na posição mais desfavorável.", parametros=[POSICAO], calc=_pontual(544 * G / 1e3)),
]
for _k in DNV_TAB1:
    CARGAS.append(CargaNorma(
        "dnv-c101-" + _k[0], "DNV-OS-C101", "Ch.2 Sec.2 [2.2.2] Tabela 1", f"Convés offshore — {_k[3:]}",
        f"Carga variável mínima de convés para a área \"{_k[3:].lower()}\": q = {_f(DNV_TAB1[_k][0])} t/m² "
        f"distribuída ou PU = {_f(DNV_TAB1[_k][1])} t pontual (em 100 mm × 100 mm, no ponto mais severo). O projetista "
        "pode adotar valores maiores; q é tomado como máximo ou mínimo, o que for pior, e depois multiplicado pela "
        "aceleração vertical do local (2.2.3).", parametros=[TIPO_DNV, LARGURA, POSICAO], calc=_dnv(_k)))

POR_ID = {c.id: c for c in CARGAS}


def normas() -> list[str]:
    return list(dict.fromkeys(c.norma for c in CARGAS))


def da_norma(norma: str) -> list[CargaNorma]:
    return [c for c in CARGAS if c.norma == norma]


def padroes_parametros(c: CargaNorma) -> dict:
    return {p.chave: (next(iter(p.opcoes.values())) if p.opcoes else p.padrao) for p in c.parametros}


def calcular(c: CargaNorma, L_mm: float, params: dict | None = None):
    """(q kN/m ou None, [(P kN, x mm)], memória de cálculo) para uma barra de comprimento L_mm."""
    p = {**padroes_parametros(c), **(params or {})}
    L = L_mm / 1e3
    q, pts, memo = c.calc(p, L)
    return q, [(P, x * L_mm) for P, x in pts], memo


def aplicar(m, padrao: str, barras: list[int], c: CargaNorma, params: dict | None = None,
            direcao: str | None = None) -> list[str]:
    """Grava a carga em cada barra (distribuída + pontuais) no padrão; devolve a memória de cada barra."""
    from . import modelador as M
    from .conversor_sap import DIRECOES, CargaPonto, Padrao
    direcao = direcao or c.direcao
    sinal = -1.0 if direcao.startswith("-") else 1.0     # "-X" (16/dez): direção global X com a carga negativa
    direcao = direcao.lstrip("-")
    if padrao not in m.padroes:
        m.padroes[padrao] = Padrao(padrao)
    memos = []
    for f in barras:
        b = m.barras[f]
        L = float(np.linalg.norm(np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)))
        q, pts, memo = calcular(c, L, params)
        if q:
            M.carga_distribuida(m, padrao, f, direcao, sinal * q, sinal * q)
        for P, x in pts:
            m.padroes[padrao].pontos.append(CargaPonto(f, sinal * np.asarray(DIRECOES[direcao], float), float(x),
                                                       P * 1e3))
            from nucleo.linha_tempo import carga
            carga(m, padrao)
        memos.append(f"Barra {f}: {memo}")
    return memos

for _c in CARGAS:
    if _c.norma.startswith("ISO 14122-3"):
        _c.explicacao += " (Edição 2001 no acervo; a revisão de 2016 não está nele.)"


def pontual_fixa(c: CargaNorma) -> float | None:
    """kN da carga que é só uma força que não depende do vão (serve para aplicar direto num nó); senão None."""
    try:
        q1, p1, _ = calcular(c, 1000.0)
        q2, p2, _ = calcular(c, 2000.0)
    except (KeyError, TypeError):
        return None
    if q1 or q2 or len(p1) != 1 or len(p2) != 1 or abs(p1[0][0] - p2[0][0]) > 1e-12:
        return None
    return p1[0][0]
