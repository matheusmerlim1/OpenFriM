"""Fadiga pela AISC 360-16/-22, Apêndice 3 (metal-base e soldas, categorias A a E′).

Faixa de tensão: em cada estação de cada barra, nos pontos extremos da seção (4 cantos; tubo circular: 16 pontos do
contorno), σ = P/A + M3/S33 + M2/S22 com os sinais do ponto. Cada BLOCO do espectro é um par de combinações de
serviço (sem majoração) que se alternam n vezes — Δσ = |σ(A) − σ(B)|; sem B, a carga entra e sai (Δσ = |σ(A)|).
Vários blocos: faixa equivalente de amplitude constante (média cúbica, Miner com expoente 3):
Δσ_eq = (Σ nᵢ·Δσᵢ³ / N)^(1/3), N = Σ nᵢ, e U = Δσ_eq / F_SR(N).

F_SR = 6 900·(Cf / N)^0,333 ≥ F_TH (MPa; eq. A-3-1M); Cf e F_TH da Tabela A-3.1 (360-22 conferida no acervo).
3.1: só é obrigatória acima de 20 000 ciclos; pico de tensão ≤ 0,66·Fy; sem fator de concentração de tensões (3.2).

No modelo: m.fadiga = {"blocos": [(A, B, n)], "categoria": "E", "barras": {frame: categoria}}; no .$2k, tabela
própria OPENSEES INTERFACE - FADIGA (o SAP2000 ignora)."""
from __future__ import annotations

import math

import numpy as np

TABELA = "OPENSEES INTERFACE - FADIGA"
NORMA = "AISC 360-16/-22, Apêndice 3"
# categoria → (Cf, F_TH em MPa) — Tabela A-3.1 (Cf adimensional da 360-22; eq. A-3-1M em MPa)
CATEGORIAS = {"A": (25.0, 170.0), "B": (12.0, 110.0), "B′": (6.1, 83.0), "C": (4.4, 69.0), "D": (2.2, 48.0),
              "E": (1.1, 31.0), "E′": (0.39, 18.0)}
EXEMPLOS = {"A": "metal-base laminado ou limpo, longe de soldas e ligações (1.1)",
            "B": "perfil soldado com solda longitudinal contínua (3.1); aço patinável sem pintura (1.2); "
                 "ligação parafusada de deslizamento crítico, seção bruta (2.1)",
            "B′": "perfil soldado com solda longitudinal com mata-junta deixada (3.2)",
            "C": "pé de solda de enrijecedor transversal (5.8); conector de cisalhamento soldado (8.1)",
            "D": "seção líquida de ligação rebitada existente (2.3)",
            "E": "fim de cordão intermitente de solda longitudinal (3.4); olhal ou chapa de pino, seção líquida (2.4)",
            "E′": "ligações soldadas mais severas da Tabela A-3.1 (chapas de reforço espessas, abas longas)"}
PADRAO = "E"
CICLOS_MIN = 20_000


def faixa_admissivel(cat: str, n: float) -> float:
    """F_SR (MPa) da eq. A-3-1M para n ciclos."""
    cf, fth = CATEGORIAS[cat]
    if n <= 0:
        return math.inf
    return max(6900.0 * (cf / n) ** 0.333, fth)


def vida(cat: str, dsr: float) -> float:
    """Ciclos admissíveis para a faixa dsr (MPa): inverso da A-3-1M; abaixo do limiar F_TH, vida ilimitada."""
    cf, fth = CATEGORIAS[cat]
    if dsr <= fth:
        return math.inf
    return cf * (6900.0 / dsr) ** (1 / 0.333)


def pontos(s: dict) -> np.ndarray:
    """(k, 3): coeficientes de P, M2, M3 da tensão em cada ponto extremo da seção (σ = a·P + b·M2 + c·M3)."""
    from .projeto_rodadas import _props_tensao
    A, S33, S22, *_ = _props_tensao(s)
    a = 1 / A if A else 0.0
    b = 1 / S22 if S22 else 0.0
    c = 1 / S33 if S33 else 0.0
    if str(s.get("Shape", "")) in ("Pipe", "Circle"):
        t = np.linspace(0, 2 * np.pi, 16, endpoint=False)
        return np.column_stack([np.full(16, a), b * np.sin(t), c * np.cos(t)])
    return np.array([[a, s2 * b, s3 * c] for s2 in (1, -1) for s3 in (1, -1)])


def tensoes(linhas: list[dict], coef: np.ndarray) -> dict:
    """(estação) → σ nos pontos (MPa) a partir das linhas da tabela de esforços (P kN, M kN·m)."""
    out = {}
    for r in linhas:
        v = np.array([r["P"] * 1e3, r["M2"] * 1e6, r["M3"] * 1e6])
        out[round(float(r["Station"]), 3)] = coef @ v
    return out


def avaliar(sig: dict, blocos: list, cat: str, Fy: float) -> dict | None:
    """sig = {combo: {estação: σ[pontos]}}; blocos = [(A, B|'', n)]. Pior ponto da barra."""
    N = sum(n for _, _, n in blocos)
    if N <= 0:
        return None
    fsr = faixa_admissivel(cat, N)
    pior = None
    for est in sig[blocos[0][0]]:
        soma = np.zeros_like(sig[blocos[0][0]][est])
        faixas = []
        for a, b, n in blocos:
            sa = sig[a][est]
            sb = sig[b][est] if b else np.zeros_like(sa)
            d = np.abs(sa - sb)
            faixas.append(d)
            soma += n * d ** 3
        eq = np.cbrt(soma / N)
        k = int(np.argmax(eq))
        pico = max(float(np.abs(sig[c][est]).max()) for a, b, _ in blocos for c in (a, b) if c)
        r = {"dsr": float(eq[k]), "estacao": est, "ponto": k, "pico": pico,
             "faixas": [float(f[k]) for f in faixas]}
        if pior is None or r["dsr"] > pior["dsr"]:
            pior = r
    pior.update(cat=cat, fsr=fsr, N=N, razao=pior["dsr"] / fsr, vida=vida(cat, pior["dsr"]),
                razao_pico=pior["pico"] / (0.66 * Fy) if Fy else 0.0)
    return pior


def config(m) -> dict:
    f = getattr(m, "fadiga", None) or {}
    return {"blocos": list(f.get("blocos", [])), "categoria": f.get("categoria", PADRAO),
            "barras": dict(f.get("barras", {}))}


def validar_blocos(m, blocos) -> list[str]:
    from .conversor_sap import combos_analisaveis
    ok = set(combos_analisaveis(m)) | set(m.padroes)
    err = []
    if not blocos:
        err.append("defina ao menos um bloco (combinação A, combinação B, nº de ciclos)")
    for a, b, n in blocos:
        for c in (a, b):
            if c and c not in ok:
                err.append(f"'{c}' não é combinação nem padrão analisável")
        if not n > 0:
            err.append(f"bloco {a}/{b or '0'}: nº de ciclos tem de ser maior que zero")
    return err


def verificar(proj, cfg: dict | None = None, motor: str = "interno", analise: str = "1a",
              progresso=None) -> dict:
    """Fadiga de cada barra: {frame: {razao, dsr, fsr, cat, N, vida, estacao, pico, razao_pico, secao, …}}.
    Roda (1ª ordem elástica) as combinações dos blocos que faltarem."""
    m = proj.sap
    cfg = cfg or config(m)
    blocos = [(a, b or "", float(n)) for a, b, n in cfg["blocos"]]
    err = validar_blocos(m, blocos)
    if err:
        raise ValueError("; ".join(err))
    combos = list(dict.fromkeys(c for a, b, _ in blocos for c in (a, b) if c))
    por_barra: dict = {}
    from nucleo.projeto_rodadas import rodar_faltantes
    rodar_faltantes(proj, combos, analise, motor)   # todas de uma vez (lote/paralelo), não uma a uma
    for k, c in enumerate(combos):
        rod = proj.rodadas.get((c, analise)) or proj.rodar(c, analise, motor)
        if progresso:
            progresso(k + 1, len(combos), c)
        for lin in proj.esforcos(rod):
            por_barra.setdefault(lin["Frame"], {}).setdefault(c, []).append(lin)
    coefs, out = {}, {}
    for f, b in sorted(m.barras.items()):
        if f not in por_barra or any(c not in por_barra[f] for c in combos):
            continue
        s = m.secoes[b["secao"]]
        if b["secao"] not in coefs:
            coefs[b["secao"]] = pontos(s)
        sig = {c: tensoes(por_barra[f][c], coefs[b["secao"]]) for c in combos}
        Fy = float(m.materiais.get(s.get("Material"), {}).get("Fy", 0.0) or 0.0)
        r = avaliar(sig, blocos, cfg["barras"].get(f, cfg["categoria"]), Fy)
        if r:
            r["secao"] = b["secao"]
            out[f] = r
    return out


def avisos(res: dict, cfg: dict) -> list[str]:
    out = []
    N = sum(float(n) for *_, n in cfg["blocos"])
    if N and N < CICLOS_MIN:
        out.append(f"AISC 3.1: com {N:,.0f} ciclos (< 20 000) a verificação de fadiga não é obrigatória".replace(",", "."))
    pico = [f for f, r in res.items() if r["razao_pico"] > 1]
    if pico:
        out.append(f"AISC 3.1: pico de tensão acima de 0,66·Fy em {len(pico)} barra(s): {', '.join(map(str, pico[:8]))}")
    return out


def tabela(res: dict, rotulo=str) -> tuple:
    """(nome, colunas, linhas) para Tabelas (Ctrl+T) e relatório."""
    cols = ["Frame", "Section", "Categoria", "Ciclos N", "Station (mm)", "Δσ eq (MPa)", "F_SR (MPa)", "U = Δσ/F_SR",
            "Vida (ciclos)", "Pico |σ| (MPa)", "Pico/0,66Fy"]
    lin = [[rotulo(f), r["secao"], r["cat"], r["N"], r["estacao"], r["dsr"], r["fsr"], r["razao"],
            "ilimitada" if math.isinf(r["vida"]) else r["vida"], r["pico"], r["razao_pico"]]
           for f, r in sorted(res.items(), key=lambda kv: -kv[1]["razao"])]
    return ("Fatigue Check - AISC 360 Appendix 3", cols, lin)


# ---- .$2k -----------------------------------------------------------------------------------------------------
def linhas_s2k(m, nome_barra) -> list[dict]:
    f = getattr(m, "fadiga", None) or {}
    if not f.get("blocos") and not f.get("barras"):
        return []
    out = [{"Item": "Padrao", "Categoria": f.get("categoria", PADRAO)}]
    out += [{"Item": "Bloco", "ComboA": a, "ComboB": b or "-", "Ciclos": float(n)} for a, b, n in f.get("blocos", [])]
    out += [{"Item": "Barra", "Frame": nome_barra(k), "Categoria": c} for k, c in sorted(f.get("barras", {}).items())
            if k in m.barras]
    return out


def ler_s2k(linhas: list[dict] | None, barra) -> dict:
    out = {"blocos": [], "categoria": PADRAO, "barras": {}}
    for r in linhas or []:
        try:
            if r.get("Item") == "Padrao" and r.get("Categoria") in CATEGORIAS:
                out["categoria"] = r["Categoria"]
            elif r.get("Item") == "Bloco":
                b = str(r.get("ComboB", "-"))
                out["blocos"].append((str(r["ComboA"]), "" if b == "-" else b,
                                      float(str(r["Ciclos"]).replace(",", "."))))
            elif r.get("Item") == "Barra" and r.get("Categoria") in CATEGORIAS:
                out["barras"][barra(r["Frame"])] = r["Categoria"]
        except (KeyError, ValueError):
            continue
    return out if out["blocos"] or out["barras"] else {}
