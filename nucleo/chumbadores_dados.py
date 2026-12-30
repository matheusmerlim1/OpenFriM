"""Dados dos chumbadores (base em concreto): diâmetros comerciais, materiais, valores padrão e textos — fácil de mudar.

Diâmetros: métricos M10…M30 (ISO 898-1, rosca grossa) e em polegadas 3/8"…1 1/4" (rosca UNC). Ase = área resistente
à tração da rosca (tabelas de rosca: métrica π/4·(d − 0,9382·p)²; UNC π/4·(d − 0,9743/n)²). Abrg = área de apoio da
cabeça/porca sextavada pesada do chumbador pré-concretado = 0,866·s² − π·d²/4 (s = abertura da chave da porca
pesada; polegada: s = 1,5·d + 1/8"). Materiais: limite de escoamento fya e resistência à tração futa mínimos de cada
especificação (ASTM F1554, ASTM A307, ISO 898-1); "dúctil" pelo alongamento mínimo (≥ 14 %, ACI 318-19 2.3).
Vergalhão (21/dez, "invés de chumbador pode ser um vergalhão afundado no concreto"): barra nervurada CA-50 (NBR 7480:
fyk 500 MPa, fst ≥ 1,08·fyk = 540 MPa, alongamento mínimo 8 % < 14 % → elemento FRÁGIL pelo ACI 318-19 2.3) da série
brasileira Ø8…Ø32 (chaves "V8"…"V32"; Ase = área nominal π·d²/4 da NBR 7480; sem cabeça: Abrg = 0). Material "CA-50"
⇔ diâmetro da série do vergalhão; sempre pré-concretado. Conta em nucleo/chumbadores_vergalhao."""
from __future__ import annotations

import math

POL = 25.4

# diâmetro → (d nominal mm, Ase mm², s da porca pesada mm). Chave sem espaço (gravada no .$2k).
_METRICOS = {"M10": (10.0, 58.0, 18.0), "M12": (12.0, 84.3, 22.0), "M16": (16.0, 157.0, 27.0),
             "M20": (20.0, 245.0, 32.0), "M24": (24.0, 353.0, 41.0), "M27": (27.0, 459.0, 46.0),
             "M30": (30.0, 561.0, 50.0)}
_POLEGADAS = {"3/8": (3 / 8, 0.0775), "1/2": (1 / 2, 0.142), "5/8": (5 / 8, 0.226), "3/4": (3 / 4, 0.334),
              "7/8": (7 / 8, 0.462), "1": (1.0, 0.606), "1-1/8": (9 / 8, 0.763), "1-1/4": (5 / 4, 0.969)}
DIAMETROS = dict(_METRICOS)
DIAMETROS.update({k: (d * POL, a * POL ** 2, (1.5 * d + 0.125) * POL) for k, (d, a) in _POLEGADAS.items()})
METRICOS, POLEGADAS = tuple(_METRICOS), tuple(_POLEGADAS)
# vergalhão (NBR 7480): chave → d nominal mm; área nominal = π·d²/4 (0,503 / 0,785 / 1,227 / 2,011 / 3,142 / 4,909 /
# 8,042 cm²)
_VERGALHOES = {"V8": 8.0, "V10": 10.0, "V12.5": 12.5, "V16": 16.0, "V20": 20.0, "V25": 25.0, "V32": 32.0}
VERGALHOES = tuple(_VERGALHOES)
VERGALHAO = "CA-50"                        # material do vergalhão (o único)
PONTAS = {"reto": "reto (aderência, ACI 318-19 25.4.2)", "gancho": "com gancho (ACI 318-19 17.6.3.2.2 b)"}

# material → (texto, fya MPa | None, futa MPa, dúctil)
MATERIAIS = {
    "F1554-36": ("ASTM F1554 Gr 36", 248.0, 400.0, True),
    "F1554-55": ("ASTM F1554 Gr 55", 380.0, 517.0, True),
    "F1554-105": ("ASTM F1554 Gr 105", 724.0, 862.0, True),
    "A307": ("ASTM A307 Gr A", None, 414.0, True),
    "ISO-4.6": ("ISO 898-1 classe 4.6", 240.0, 400.0, True),
    "ISO-5.8": ("ISO 898-1 classe 5.8", 400.0, 500.0, False),
    "ISO-8.8": ("ISO 898-1 classe 8.8", 640.0, 800.0, False),
    VERGALHAO: ("Vergalhão CA-50 (NBR 7480)", 500.0, 540.0, False),
}

TIPOS = {"pos": "Pós-instalado (furo no concreto existente)", "pre": "Pré-concretado (com cabeça ou porca)"}
TIPOS_CURTO = {"pos": "pós-instalado", "pre": "pré-concretado"}

# profundidades efetivas (mm) testadas no automático, a partir da digitada
HEF_POS = (50, 60, 70, 80, 90, 100, 110, 125, 140, 160, 180, 200, 250)
HEF_PRE = (100, 125, 150, 200, 250, 300, 350, 400, 500, 600)

PADRAO = {"tipo": "pos", "linhas": 2, "colunas": 2, "sx": 200.0, "sy": 200.0, "d": "M16", "material": "F1554-36",
          "hef": 100.0, "fc": 25.0, "fissurado": True, "borda": None, "ha": None, "np": None, "auto": False,
          "graute": False, "fator": None, "produto": None, "auto_criterio": "diametro", "auto_tipos": "todos",
          "carga_fs": "estatica", "ligacao": "placa", "n": 4, "n_auto": False, "raio": None, "r_membro": None,
          "bx": 300.0, "by": 300.0, "hp": 300.0, "laje": 150.0, "ponta": "reto", "eh": None, "n0134": False,
          "solda_b": 5.0, "solda_lw": 100.0, "solda_eletrodo": "E70", "solda_linhas": 2,
          "ex": 0.0, "ey": 0.0, "grupo": "", "ang0": None, "tp": 16.0, "placa_bx": None, "placa_by": None,
          "base_sobre": "nada"}
# tp, placa_bx, placa_by, base_sobre: placa de base e onde ela apoia (nucleo/chumbadores_base)
# n0134: aplicar também os mínimos da Petrobras N-0134 (nucleo/chumbadores_minimos; desligado = ACI 318-19 17.9)
# ang0: ângulo (graus, de +X) do 1º chumbador da circunferência do ressalto/laje; None = π/n (diagonais com 4)
# grupo: apoios com o mesmo nome dividem o ressalto e são verificados também juntos (nucleo/chumbadores_grupo)
# ex, ey: posição do eixo da barra em relação ao centro do ressalto (mm; 0 = centrado; ex. barra na quina)
# solda_*: solda chumbador–membro no ressalto (perna, comprimento, eletrodo, filetes; nucleo/chumbadores_solda)
# vergalhão (material CA-50): ponta "reto" ou "gancho" e eh (mm, comprimento do gancho; None = 4,5·d)
# ligação (nucleo/chumbadores_geom): "placa" = placa de base (linhas × colunas, sx, sy, borda, ha digitados);
# "ressalto" = barra soldada nos n chumbadores em circunferência (raio None = meia seção da barra + d/2), ressalto
# bx × by × hp sobre laje de espessura "laje" (ha = hp + laje; bordas pela geometria); n_auto = quantidade automática;
# "laje" = a mesma circunferência soldada na barra, direto na laje de espessura "laje" (ha = laje; borda digitada)
# produto: None = genérico (barra roscada, ACI 318-19 Cap. 17); id de família do catálogo de fabricante
# (nucleo/chumbadores_catalogo: EN 1992-4 com os dados do ETA ou carga admissível do fabricante) — aí o diâmetro é o
# tamanho do produto e a hef a dele; TODOS = automático entre o genérico e todos os produtos (nucleo/chumbadores_auto)
GENERICO = "Genérico — barra roscada (ACI 318-19)"
TODOS = "todos"
TEXTO_TODOS = "Automático — todos os produtos (o mínimo que passa)"
# critério do "mínimo" no automático entre todos os produtos (empate: genérico, depois ETA, depois catálogo)
CRITERIOS = {"diametro": "menor diâmetro; no empate, menor embutimento",
             "hef": "menor embutimento; no empate, menor diâmetro"}
AUTO_TIPOS = {"todos": "todos: genérico, químicos e mecânicos", "químico": "só chumbadores químicos",
              "mecânico": "só chumbadores mecânicos"}
# tipo de carga → fator de segurança do fabricante (carga admissível; valores na família do catálogo)
CARGAS_FS = {"estatica": "estática / pouca variação", "variavel": "variável", "choque": "choque",
             "dinamica": "dinâmica"}

FATOR_SERVICO = 1.6            # reação de serviço (ASD) → de cálculo para o ACI 318 (resistência), a favor da segurança

# nota do memorial em partes: só entra o que se aplica aos resultados (nucleo/chumbadores_notas)
NOTA_ACI = ("Chumbadores pelo ACI 318-19 Capítulo 17 (concreto de peso normal, condição B: sem armadura suplementar); "
            "interação tração × corte (N + V)/1,2 ≤ 1 (17.8.3).")
NOTA_PLACA = ("Placa de base rígida: tração dos chumbadores pela força de arrancamento e pelos momentos (distribuição "
              "linear, lado comprimido desprezado); corte = resultante horizontal ÷ nº de chumbadores + parcela da "
              "torção.")
NOTA_POS = "Pós-instalado: φ da categoria 1 e resistência ao arrancamento Np do fabricante (ETA/ESR do produto)."
NOTA = " ".join((NOTA_ACI, NOTA_PLACA, NOTA_POS))          # texto completo (janela do chumbador)


def vergalhao(d: str) -> bool:
    """Diâmetro da série do vergalhão (V8…V32)?"""
    return d in _VERGALHOES


def diametro(d: str) -> tuple[float, float, float]:
    """(d mm, Ase mm², Abrg mm²) do diâmetro comercial (vergalhão: área nominal, Abrg = 0 — sem cabeça)."""
    if d in _VERGALHOES:
        dn = _VERGALHOES[d]
        return dn, math.pi * dn * dn / 4, 0.0
    if d not in DIAMETROS:
        raise ValueError(f"diâmetro de chumbador desconhecido: {d} (use {', '.join(DIAMETROS)})")
    dn, ase, s = DIAMETROS[d]
    return dn, ase, 0.866 * s * s - math.pi * dn * dn / 4


def texto_diametro(d: str) -> str:
    """'M16' ou '5/8"' / '1 1/4"' / 'Ø12,5' (texto da tela)."""
    if d in _VERGALHOES:
        return "Ø" + d[1:].replace(".", ",")
    return d if d in _METRICOS else d.replace("-", " ") + '"'


def familia(d: str) -> tuple[str, ...]:
    """Diâmetros da mesma família (métrica, polegada ou vergalhão), do menor para o maior."""
    if d in _VERGALHOES:
        return VERGALHOES
    return METRICOS if d in _METRICOS else POLEGADAS


def material(chave: str) -> tuple[str, float | None, float, bool]:
    if chave not in MATERIAIS:
        raise ValueError(f"material de chumbador desconhecido: {chave} (use {', '.join(MATERIAIS)})")
    return MATERIAIS[chave]
