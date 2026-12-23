"""Textos das dicas animadas dos campos de concreto (diálogos Pilar/Viga de concreto, Laje, Material concreto e Norma
de concreto — 22/dez); juntados em interface.dicas_campos_textos.DICAS. Mesmo formato: rótulo → (animação,
explicação). Traduções: nucleo/idioma/{en,es}_interface_13.json. Itens de norma citados pelo número (texto nosso)."""
from __future__ import annotations

DICAS_CONCRETO: dict[str, tuple[str, str]] = {
    "Nome da seção": ("opcao", "Nome da seção no modelo e no SAP2000 (ex.: P30X50-C30). Seção já existente é "
                      "substituída e as barras que a usam ficam com a nova armadura."),
    "Forma da seção": ("opcao", "Retangular (b × h) ou circular (diâmetro D), como o Concrete Rectangular / "
                                   "Circular do SAP2000."),
    "Largura b da seção": ("largura", "Largura da seção (mm), na direção do eixo local 3. Pilar: NBR 6118 "
                                         "13.2.3 pede no "
                  "mínimo 190 mm (140 mm com γn). Viga: bw ≥ 120 mm (13.2.2)."),
    "Altura h da seção": ("altura", "Altura da seção (mm), na direção do eixo local 2 (o eixo do momento M3)."),
    "Diâmetro D da seção": ("largura", "Diâmetro da seção circular (mm)."),
    "Concreto": ("opcao", "Material concreto do modelo (fck, Ecs, γ = 25 kN/m³). Classe nova: botão "
                            "Material concreto da aba 8 Concreto."),
    "Seção fissurada (modificadores)": ("opcao", "Multiplica a inércia na análise, como o Set Modifiers do SAP2000: "
                                        "nenhum (1,0), NBR 6118 15.7.3 (pilar 0,8, viga 0,4) ou ACI 318-19 (0,70 e "
                                        "0,35). Não muda a verificação da seção."),
    "Classe de agressividade": ("opcao", "Classe de agressividade ambiental (I a IV). Preenche os cobrimentos "
                                "nominais da Tabela 7.2 da NBR 6118 (classe II: 30 mm em vigas e pilares)."),
    "Cobrimento superior": ("altura", "Distância da face de cima até a face externa do estribo (mm)."),
    "Cobrimento inferior": ("altura", "Distância da face de baixo até a face externa do estribo (mm)."),
    "Cobrimento lateral": ("largura", "Distância das faces laterais até a face externa do estribo (mm)."),
    "Agregado graúdo (dmáx)": ("numero", "Dimensão máxima do agregado (mm). Entra no espaço livre mínimo entre barras: "
                               "1,2·dmáx na mesma camada e 0,5·dmáx entre camadas (NBR 6118 18.3.2.2). "
                               "Brita 1 = 19 mm."),
    "Aço das barras": ("opcao", "Aço da armadura longitudinal (CA-50: fyk = 500 MPa; CA-60: 600 MPa)."),
    "Barras na face b (com os cantos)": ("numero", "Nº de barras em cada face de largura b, contando as dos cantos "
                                         "(NumBars3Dir do SAP2000). 2 = só os cantos."),
    "Barras na face h (com os cantos)": ("numero", "Nº de barras em cada face de altura h, contando as dos cantos "
                                         "(NumBars2Dir do SAP2000)."),
    "Ø dos cantos": ("largura", "Bitola das 4 barras de canto (mm). Pode ser maior que a das faces."),
    "Ø das faces": ("largura", "Bitola das barras intermediárias das faces (mm). Mínimo Ø10 em pilar (18.4.2.1)."),
    "Nº de barras": ("numero", "Barras distribuídas na circunferência (mínimo 6, NBR 6118 18.4.2.2)."),
    "Ø das barras": ("largura", "Bitola das barras da seção circular (mm)."),
    "Camadas de barras": ("numero", "Cada linha é uma camada: face (superior/inferior), nº de barras e Ø, "
                          "e um 2º grupo "
                          "opcional com outra bitola (ex.: 2Ø16 + 1Ø12,5). A 1ª camada de cada face é a mais externa; "
                          "as maiores bitolas vão para os cantos."),
    "Aço dos estribos": ("opcao", "Aço dos estribos (fywd ≤ 435 MPa no cortante, NBR 6118 17.4.2.2)."),
    "Ø do estribo": ("largura", "Bitola do estribo (mm): pilar ≥ 5 mm e ≥ Ø/4 da longitudinal (18.4.3); viga de "
                     "5 mm a bw/10 (18.3.3.2)."),
    "Espaçamento s": ("comprimento", "Espaçamento dos estribos no meio da barra (mm). Pilar: ≤ 200 mm, ≤ b e ≤ 12·Ø "
                      "(18.4.3)."),
    "Espaçamento nas pontas": ("comprimento", "Espaçamento dos estribos perto dos nós (mm); 0 = o mesmo do meio. Vale "
                               "dentro do comprimento das pontas, nas duas extremidades."),
    "Comprimento das pontas": ("comprimento", "Trecho em cada ponta da barra com o espaçamento das pontas (mm)."),
    "Ramos (cortante V2)": ("numero", "Ramos do estribo que resistem ao cortante V2 (2 = estribo simples; 3 ou 4 com "
                            "estribo duplo)."),
    "Ramos (cortante V3)": ("numero", "Ramos do estribo que resistem ao cortante V3."),
    "Grampos (ramos a mais em V2)": ("numero", "Grampos suplementares: cada um soma um ramo no cortante V2 e segura "
                                     "uma barra intermediária."),
    "Tipo de armadura transversal": ("opcao", "Estribos (Ties) ou espiral (Spiral), como o LatReinf do SAP2000."),
    "Armadura": ("opcao", "Verificar a armadura desenhada (Check do SAP2000) ou projetar (Design): a verificação dá "
                 "também o As necessário."),
    "Espessura h": ("altura", "Espessura da laje (mm). Mínimos da NBR 6118 13.2.4.1 pelo uso (piso 80 mm, balanço "
                    "100 mm, laje lisa 160 mm…)."),
    "Uso (espessura mínima)": ("opcao", "Uso da laje, que define a espessura mínima (NBR 6118 13.2.4.1)."),
    "Tipo de casca": ("opcao", "Casca espessa (Shell-Thick, com deformação por cortante) ou fina (Shell-Thin), como no "
                      "SAP2000. Espessa é o usual em laje de concreto."),
    "Tamanho da malha": ("comprimento", "Lado máximo dos elementos de casca (mm); 0 = o tamanho geral do modelo."),
    "Direção 1 — inferior": ("comprimento", "Barras da face de baixo na direção 1 (eixo local 1 da área): Ø e "
                             "espaçamento (mm). Ø 0 = sem barras."),
    "Direção 2 — inferior": ("comprimento", "Barras da face de baixo na direção 2, por dentro das da direção 1."),
    "Direção 1 — superior": ("comprimento", "Barras da face de cima na direção 1 (momento negativo)."),
    "Direção 2 — superior": ("comprimento", "Barras da face de cima na direção 2."),
    "Classe (fck)": ("numero", "Resistência característica do concreto (MPa), C20 a C90 (NBR 6118 8.2.1)."),
    "Agregado (αE)": ("opcao", "Rocha do agregado graúdo: dá o αE do módulo de elasticidade (basalto 1,2; granito "
                      "1,0; calcário 0,9; arenito 0,7 — NBR 6118 8.2.8)."),
    "Nome do material": ("opcao", "Nome do concreto no modelo e no SAP2000 (padrão C25, C30…)."),
    "Norma de concreto": ("opcao", "Norma das verificações de pilares, vigas e lajes: NBR 6118:2023 (γc 1,4, γs 1,15) "
                          "ou ACI 318-19 (φ de 0,65 a 0,90). Fica gravada no modelo."),
    "Barras da seção": ("numero", "Clique no desenho: num ponto vazio põe uma barra (da bitola ao lado); numa barra, "
                        "tira. As barras a mais/a menos ficam guardadas junto com o arranjo."),
    "Combinação já majorada (ELU)": ("opcao",
        "Marque se os fatores desta combinação já são de cálculo (ex.: 1,4·G + 1,4·Q da NBR, 1,2·D + 1,6·L). "
        "Marcada: pilares, vigas, lajes e sapatas de concreto usam os esforços como saem da análise. Desmarcada "
        "(serviço): multiplicam por γf = 1,4. Solo, tombamento e escorregamento da sapata usam sempre a carga de "
        "serviço (÷ 1,4 se marcada)."),
}
