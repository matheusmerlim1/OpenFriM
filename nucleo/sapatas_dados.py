"""Dados das sapatas isoladas (fundação direta sob os apoios, 22/dez): valores padrão, conferência e textos.

No modelo: m.sapatas = {junta: {...}} com as chaves de PADRAO (mm, MPa, kPa, kN/m³):
- planta A (em X) × B (em Y), altura h na face do pilar e h0 na borda (h0 = h: sapata reta; h0 < h: chanfrada);
- pilar/pedestal a0 (em X) × b0 (em Y): 0 = automático (seção de concreto da barra que chega no nó, ou o perfil de aço
  + 100 mm de cada lado da placa de base estimada); pedestal ("pescoço") opcional ap × bp × hp entre o nó e a sapata;
- aterro hs sobre a sapata (peso do solo γs), f'ck, cobrimentos inferior e lateral, σadm do solo (kPa), atrito μ
  solo–concreto (escorregamento);
- armadura inferior em cada direção — barras paralelas a A (phi_a, s_a ou n_a) e paralelas a B (phi_b, s_b ou n_b);
  n > 0 manda sobre o espaçamento; malha superior opcional (sup, phi_sup, s_sup); arranques (phi_arr × n_arr; 0 = sem);
  ganchos nas pontas (gancho);
- auto_dim: A × B (e h) pela σadm; auto_arm: Ø e espaçamento que passam (menor peso de aço);
- molas: apoio elástico pelo coeficiente de reação vertical kv (kN/m³) — molas U3 = kv·A·B, R1 = kv·A·B³/12 e
  R2 = kv·B·A³/12 no lugar dos GDL presos (nucleo/sapatas_molas). Padrão: o apoio continua como foi definido.
O peso próprio da sapata (γc = 25 kN/m³) e do aterro entram SÓ na verificação da sapata (não viram carga da
superestrutura: a análise da estrutura não muda)."""
from __future__ import annotations

import math

GAMA_C = 25.0                # kN/m³ (concreto armado)
FYK = 500.0                  # MPa (CA-50)
GAMA_CONC, GAMA_ACO, GAMA_F = 1.4, 1.15, 1.4
FOLGA_TOPO = 50.0            # mm de cada lado do pilar no topo da sapata chanfrada
BITOLAS = (8.0, 10.0, 12.5, 16.0, 20.0, 25.0, 32.0)
ESPACAMENTOS = (100.0, 125.0, 150.0, 175.0, 200.0)
PASSO = 50.0                 # arredondamento das dimensões no automático (mm)
FS_TOMB = FS_ESCORR = 1.5    # fatores de segurança mínimos usuais
AREA_COMPRIMIDA = 2.0 / 3.0  # fração mínima da base comprimida (prática usual da NBR 6122)
AGREGADO = 19.0              # dimensão máxima do agregado (brita 1), mm

PADRAO = {"A": 1500.0, "B": 1500.0, "h": 500.0, "h0": 500.0, "a0": 0.0, "b0": 0.0,
          "ped": False, "ap": 400.0, "bp": 400.0, "hp": 500.0, "hs": 500.0,
          "fck": 25.0, "c_inf": 50.0, "c_lat": 40.0, "sigma": 200.0, "gs": 18.0, "mu": 0.45,
          "auto_dim": False, "auto_arm": False,
          "phi_a": 10.0, "s_a": 150.0, "n_a": 0, "phi_b": 10.0, "s_b": 150.0, "n_b": 0,
          "sup": False, "phi_sup": 8.0, "s_sup": 200.0, "phi_arr": 0.0, "n_arr": 0, "gancho": True,
          "molas": False, "kv": 30000.0}
_NUM = ("A", "B", "h", "h0", "a0", "b0", "ap", "bp", "hp", "hs", "fck", "c_inf", "c_lat", "sigma", "gs", "mu",
        "phi_a", "s_a", "phi_b", "s_b", "phi_sup", "s_sup", "phi_arr", "kv")
_INT = ("n_a", "n_b", "n_arr")
_BOOL = ("ped", "auto_dim", "auto_arm", "sup", "gancho", "molas")


def normalizar(d: dict | None) -> dict:
    """Dados completos e conferidos (ValueError com a explicação)."""
    s = {**PADRAO, **(d or {})}
    for k in _NUM:
        s[k] = float(s[k] or 0.0)
        if not math.isfinite(s[k]):                     # nan/inf (arquivo editado): ValueError como os demais
            raise ValueError(f"valor inválido em {k}: {s[k]}")
    for k in _INT:
        s[k] = int(float(s[k] or 0))
    for k in _BOOL:
        s[k] = s[k] is True or str(s[k]).strip().lower() in ("true", "yes", "sim", "1")
    if not s["auto_dim"] and (s["A"] <= 0 or s["B"] <= 0):
        raise ValueError("A e B da sapata têm de ser maiores que zero")
    if s["h"] <= 0 or s["fck"] <= 0 or s["sigma"] <= 0:
        raise ValueError("h, f'ck e σadm da sapata têm de ser maiores que zero")
    s["h0"] = min(s["h0"], s["h"]) if s["h0"] > 0 else s["h"]
    for k in ("phi_a", "phi_b"):
        if s[k] <= 0:
            raise ValueError("diâmetro da armadura da sapata tem de ser maior que zero")
    for k, n in (("s_a", "n_a"), ("s_b", "n_b")):
        if s[k] <= 0 and s[n] <= 1:
            raise ValueError("dê o espaçamento ou o nº de barras (≥ 2) de cada direção")
    if s["ped"] and (s["ap"] <= 0 or s["bp"] <= 0 or s["hp"] <= 0):
        raise ValueError("pedestal: ap, bp e hp têm de ser maiores que zero")
    if s["molas"] and s["kv"] <= 0:
        raise ValueError("coeficiente de reação kv tem de ser maior que zero")
    return s


def area_barra(phi: float) -> float:
    return math.pi * phi ** 2 / 4.0


def n_barras(s: dict, direcao: str) -> int:
    """Nº de barras paralelas a A ("a": distribuídas ao longo de B) ou a B ("b"); n digitado manda."""
    n = s["n_" + direcao]
    if n > 0:
        return n
    largura = (s["B"] if direcao == "a" else s["A"]) - 2 * s["c_lat"]
    return max(2, int(math.floor(largura / s["s_" + direcao] + 1e-9)) + 1)


def espacamento(s: dict, direcao: str) -> float:
    """Espaçamento efetivo (mm) entre eixos das barras da direção."""
    largura = (s["B"] if direcao == "a" else s["A"]) - 2 * s["c_lat"]
    n = n_barras(s, direcao)
    return largura / (n - 1) if n > 1 else largura


def _bitola(phi: float) -> str:
    return f"Ø{phi:g}".replace(".", ",")


def texto_armadura(s: dict) -> str:
    """'Ø12,5 c/15 (A) / Ø10 c/15 (B)' (+ ' + sup. Ø8 c/20' + ' + 4 Ø16 arranque')."""
    def um(d):
        if s["n_" + d] > 0:
            return f"{s['n_' + d]} {_bitola(s['phi_' + d])}"
        return f"{_bitola(s['phi_' + d])} c/{s['s_' + d] / 10:g}".replace(".", ",")
    t = f"{um('a')} (A) / {um('b')} (B)"
    if s["sup"]:
        t += " + sup. " + f"{_bitola(s['phi_sup'])} c/{s['s_sup'] / 10:g}".replace(".", ",")
    if s["n_arr"] > 0 and s["phi_arr"] > 0:
        t += f" + {s['n_arr']} {_bitola(s['phi_arr'])} arranque"
    return t


def texto(s: dict) -> str:
    """'Sapata 1500 × 1500 × 500 mm (chanfrada, h0 300) — Ø10 c/15 (A) / Ø10 c/15 (B)'."""
    forma = f" (chanfrada, h0 {s['h0']:g})" if s["h0"] < s["h"] else ""
    ped = f", pedestal {s['ap']:g} × {s['bp']:g} × {s['hp']:g}" if s["ped"] else ""
    mol = ", molas kv" if s["molas"] else ""
    return f"Sapata {s['A']:g} × {s['B']:g} × {s['h']:g} mm{forma}{ped}{mol} — {texto_armadura(s)}"
