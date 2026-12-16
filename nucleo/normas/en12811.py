"""EN 12811-1:2003 (com a errata do CEN; UNE-EN 12811-1:2005) — andaimes: requisitos de desempenho e projeto geral.

Norma de AVALIAÇÃO complementar do andaime de tubo e abraçadeira (tubos Ø 48,3 mm): não substitui a norma de barras
escolhida (a memória do andaime segue a AISC 360 ASD, como a memória em SMath da equipe), soma-se a ela:
- coeficientes parciais (10.3.2): γF = 1,5 no ELU para cargas permanentes e variáveis, 1,0 para cargas acidentais e
  1,0 no ELS; γM = 1,1 para aço e alumínio no ELU e 1,0 no ELS;
- tubos (10.3.3.2, equação (9)): interação força normal × momento na SEÇÃO, M ≤ Mpl,N,d = Mpl,d·cos(π/2·N/Npl,d),
  válida enquanto V ≤ Vpl,d/3. É verificação de seção: a flambagem continua pela AISC 360 E3;
- resistências plásticas como na B.4: Npl,k = A·fy (B.10), Mpl,k = αpl·Wel·fy com αpl = menor de 1,25 e Wpl/Wel
  (B.11 — adotado aqui também para os tubos, a favor da segurança), Vpl,k = 2·A·fy/(π·√3) (B.12); Wel e Wpl do tubo
  pelas (B.2) e (B.3);
- abraçadeiras (10.3.3.5 e Anexo C): ver nucleo.abracadeiras (expressões (10) e (11), Tabela C.1, com a errata);
- flechas (6.3): plataforma ≤ vão/100 e diferença entre plataformas vizinhas ≤ 25 mm (6.3.1); guarda-corpo e rodapé
  ≤ 35 mm (6.3.2); tela de fechamento ≤ 100 mm (6.3.3); proteção lateral sob carga acidental: deslocamento > 300 mm
  = falha (10.3.3.4)."""
from __future__ import annotations

import math
from functools import lru_cache

NOME = "EN 12811-1:2003"
TITULO = "EN 12811-1:2003 (com a errata do CEN; UNE-EN 12811-1:2005)"
NOTA = ("Andaimes de tubo e abraçadeira (Ø 48,3 mm): abraçadeiras pelo Anexo C (expressões (10) e (11), com a "
        "errata), tubos pela interação de seção (9) com γM = 1,1 e esforços × γF = 1,5; a flambagem segue a "
        "AISC 360 E3 (ASD), como na memória em SMath.")
GAMA_F = {"ELU — permanentes e variáveis": 1.5, "ELU — acidentais": 1.0, "ELS": 1.0}       # 10.3.2.1
GAMA_M = {"ELU (aço ou alumínio)": 1.1, "ELS": 1.0}                                          # 10.3.2.2
GAMA_F_ELU, GAMA_M_ELU = 1.5, 1.1
ALFA_PL_MAX = 1.25                                                                            # B.4 (B.11)
LIMITE_V = 1.0 / 3.0                                                                          # 10.3.3.2: V ≤ Vpl,d/3
FLECHAS = [  # (item, o que, limite) — 6.3 e 10.3.3.4
    ("6.3.1", "Plataforma sob a carga concentrada da Tabela 3", "vão/100"),
    ("6.3.1", "Diferença entre plataforma carregada e a vizinha descarregada", "25 mm"),
    ("6.3.2", "Guarda-corpo (principal ou intermediário) e rodapé, carga horizontal de 6.2.5.2", "35 mm"),
    ("6.3.3", "Tela de fechamento, carga horizontal de 6.2.5.2", "100 mm"),
    ("10.3.3.4", "Proteção lateral sob a carga acidental de 6.2.5.1 (deslocamento = falha)", "300 mm"),
]
TUBO_MIN = [  # (item, material, fy mínimo nominal MPa, parede mínima nominal mm) — tubos soltos Ø 48,3 mm
    ("4.2.1.2", "Aço", 235.0, 3.2),
    ("4.2.2.1", "Alumínio (tensão de prova 0,2 %)", 195.0, 4.0),
]


def plasticas(D: float, t: float, fy: float, alfa_max: float | None = ALFA_PL_MAX) -> dict:
    """Seção do tubo Ø D × t (mm) e resistências características (B.2, B.3, B.10–B.12): A (mm²), Wel, Wpl (mm³),
    αpl, Npl,k (N), Mpl,k (N·mm), Vpl,k (N). alfa_max=None: Mpl,k = Wpl·fy (sem o teto de 1,25)."""
    if D <= 0 or t <= 0 or 2 * t > D:
        raise ValueError(f"tubo Ø{D:g} × {t:g} mm inválido")
    di = D - 2 * t
    A = math.pi / 4 * (D ** 2 - di ** 2)
    Wel = math.pi * (D ** 4 - di ** 4) / (32 * D)
    Wpl = (D ** 3 - di ** 3) / 6
    alfa = Wpl / Wel if alfa_max is None else min(alfa_max, Wpl / Wel)
    return {"A": A, "Wel": Wel, "Wpl": Wpl, "alfa": alfa, "Npl_k": A * fy, "Mpl_k": alfa * Wel * fy,
            "Vpl_k": 2 * A * fy / (math.pi * math.sqrt(3))}


@lru_cache(maxsize=256)
def _plasticas(D: float, t: float, fy: float, alfa_max: float | None) -> dict:
    """plasticas guardada (só leitura: verificar_secao copia os valores para o resultado)."""
    return plasticas(D, t, fy, alfa_max)


def verificar_secao(N: float, M: float, V: float, D: float, t: float, fy: float, gama_m: float = GAMA_M_ELU,
                    alfa_max: float | None = ALFA_PL_MAX) -> dict:
    """Equação (9) com esforços de CÁLCULO (N em N, + ou −; M resultante em N·mm; V resultante em N).
    razao = M/Mpl,N,d (com |N| ≥ Npl,d: |N|/Npl,d + M/Mpl,d, > 1); o cortante entra como V/Vpl,d e, acima de Vpl,d/3,
    a equação (9) deixa de valer (aviso)."""
    p = _plasticas(D, t, fy, alfa_max)            # mesma seção em todas as estações: a conta é guardada
    Npl, Mpl, Vpl = p["Npl_k"] / gama_m, p["Mpl_k"] / gama_m, p["Vpl_k"] / gama_m
    n = abs(N) / Npl
    MplN = Mpl * math.cos(math.pi / 2 * n) if n < 1 else 0.0
    if n >= 1:
        r9 = n + abs(M) / Mpl
    elif MplN > 0:
        r9 = abs(M) / MplN
    else:
        r9 = 0.0
    rv = abs(V) / Vpl
    aviso = ("V > Vpl,d/3: a equação (9) não vale (10.3.3.2) — reduzir o cortante ou verificar pelo ENV 1993-1-1"
             if rv > LIMITE_V + 1e-9 else "")
    razao = max(r9, rv)
    return {"Npl_d": Npl, "Mpl_d": Mpl, "Vpl_d": Vpl, "MplN_d": MplN, "N": N, "M": abs(M), "V": abs(V),
            "r9": r9, "rv": rv, "razao": razao, "governa": "(9)" if r9 >= rv else "V", "aviso": aviso, **p}
