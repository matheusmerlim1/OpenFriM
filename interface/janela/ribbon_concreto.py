"""Aba "8 Concreto" do CommandManager (pedido de 22/dez: "adicione um icone de concreto … toda estrutura que envolva
concreto"): TUDO de concreto numa aba só — Material concreto, Pilar, Viga, Laje, Sapata, Cargas, Norma de concreto e
Verificar lajes. A verificação de pilares e vigas roda junto com a do aço (Verificar norma, F6, aba 6).

A aba vai no fim (depois de "7 Referência") para não renumerar as abas que o usuário já conhece.

PONTOS DE ENCAIXE (outros módulos, feitos à parte):
    botoes_sapata(j, p, c)          — sapatas (interface/janela/sapata_ribbon.py ou onde o módulo de sapata expuser)
    botoes_cargas_concreto(j, p, c) — cargas de concreto (interface/janela/cargas_concreto_ribbon.py)
Cada um recebe a janela, a página da aba e a fábrica de ações j._cmd; se o módulo ainda não existir, a aba fica sem
esses botões."""
from __future__ import annotations

import importlib

from interface.janela import concreto_acoes as A

TITULO = "8 Concreto"
ENCAIXES = (("interface.janela.sapata_ribbon", "botoes_sapata"),
            ("interface.janela.cargas_concreto_ribbon", "botoes_cargas_concreto"))


def _encaixe(j, p, c, modulo: str, funcao: str) -> bool:
    try:
        f = getattr(importlib.import_module(modulo), funcao)
    except (ImportError, AttributeError):
        return False
    f(j, p, c)
    return True


def aba_concreto(j, cm, c) -> object:
    p = cm.aba(TITULO, "Concreto armado: material, pilares, vigas, lajes, sapatas, cargas e a norma "
                       "(NBR 6118 / ACI 318)")
    p.grande(c("concreto_material", "Material concreto", lambda: A.material(j),
               "Concreto pela classe (fck) e agregado: Eci e Ecs da NBR 6118 8.2.8, γ = 25 kN/m³, ν = 0,2; "
               "cria também os aços CA-50 e CA-60"))
    p.separador()
    p.grande(c("pilar_concreto", "Pilar de concreto", lambda: A.secao(j, "pilar"),
               "Seção de pilar (retangular ou circular) com as barras, estribos e cobrimentos; atribui às barras "
               "selecionadas"))
    p.grande(c("viga_concreto", "Viga de concreto", lambda: A.secao(j, "viga"),
               "Seção de viga com camadas em cima e embaixo, bitolas misturadas e estribos; atribui às barras "
               "selecionadas"))
    p.grande(c("laje_concreto", "Laje", lambda: A.laje(j),
               "Laje maciça (casca) sobre as barras do contorno ou um esboço: espessura, concreto e armadura por "
               "direção"))
    # ── ENCAIXE: SAPATAS — botoes_sapata(j, p, c) (outro módulo) ──────────────────────────────────────────────────
    sapata = _encaixe(j, p, c, *ENCAIXES[0])
    # ── ENCAIXE: CARGAS DE CONCRETO — botoes_cargas_concreto(j, p, c) (outro módulo) ──────────────────────────────
    cargas = _encaixe(j, p, c, *ENCAIXES[1])
    p.separador()
    p.grande(c("norma_concreto", "Norma de concreto", lambda: A.norma(j),
               "NBR 6118:2023 (padrão) ou ACI 318-19 para pilares, vigas e lajes; fica gravada no modelo e no .$2k"))
    p.grande(c("verificar_lajes", "Verificar lajes", lambda: A.verificar_lajes(j),
               "Flexão de cada laje por direção e face (Wood–Armer) com os momentos da casca; rode a análise antes"))
    j._encaixes_concreto = {"sapata": sapata, "cargas": cargas}
    return p
