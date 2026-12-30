"""Balões dos campos da placa de base na janela do chumbador (29/dez, detalhamento item 8)."""
from __future__ import annotations

DICAS_BASE: dict[str, tuple[str, str]] = {
    "Espessura da placa de base tp": ("base_tp",
        "Espessura da placa de base (mm). Vai para a lista de material (massa da placa), para o detalhe da base "
        "no detalhamento e para a cota do topo do concreto (placa + graute abaixo do apoio)."),
    "Placa de base B (em X)": ("base_placa",
        "Lado da placa em X (mm). 0 = automático: a grade dos chumbadores + 50 mm de cada lado. Não pode ser "
        "menor que a grade."),
    "Placa de base L (em Y)": ("base_placa",
        "Lado da placa em Y (mm). 0 = automático: a grade dos chumbadores + 50 mm de cada lado."),
    "Base sobre": ("base_sobre",
        "Onde a placa apoia. Nada: concreto genérico, com a borda ca,min e a espessura ha digitadas. Bloco: bloco "
        "de concreto B × L × H sobre a laje — a borda e ha = H + laje saem da geometria. Sapata: a da aba 4 no "
        "mesmo nó, desenhada sob a placa. Laje: laje existente, ha = espessura da laje. O mesmo dado vale para a "
        "verificação e para o desenho."),
}
