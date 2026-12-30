"""Placa de base e "Base sobre" do chumbador (29/dez, fila do detalhamento item 6 + coordenador: "placa de base com
16 mm fixos"). Um só dado para a verificação e para o desenho:

- tp: espessura da placa de base (mm); placa_bx × placa_by: dimensões em planta (None = automático: a grade dos
  chumbadores + BORDA de cada lado);
- base_sobre: onde a placa apoia — "nada" (concreto genérico: borda ca,min e ha digitadas), "bloco" (bloco de
  concreto B × L × H = bx × by × hp, sobre a laje "laje": ha = H + laje e a borda sai da geometria do bloco),
  "sapata" (a da aba 4 no mesmo nó, desenhada sob a placa; borda e ha digitadas) ou "laje" (laje existente de
  espessura "laje": ha = laje). Ressalto é sempre "bloco"; ligação direto na laje é sempre "laje".
normalizar(c) completa/confere no lugar (chamado por nucleo/chumbadores.normalizar)."""
from __future__ import annotations

BASES = {"nada": "nada (concreto genérico: borda e ha digitadas)", "bloco": "bloco de concreto",
         "sapata": "sapata (aba 4)", "laje": "laje existente"}
TP_PADRAO = 16.0             # mm
BORDA = 50.0                 # mm do centro do chumbador à borda da placa (automático)
TG = 25.0                    # mm de graute (quando marcado)


def placa(ch: dict) -> tuple[float, float, float]:
    """(B em X, L em Y, tp) da placa de base."""
    tp = float(ch.get("tp") or TP_PADRAO)
    nx, ny = int(ch.get("colunas") or 1), int(ch.get("linhas") or 1)
    bx = float(ch.get("placa_bx") or 0) or (nx - 1) * float(ch.get("sx") or 0) + 2 * BORDA
    by = float(ch.get("placa_by") or 0) or (ny - 1) * float(ch.get("sy") or 0) + 2 * BORDA
    return bx, by, tp


def base_sobre(ch: dict) -> str:
    lig = ch.get("ligacao", "placa")
    if lig == "ressalto":
        return "bloco"
    if lig == "laje":
        return "laje"
    b = str(ch.get("base_sobre") or "nada")
    return b if b in BASES else "nada"


def topo_concreto(ch: dict, z: float) -> float:
    """Cota do topo do concreto sob o apoio de cota z: a placa (e o graute) ficam entre os dois."""
    if ch.get("ligacao", "placa") != "placa":
        return z
    return z - placa(ch)[2] - (TG if ch.get("graute") else 0.0)


def normalizar(c: dict) -> None:
    c["base_sobre"] = base_sobre(c)
    c["tp"] = float(c.get("tp") or TP_PADRAO)
    if c["tp"] <= 0:
        raise ValueError("espessura da placa de base tem de ser maior que zero")
    for k in ("placa_bx", "placa_by"):
        c[k] = float(c[k]) if c.get(k) not in (None, "") and float(c[k]) > 0 else None
    if c.get("ligacao", "placa") != "placa":
        return
    bx, by, _tp = placa(c)
    nx, ny = int(c["colunas"]), int(c["linhas"])
    if bx < (nx - 1) * float(c["sx"]) or by < (ny - 1) * float(c["sy"]):
        raise ValueError("placa de base menor que o arranjo dos chumbadores")
    if c["base_sobre"] == "bloco":
        if float(c["bx"]) <= 0 or float(c["by"]) <= 0 or float(c["hp"]) <= 0:
            raise ValueError("dimensões do bloco (B, L, H) têm de ser maiores que zero")
        b = min(float(c["bx"]) - (nx - 1) * float(c["sx"]), float(c["by"]) - (ny - 1) * float(c["sy"])) / 2
        if b <= 0:
            raise ValueError("bloco de concreto menor que o arranjo dos chumbadores")
        c["borda"] = b                                   # do chumbador de fora à face do bloco
        c["ha"] = float(c["hp"]) + max(float(c.get("laje") or 0.0), 0.0)
    elif c["base_sobre"] == "laje" and float(c.get("laje") or 0) > 0:
        c["ha"] = float(c["laje"])
