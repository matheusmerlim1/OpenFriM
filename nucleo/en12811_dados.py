"""Valores da EN 12811-1:2003 (UNE-EN 12811-1:2005, com a errata do CEN) para as ações num andaime — pedido de
16/dez: "inclua essa referência nas normas de avaliação".

Só números, símbolos e o número do item; as explicações são nossas (paráfrase), não texto da norma:
- 6.1.3 / Tabela 3: classes de carga 1 a 6 (q1, F1, F2, q2, ap); 6.2.2.1: na classe 1 cada unidade de plataforma
  aguenta a carga da classe 2 (só a plataforma, não a estrutura toda); 6.2.2.6: gaiola (q1 em até 6 m², 0,75 kN/m² no
  resto);
- 6.2.3: carga horizontal de trabalho (2,5 % de q1 do vão, ≥ 0,3 kN); 6.2.5: guarda-corpo e rodapé;
- 6.2.7: vento (cf = 1,3; faixa nominal de 200 mm no vento máximo e 400 mm no vento de serviço; q de serviço
  0,2 kN/m²; fator estatístico ≥ 0,7; cs = 1,0 paralelo à fachada e cs⊥ da Figura 6 normal a ela);
- 6.2.8: efeito dinâmico (+20 % do peso içado por meio motorizado; 10 % do peso na horizontal);
- 6.2.9.2: combinações de serviço e fora de serviço; 10.3.2.1: γF; 6.3: limites de flecha;
- 10.2.2.2: inclinação entre montantes, eq. (6) e eq. (7) (lidas na página da norma: a eq. (7) tem raiz quadrada)."""
from __future__ import annotations

import math

NORMA = "EN 12811-1:2003 (UNE-EN 12811-1:2005)"

# Tabela 3: classe → q1 (kN/m²), F1 (kN, em 500 × 500 mm), F2 (kN, em 200 × 200 mm), q2 (kN/m²), ap
TABELA3 = {
    1: {"q1": 0.75, "F1": 1.5, "F2": 1.0, "q2": None, "ap": None},
    2: {"q1": 1.50, "F1": 1.5, "F2": 1.0, "q2": None, "ap": None},
    3: {"q1": 2.00, "F1": 1.5, "F2": 1.0, "q2": None, "ap": None},
    4: {"q1": 3.00, "F1": 3.0, "F2": 1.0, "q2": 5.0, "ap": 0.4},
    5: {"q1": 4.50, "F1": 3.0, "F2": 1.0, "q2": 7.5, "ap": 0.4},
    6: {"q1": 6.00, "F1": 3.0, "F2": 1.0, "q2": 10.0, "ap": 0.5},
}
F1_MIN_ESTREITA = 1.5            # 6.2.2.3: unidade com menos de 500 mm de largura — F1 proporcional, nunca < 1,5 kN
GAIOLA_AREA = 6.0                # 6.2.2.6: q1 em no máximo 6,0 m² …
GAIOLA_RESTO = 0.75              # … e 0,75 kN/m² no restante
HORIZ_FRACAO, HORIZ_MIN = 0.025, 0.3       # 6.2.3: 2,5 % de q1 × área do vão, no mínimo 0,3 kN
GC_BAIXO, GC_HORIZ, GC_CIMA, RODAPE_HORIZ = 1.25, 0.3, 0.3, 0.15   # 6.2.5.1, 6.2.5.2, 6.2.5.3 (kN)
CF = 1.3                         # 6.2.7.2
CS_PARALELO = 1.0                # 6.2.7.3.3
FAIXA_MAXIMO, FAIXA_SERVICO = 200.0, 400.0  # 6.2.7.4.1 e 6.2.7.4.2: altura (mm) da área nominal no nível de trabalho
Q_SERVICO = 0.2                  # 6.2.7.4.2 (kN/m²)
FATOR_ESTATISTICO_MIN = 0.7      # 6.2.7.4.1 (sobre a pressão dinâmica de 50 anos)
DINAMICO_VERTICAL = 0.20         # 6.2.8 a)
DINAMICO_HORIZONTAL = 0.10       # 6.2.8 b)
FORA_DE_SERVICO = {1: 0.0, 2: 0.25, 3: 0.25, 4: 0.5, 5: 0.5, 6: 0.5}   # 6.2.9.2 b) 2)
ADJACENTE = 0.5                  # 6.2.9.2 a) 3)
GAMA_F, GAMA_F_ACIDENTAL, GAMA_F_ELS = 1.5, 1.0, 1.0                   # 10.3.2.1
TAN_PSI_MIN = 0.01               # 10.2.2.2, junto da eq. (6)

# 6.3 — limites de flecha elástica (estado-limite de serviço, γF = 1,0)
LIMITES_FLECHA = {
    "plataforma": {"item": "6.3.1", "limite": "vão/100", "fracao_vao": 1 / 100,
                   "carga": "F1 ou F2 da Tabela 3", "texto": "unidade de plataforma sob a carga concentrada"},
    "plataforma_diferenca": {"item": "6.3.1", "limite": "25 mm", "mm": 25.0, "carga": "F1 ou F2 da Tabela 3",
                             "texto": "diferença entre unidades vizinhas carregada e descarregada"},
    "guarda_corpo": {"item": "6.3.2", "limite": "35 mm", "mm": 35.0, "carga": "0,3 kN horizontal (6.2.5.2)",
                     "texto": "guarda-corpo, travessão intermediário ou rodapé, medido em relação aos apoios"},
    "tela": {"item": "6.3.3", "limite": "100 mm", "mm": 100.0, "carga": "0,3 kN horizontal (6.2.5.2)",
             "texto": "malha de uma estrutura de tela (fechamento) em relação aos apoios"},
}

CLASSES = {k: f"Classe {k} — q1 = {v['q1']:.2f} kN/m²".replace(".", ",") for k, v in TABELA3.items()}


def dados_classe(classe: int) -> dict:
    """Linha da Tabela 3 da classe, mais o que a plataforma da classe 1 tem de aguentar (6.2.2.1: a da classe 2)."""
    if classe not in TABELA3:
        raise ValueError(f"classe de carga {classe} inválida (1 a 6 — Tabela 3)")
    d = dict(TABELA3[classe])
    d["plataforma"] = dict(TABELA3[2] if classe == 1 else TABELA3[classe])
    d["fora_de_servico"] = FORA_DE_SERVICO[classe]
    return d


def f1_estreita(classe: int, largura_mm: float) -> float:
    """6.2.2.3: F1 de uma unidade de plataforma com menos de 500 mm de largura (proporcional, ≥ 1,5 kN)."""
    f1 = dados_classe(classe)["plataforma"]["F1"]
    if largura_mm >= 500.0:
        return f1
    return max(F1_MIN_ESTREITA, f1 * largura_mm / 500.0)


def horizontal_trabalho(q_kn_m2: float, area_m2: float) -> float:
    """6.2.3: força horizontal (kN) de um vão — 2,5 % da carga uniforme do vão, no mínimo 0,3 kN."""
    return max(HORIZ_FRACAO * q_kn_m2 * area_m2, HORIZ_MIN)


def q_vento_maximo(q50: float, fator: float = 1.0) -> float:
    """6.2.7.4.1: pressão dinâmica (kN/m²) do vento máximo = fator estatístico × pressão de 50 anos (fator ≥ 0,7)."""
    if fator < FATOR_ESTATISTICO_MIN - 1e-9:
        raise ValueError(f"fator estatístico {fator:g} < {FATOR_ESTATISTICO_MIN:g} (6.2.7.4.1)")
    if q50 < 0:
        raise ValueError("pressão dinâmica negativa")
    return q50 * fator


def cs_normal(phi_b: float) -> float:
    """cs⊥ lido na Figura 6 (6.2.7.3.2): 1,0 até φB = 0,1 e reta até 0,25 em φB = 1,0 (φB = área líquida / bruta da
    fachada, eq. (3)). Valor lido de figura — o usuário pode digitar outro."""
    phi = min(max(float(phi_b), 0.0), 1.0)
    if phi <= 0.1:
        return 1.0
    return 1.0 - 0.75 * (phi - 0.1) / 0.9


def tan_psi(Di: float, d0: float, l0: float) -> float:
    """Eq. (6): tan ψ = (Di − d0)/l0 (folga entre o diâmetro interno do montante e o externo do espigão ou da base
    regulável, sobre o comprimento de encaixe), nunca menor que 0,01."""
    if l0 <= 0:
        raise ValueError("comprimento de encaixe l0 deve ser > 0")
    if Di < d0:
        raise ValueError("o diâmetro interno do montante (Di) é menor que o do espigão (d0)")
    return max((Di - d0) / l0, TAN_PSI_MIN)


def tan_psi_n(tan_psi_: float, n: int) -> float:
    """Eq. (7): tan ψn = √(0,5 + 1/n) · tan ψ — n montantes lado a lado (n > 2), andaime tubo-braçadeira (vão das
    longarinas não fixado por conectores). n ≤ 2: sem redução."""
    if n <= 2:
        return tan_psi_
    return math.sqrt(0.5 + 1.0 / n) * tan_psi_


def explicacoes() -> dict:
    """Textos curtos (nossos) para as dicas da interface — cada um com o item da norma."""
    return {
        "classe": "6.1.3 / Tabela 3: q1 é a carga uniforme da plataforma que desce pela estrutura até os apoios; F1 e "
                  "F2 (cargas concentradas) e q2 (área parcial, classes 4 a 6) são para as plataformas e as peças que "
                  "as sustentam. Na classe 1 as plataformas têm de aguentar a carga da classe 2 (6.2.2.1).",
        "niveis": "Níveis com plataforma (níveis de trabalho). 6.2.9.2 a): q1 no nível mais desfavorável e 50 % no "
                  "nível vizinho (acima; no último, abaixo) — o programa faz uma combinação com cada nível marcado "
                  "como o principal.",
        "gaiola": "6.2.2.6: andaime tipo gaiola (mais de dois montantes nas duas direções): q1 numa área de até "
                  "6 m² em volta do montante central e 0,75 kN/m² no resto da plataforma.",
        "q2": "6.2.2.4 / Figura 5: classes 4 a 6 — q2 numa área parcial ap × área do vão, de um lado e do outro da "
              "travessa central (na gaiola, √ap × l por √ap × w nos 4 vãos em volta do montante central).",
        "vento_max": "6.2.7.4.1: pressão dinâmica do vento máximo do local (norma nacional), período de retorno de 50 "
                     "anos; o fator estatístico (≥ 0,7) leva em conta o tempo em que o andaime fica montado. Faixa "
                     "nominal de 200 mm de altura em cada nível de trabalho (equipamento e material, inclui o "
                     "rodapé).",
        "vento_servico": "6.2.7.4.2: 0,2 kN/m² com faixa nominal de 400 mm em cada nível de trabalho.",
        "cs": "6.2.7.3: cs = 1,0 com o vento paralelo à fachada; normal a ela, cs⊥ da Figura 6 em função de φB = área "
              "líquida / área bruta da fachada (1,0 até φB = 0,1, cai em reta até 0,25 em φB = 1,0). Sem fachada "
              "(andaime solto) use 1,0. A fachada é tomada paralela ao lado comprido (longarinas).",
        "cf": "6.2.7.2: cf = 1,3 em toda área projetada (tubos, plataformas, rodapés e a faixa nominal); sem efeito "
              "de proteção de um tubo pelo outro (6.2.7.1).",
        "horizontal": "6.2.3: sem vento, força horizontal de 2,5 % de q1 × área de cada vão (mínimo 0,3 kN) no nível "
                      "de trabalho, paralela e, em separado, perpendicular ao vão.",
        "icamento": "6.2.8: item içado por meio motorizado (talha, guincho) — peso + 20 %; movido na horizontal — "
                    "força de 10 % do peso na direção possível. Entra nas combinações de serviço.",
        "guarda_corpo": "6.2.5: guarda-corpo e travessão intermediário — 1,25 kN para baixo (acidental, γF = 1,0), "
                        "0,3 kN horizontal e 0,3 kN para cima (fixação); rodapé 0,15 kN horizontal. Flecha máxima "
                        "35 mm sob 0,3 kN (6.3.2).",
        "imperfeicao": "10.2.2.2: inclinação entre montantes emendados, tan ψ = (Di − d0)/l0 ≥ 0,01 (eq. 6); com n > 2 "
                       "montantes lado a lado num andaime tubo-braçadeira, tan ψn = √(0,5 + 1/n)·tan ψ (eq. 7). "
                       "Entra como forças horizontais equivalentes (tan ψ × carga vertical, onde a carga está).",
        "combinacoes": "6.2.9.2 e 10.3.2.1: em serviço, peso próprio + q1 no nível principal + 50 % no vizinho + vento "
                       "de serviço OU carga horizontal de trabalho; fora de serviço, peso próprio + 0 % (classe 1), "
                       "25 % (2 e 3) ou 50 % (4 a 6) de q1 + vento máximo; também sem a carga de plataforma quando é "
                       "favorável (tombamento). ENU = cálculo (γF = 1,5; acidental 1,0); ENK = característica "
                       "(γF = 1,0: estado-limite de serviço e as verificações que multiplicam por γF).",
        "segunda_ordem": "10.3.1: o equilíbrio tem de ser feito na forma deformada (2ª ordem). Rode as combinações "
                         "EN com a análise '2a' (todos os motores do programa fazem P-Delta).",
        "flechas": "6.3: plataforma vão/100 e 25 mm de diferença entre vizinhas; guarda-corpo 35 mm; tela 100 mm "
                   "(cargas características, γF = 1,0).",
    }
