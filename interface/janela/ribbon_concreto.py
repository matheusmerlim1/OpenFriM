"""Aba "4 Concreto" do CommandManager (pedido de 22/dez: "adicione um icone de concreto … toda estrutura que envolva
concreto"): TUDO de concreto numa aba só — Material concreto, Pilar, Viga, Laje, Sapata, Cargas, Norma de concreto e
Verificar lajes. A verificação de pilares e vigas roda junto com a do aço (Verificar norma, F6, aba 7).

Posição (23/dez, pedido do usuário): 4ª aba, depois de Treliça e antes de Fixações e cargas — primeiro se modela
(esboço, perfil, treliça, concreto), depois se aplicam as cargas e se analisa.

PONTOS DE ENCAIXE (outros módulos, feitos à parte):
    botoes_sapata(j, p, c)          — sapatas (interface/janela/sapata_ribbon.py ou onde o módulo de sapata expuser)
    botoes_cargas_concreto(j, p, c) — cargas de concreto (interface/janela/cargas_concreto_ribbon.py)
Cada um recebe a janela, a página da aba e a fábrica de ações j._cmd. Import ESTÁTICO (23/dez): com importlib o
PyInstaller não empacotava os módulos e o exe ficava sem Sapata e Cargas na aba."""
from __future__ import annotations

from interface.janela import concreto_acoes as A
from interface.janela.cargas_concreto_ribbon import botoes_cargas_concreto
from interface.janela.sapata_ribbon import botoes_sapata

TITULO = "4 Concreto"
ENCAIXES = (botoes_sapata, botoes_cargas_concreto)


def aba_concreto(j, cm, c) -> object:
    p = cm.aba(TITULO, "Concreto armado: material, pilares, vigas, lajes, sapatas, cargas e a norma "
                       "(NBR 6118 / ACI 318)")
    p.grande(c("pilar_concreto", "Pilar de concreto", lambda: A.membro(j, "pilar"),
               "Pilar de concreto nas linhas do esboço: tamanhos típicos (P20X20, P30X50, PD40…) com armadura que "
               "passa no detalhamento; Editar… muda barras, estribos e cobrimentos"))
    p.grande(c("viga_concreto", "Viga de concreto", lambda: A.membro(j, "viga"),
               "Viga de concreto nas linhas do esboço: tamanhos típicos (V15X40, V20X50…) com armadura que passa no "
               "detalhamento; Editar… muda camadas, bitolas e estribos"))
    p.grande(c("laje_concreto", "Laje", lambda: A.laje(j),
               "Laje maciça (casca) sobre as barras do contorno ou um esboço: espessura, concreto e armadura por "
               "direção"))
    # ── ENCAIXE: SAPATAS — botoes_sapata(j, p, c) (outro módulo) ──────────────────────────────────────────────────
    botoes_sapata(j, p, c)
    sapata = True
    # ── ENCAIXE: CARGAS DE CONCRETO — botoes_cargas_concreto(j, p, c) (outro módulo) ──────────────────────────────
    botoes_cargas_concreto(j, p, c)
    cargas = True
    # mesma lógica das abas 2 e 3 (23/dez): criar → ajustar → verificar | material e norma (como Materiais na aba 2)
    p.separador()
    p.grande(c("verificar_lajes", "Verificar lajes", lambda: A.verificar_lajes(j),
               "Flexão de cada laje por direção e face (Wood–Armer) com os momentos da casca; rode a análise antes"))
    p.separador()
    p.grande(c("concreto_material", "Material concreto", lambda: A.material(j),
               "Concreto pela classe (fck) e agregado: Eci e Ecs da NBR 6118 8.2.8, γ = 25 kN/m³, ν = 0,2; "
               "cria também os aços CA-50 e CA-60"))
    p.grande(c("norma_concreto", "Norma de concreto", lambda: A.norma(j),
               "NBR 6118:2023 (padrão) ou ACI 318-19 para pilares, vigas e lajes; fica gravada no modelo e no .$2k"))
    j._encaixes_concreto = {"sapata": sapata, "cargas": cargas}
    return p
