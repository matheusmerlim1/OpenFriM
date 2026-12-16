"""Feixe de tubos paralelos encostados que trabalham JUNTOS (decisão de projeto de 16/dez): tubos coligados por
abraçadeira paralela (PA) a cada 250 mm agem como UMA peça — a inércia é a do conjunto em torno do centroide do
feixe, com o termo de Steiner (I = Σ I0 + Σ A0·d²): três tubos empilhados na vertical dão a inércia grande na flexão
vertical, como no cálculo de referência do usuário. W elástico = I / (d máx + D/2); Z plástico = Σ Z0 + A0·Σ|d|.

As PA que garantem a ação conjunta são verificadas ao escorregamento pelo fluxo de cisalhamento entre os tubos:
q = V·Q/I (Q = momento estático, do pior corte entre tubos) e força por PA = q × 250 mm ≤ Fs,Rd (Tabela C.1, PA
classe B, γM = 1,1) — tipo "PA_F" ("PA (feixe)") nos resultados das abraçadeiras.

Sem ação conjunta (comparação): m.verificacao["FeixeConjunto"] = "Não" → seção de N tubos com área e inércias só
somadas (nucleo.andaime.secao_tubo), como antes. A seção do conjunto guarda Tubos, Conjunto = "Sim", Q2/Q3 (mm³)
e FeixeOffsets ("d2,d3;…", mm, eixos locais 2 e 3 da barra) — tudo vai para o .$2k na tabela de seções exatas."""
from __future__ import annotations

import math

import numpy as np

ESPACAMENTO = 250.0                              # mm entre abraçadeiras paralelas do feixe (decisão de projeto)
CHAVE = "FeixeConjunto"                          # m.verificacao: "Não" = feixe sem ação conjunta (só somado)
TIPO = "PA_F"
NOME_TIPO = "PA (feixe)"
HIPOTESE = ("Tubos paralelos encostados e presos entre si por abraçadeiras paralelas a cada 250 mm foram tratados "
            "como uma peça única: inércia do conjunto em torno do centroide do feixe (parcelas próprias mais área × "
            "distância²) e módulos resistentes correspondentes. Cada abraçadeira paralela recebe o fluxo de "
            "cisalhamento entre os tubos (V·Q/I) ao longo de 250 mm e é verificada ao escorregamento (Tabela C.1, "
            "classe B, γM = 1,1).")


def ativo(m) -> bool:
    """Ação conjunta no feixe (padrão); False se o modelo pede o feixe só somado (comparação)."""
    v = str((getattr(m, "verificacao", None) or {}).get(CHAVE, "Sim")).strip().lower()
    return v not in ("não", "nao", "no", "0", "false")


def definir(m, sim: bool) -> None:
    m.verificacao[CHAVE] = "Sim" if sim else "Não"


def eh_conjunto(s: dict | None) -> bool:
    return bool(s) and str(s.get("Conjunto", "")).lower() in ("sim", "yes", "true", "1")


def offsets(s: dict) -> list[tuple[float, float]]:
    """[(d2, d3)] de cada tubo em relação ao centroide (mm, eixos locais 2 e 3)."""
    out = []
    for par in str(s.get("FeixeOffsets", "") or "").split(";"):
        if par.strip():
            a, b = par.split(",")
            out.append((float(a), float(b)))
    return out


def _q_max(ds: list[float], A0: float) -> float:
    """Momento estático do pior corte entre tubos (mm³): A0·Σ d dos tubos de um lado do corte."""
    vals = sorted(set(round(d, 6) for d in ds))
    return max((abs(A0 * sum(d for d in ds if d > c + 1e-9)) for c in vals[:-1]), default=0.0)


def propriedades(D: float, t: float, offs: list[tuple[float, float]], mat: str = "A36") -> dict:
    """Seção (dict do modelo) do conjunto de tubos Ø D × t nas posições offs (d2, d3) — já em torno do centroide."""
    from nucleo.andaime import dados_tubo, nome_tubo
    n = len(offs)
    s0 = dados_tubo(D, t, 1, mat)
    A0, I0, Z0 = s0["Area"], s0["I33"], s0["Z33"]
    c2 = sum(d2 for d2, _ in offs) / n
    c3 = sum(d3 for _, d3 in offs) / n
    offs = [(d2 - c2, d3 - c3) for d2, d3 in offs]
    d2s, d3s = [o[0] for o in offs], [o[1] for o in offs]
    I33 = n * I0 + A0 * sum(d * d for d in d2s)
    I22 = n * I0 + A0 * sum(d * d for d in d3s)
    s = dict(s0)
    for k in ("Area", "TorsConst", "AS2", "AS3"):
        s[k] = float(s0[k]) * n
    s.update(I33=I33, I22=I22, S33=I33 / (max(map(abs, d2s)) + D / 2), S22=I22 / (max(map(abs, d3s)) + D / 2),
             Z33=n * Z0 + A0 * sum(map(abs, d2s)), Z22=n * Z0 + A0 * sum(map(abs, d3s)), Tubos=n, Conjunto="Sim",
             Q2=_q_max(d2s, A0), Q3=_q_max(d3s, A0),
             FeixeOffsets=";".join(f"{a:.3f},{b:.3f}" for a, b in offs))
    s["SectionName"] = f"{nome_tubo(D, t, n)} CONJ {I33 / 1e4:.1f}/{I22 / 1e4:.1f}"
    return s


def secao(m, D: float, t: float, offs: list[tuple[float, float]], material: str | None = None) -> str:
    """Põe no modelo (se preciso) a seção do conjunto e devolve o nome."""
    from nucleo.modelador import garantir_material, material_padrao
    s = propriedades(D, t, offs, material or material_padrao(m))
    garantir_material(m, s["Material"])
    nome = s["SectionName"] + (f"-{material}" if material else "")
    if nome not in m.secoes:
        s["SectionName"] = nome
        m.secoes[nome] = s
    return nome


def offsets_locais(m, f: int, desl: list) -> list[tuple[float, float]]:
    """Deslocamentos globais (vetores perpendiculares ao eixo, a partir da linha) → (d2, d3) nos eixos da barra f."""
    _, e2, e3 = m.eixos(f)
    return [(float(np.asarray(d, float) @ e2), float(np.asarray(d, float) @ e3)) for d in desl]


def por_tubo(s: dict, N: float, M2: float, M3: float, V2: float, V3: float) -> tuple[float, float, float]:
    """Esforços (N, M resultante, V resultante) no tubo mais solicitado do conjunto, a partir dos do feixe: normal
    = N/n + parcela da flexão do conjunto (A0·M·d/I) com o sinal que piora; momento próprio = M·I0/I; V = V/n."""
    offs = offsets(s) or [(0.0, 0.0)]
    n = len(offs)
    A0, I33, I22 = float(s["Area"]) / n, float(s["I33"]), float(s["I22"])
    from nucleo.andaime import dados_tubo
    I0 = dados_tubo(float(s["t3"]), float(s["tw"]), 1)["I33"]
    dn = max(A0 * (abs(M3) * abs(d2) / I33 + abs(M2) * abs(d3) / I22) for d2, d3 in offs)
    Nk = math.copysign(abs(N) / n + dn, N if N else -1.0)
    return Nk, math.hypot(M2 * I0 / I22, M3 * I0 / I33), math.hypot(V2, V3) / n


def forca_pa(s: dict, V2: float, V3: float) -> float:
    """Força de escorregamento (unidade de V) numa PA do feixe: (|V2|·Q2/I33 + |V3|·Q3/I22) × ESPACAMENTO."""
    q = abs(V2) * float(s.get("Q2", 0) or 0) / float(s["I33"]) + abs(V3) * float(s.get("Q3", 0) or 0) / float(s["I22"])
    return q * ESPACAMENTO


def acumular_pa(pior: dict, m, linhas: list[dict], combo: str, papeis: dict, classe: str = "B",
                gama_f: float = 1.5, gama_m: float = 1.1) -> None:
    """Pior estação/combinação de cada barra de feixe em ação conjunta (linhas em kN) → pior[barra] no formato das
    abraçadeiras (nucleo.abracadeiras.verificar), tipo PA_F."""
    from nucleo.abracadeiras import resistencias
    rd = resistencias("PA", classe, gama_m)
    for r in linhas:
        f = r["Frame"]
        s = m.secoes.get(m.barras.get(f, {}).get("secao"))
        if not eh_conjunto(s):
            continue
        fs = gama_f * forca_pa(s, float(r["V2"]), float(r["V3"]))
        razao = fs / rd["Fs"]
        if f in pior and razao <= pior[f]["razao"]:
            continue
        pior[f] = {"no": m.barras[f]["i"], "tipo": TIPO, "feature": "feixe", "papel2": papeis.get(f, "tubo"),
                   "tubo2": [f], "barra": f, "combo": combo, "tubos": int(s.get("Tubos", 1)), "razao": razao,
                   "governa": "Fs", "razoes": {"Fs": razao}, "Rd": rd, "giro": True, "info": {},
                   "Ed": {"Fs1": fs, "Fs2": 0.0, "Fp": 0.0, "MB": 0.0, "MT": 0.0},
                   "aviso": f"fluxo V·Q/I × {ESPACAMENTO:g} mm (estação {float(r['Station']):g} mm)"}
