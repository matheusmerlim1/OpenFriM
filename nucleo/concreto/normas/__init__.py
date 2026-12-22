"""Normas de projeto de concreto (pedido de 22/dez: "coloque normas tb"): uma por módulo, todas com a mesma interface,
escolhida no modelo (m.verificacao["NormaConcreto"]; tabela própria no .$2k, como o "Concrete Frame Design
Preferences" do SAP2000). As verificações de pilar, viga e laje (nucleo.concreto.verificacao / lajes) chamam só esta
interface:

    NOME, TITULO
    parametros(fck, fyk, forma, espiral=False) → dict do diagrama N–M (nucleo.concreto.interacao)
    cortante(fck, fywk, bw, d, asw_s, N) → {"VRd_max", "VRd", "Vc", "Vs", "eq_max", "eq"}
    momento_minimo(N, h) → momento mínimo de 1ª ordem (N·mm; 0 se a norma não pede)
    segunda_ordem(N, M1, le, h, Ac, fck) → (M total, λ, nota) — pilar isolado
    detalhar_pilar / detalhar_viga (contexto) → [aviso]
    laje_mrd(as_mm, d, fck, fyk) → momento resistente por mm de largura; detalhar_laje(contexto) → [aviso]
    cobrimento(classe, elemento) → cobrimento nominal (mm)
aviso = {"nivel": "erro" | "aviso" | "ok", "item": "17.3.5.3", "texto": paráfrase nossa (sem copiar a norma)}."""
from __future__ import annotations

from . import aci318, nbr6118

NORMAS = {nbr6118.NOME: nbr6118, aci318.NOME: aci318}
PADRAO = nbr6118.NOME
TABELA = "OPENSEES INTERFACE - CONCRETE DESIGN PREFERENCES"


def norma(nome: str | None):
    return NORMAS.get(nome or PADRAO, NORMAS[PADRAO])


def norma_do_modelo(m) -> str:
    n = (getattr(m, "verificacao", None) or {}).get("NormaConcreto", PADRAO)
    return n if n in NORMAS else PADRAO


def definir(m, nome: str) -> None:
    if nome not in NORMAS:
        raise ValueError(f"norma de concreto desconhecida: {nome}")
    if not isinstance(getattr(m, "verificacao", None), dict):
        m.verificacao = {}
    m.verificacao["NormaConcreto"] = nome
